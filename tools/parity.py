#!/usr/bin/env python3
"""Compare the output of two extractor runs.

Usage: parity.py REFERENCE_RESOURCES OTHER_RESOURCES [--ffmpeg PATH]

WAV: the samples. FLAC: format and decoded samples, which may be 1 apart: FFmpeg's ARM code cuts
resampled stereo down to 16 bits instead of rounding it. MP3: the frames, byte for byte, after the
ID3 tag and the first (length and delay) frame; if they differ, how loud the decoded difference
is. Exits 1 if a file is missing, if a WAV sample
differs, or if a FLAC sample is more than 1 off.
"""
import argparse
import array
import concurrent.futures
import math
import os
import struct
import subprocess
import sys

RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
KBPS = {True: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
        False: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}


def wav(path):
    b = open(path, "rb").read()
    p, fmt = 12, None
    while p + 8 <= len(b):
        tag, size = b[p:p + 4], struct.unpack_from("<I", b, p + 4)[0]
        if tag == b"fmt ":
            fmt = struct.unpack_from("<HHI", b, p + 8)
        if tag == b"data":
            return fmt, b[p + 8:p + 8 + size]
        p += 8 + size
    raise ValueError(path)


def decode(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-f", "s16le", "-"], capture_output=True)
    return r.stdout


def flac_info(path):
    b = open(path, "rb").read(42)
    x = int.from_bytes(b[18:26], "big")
    return x >> 44, (x >> 41 & 7) + 1, (x >> 36 & 31) + 1, x & (1 << 36) - 1


def mp3_frames(path):
    b = open(path, "rb").read()
    p = 0
    if b[:3] == b"ID3":
        p = 10 + (b[6] << 21 | b[7] << 14 | b[8] << 7 | b[9])
    out = []
    while p + 4 <= len(b):
        h = struct.unpack_from(">I", b, p)[0]
        if h >> 21 != 0x7FF:
            break
        v1 = (h >> 19 & 3) == 3
        rate = RATES[h >> 19 & 3][h >> 10 & 3]
        size = (144 if v1 else 72) * KBPS[v1][h >> 12 & 15] * 1000 // rate + (h >> 9 & 1)
        out.append(b[p:p + size])
        p += size
    return out


def loudness(a, b):
    """The difference in dB below the reference."""
    x, y = array.array("h", a), array.array("h", b)
    n = min(len(x), len(y))
    err = sum((x[i] - y[i]) ** 2 for i in range(n))
    ref = sum(v * v for v in x) or 1
    return -999.0 if err == 0 else 10 * math.log10(err / ref)


def compare(job):
    ffmpeg, kind, a, b = job
    if not os.path.exists(b):
        return kind, False, "missing"
    if kind == "wav":
        x, y = wav(a), wav(b)
        same = x == y
        if same:
            return kind, True, ""
        if x[0] != y[0] or len(x[1]) != len(y[1]):
            return kind, False, f"{x[0]} {len(x[1])} bytes, {y[0]} {len(y[1])} bytes"
        u, v = array.array("h", x[1]), array.array("h", y[1])
        d = [i for i in range(len(u)) if u[i] != v[i]]
        return kind, False, f"{len(d)} of {len(u)} differ, first {d[0]}, by up to {max(abs(u[i] - v[i]) for i in d)}"
    if kind == "flac":
        i, j = flac_info(a), flac_info(b)
        x, y = decode(ffmpeg, a), decode(ffmpeg, b)
        if i == j and x == y:
            return kind, True, ""
        u, v = array.array("h", x), array.array("h", y)
        d = [k for k in range(min(len(u), len(v))) if u[k] != v[k]]
        if i == j and len(u) == len(v) and max(abs(u[k] - v[k]) for k in d) <= 1:
            return "flac~", True, f"{len(d)} of {len(u)} samples are 1 apart"
        return kind, False, f"{i} {j}, {len(d)} of {len(u)} samples differ" + (
            f", first {d[0]}, by up to {max(abs(u[k] - v[k]) for k in d)}" if d else "")
    x, y = mp3_frames(a)[1:], mp3_frames(b)[1:]
    if x == y:
        return kind, True, ""
    k = sum(p != q for p, q in zip(x, y))
    db = loudness(decode(ffmpeg, a), decode(ffmpeg, b))
    return "mp3~", True, f"{len(x)} and {len(y)} frames, {k} differ, difference {db:.0f} dB"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reference")
    ap.add_argument("other")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--quiet", action="store_true", help="only the totals and failures")
    args = ap.parse_args()
    jobs = []
    for kind in ("wav", "flac", "mp3"):
        top = os.path.join(args.reference, "output", kind)
        for folder, _, names in sorted(os.walk(top)):
            for name in sorted(names):
                a = os.path.join(folder, name)
                jobs.append((args.ffmpeg, kind, a, os.path.join(args.other, "output", kind, os.path.relpath(a, top))))
    totals, failed = {}, 0
    with concurrent.futures.ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        for job, (kind, ok, why) in zip(jobs, pool.map(compare, jobs)):
            key = {"mp3~": "mp3 not byte-identical", "flac~": "flac within 1"}.get(kind, kind + (" identical" if ok else " DIFFERENT"))
            totals[key] = totals.get(key, 0) + 1
            failed += not ok
            if not ok or (why and not args.quiet):
                print(f"{'ok  ' if ok else 'FAIL'} {os.path.relpath(job[2], args.reference)}: {why}")
    print(", ".join(f"{n} {k}" for k, n in sorted(totals.items())) or "nothing to compare")
    sys.exit(1 if failed or not jobs else 0)


if __name__ == "__main__":
    main()
