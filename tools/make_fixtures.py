#!/usr/bin/env python3
"""Build Wwise .wem and .pck test files from audio generated here.

The audio is synthesised, so nothing copyrighted is needed. Vorbis streams come
from ffmpeg's libvorbis and are repackaged into the layouts Wwise uses.

Usage: make_fixtures.py OUT_DIR [--ffmpeg PATH] [--set test|bench|all] [--jobs N]
"""
import argparse
import concurrent.futures
import math
import os
import random
import struct
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- bit streams
class Bits:
    """LSB-first bit reader, as Vorbis packs them."""

    def __init__(self, data):
        self.v, self.at, self.n = int.from_bytes(data, "little"), 0, len(data) * 8

    def get(self, n):
        r = (self.v >> self.at) & ((1 << n) - 1)
        self.at += n
        assert self.at <= self.n, "read past end"
        return r


class Out:
    def __init__(self):
        self.v, self.n = 0, 0

    def put(self, n, x):
        assert x >> n == 0
        self.v |= x << self.n
        self.n += n

    def bytes(self):
        return self.v.to_bytes((self.n + 7) // 8, "little")


def ilog(v):
    return v.bit_length()


def quantvals(entries, dims):
    v = int(round(entries ** (1.0 / dims))) + 1
    while v ** dims > entries:
        v -= 1
    return v


def load_codebooks():
    d = open(os.path.join(HERE, "..", "data", "codebooks.bin"), "rb").read()
    n_std, n_ao = struct.unpack_from("<II", d, 4)
    rows = [struct.unpack_from("<II", d, 12 + 8 * i) for i in range(n_std + n_ao)]
    books = [d[o:o + s] for o, s in rows]
    return books[:n_std], books[n_std:]


def parse_book(r, packed):
    """Parse a codebook in standard (packed=False) or Wwise form to a tuple."""
    if packed:
        dims, entries = r.get(4), r.get(14)
    else:
        assert r.get(24) == 0x564342
        dims, entries = r.get(16), r.get(24)
    lens = []
    if r.get(1):
        length, i = r.get(5) + 1, 0
        while i < entries:
            n = r.get(ilog(entries - i))
            lens += [length] * n
            i += n
            length += 1
    else:
        width = r.get(3) if packed else 5
        sparse = r.get(1)
        for _ in range(entries):
            lens.append(r.get(width) + 1 if not sparse or r.get(1) else 0)
    look = r.get(1 if packed else 4)
    q = ()
    if look:
        head = (r.get(32), r.get(32), r.get(4), r.get(1))
        q = head + tuple(r.get(head[2] + 1) for _ in range(quantvals(entries, dims)))
    return dims, entries, tuple(lens), look, q


# ---------------------------------------------------------------- ogg -> packets
def ogg_packets(data):
    out, cur, at = [], b"", 0
    while at < len(data):
        assert data[at:at + 4] == b"OggS"
        granule = struct.unpack_from("<q", data, at + 6)[0]
        n = data[at + 26]
        segs = data[at + 27:at + 27 + n]
        p = at + 27 + n
        for s in segs:
            cur += data[p:p + s]
            p += s
            if s < 255:
                out.append(cur)
                cur = b""
        at = p
    return out, granule


def strip_setup(setup, channels, table):
    """Turn a Vorbis setup packet into Wwise's stripped form. Returns bytes, mode flags."""
    r = Bits(setup[7:])
    w = Out()

    def cp(n):
        x = r.get(n)
        w.put(n, x)
        return x

    books = cp(8) + 1
    for _ in range(books):
        book = parse_book(r, False)
        if book not in table:
            raise KeyError("codebook is not in Wwise's table")
        w.put(10, table[book])
    for _ in range(r.get(6) + 1):
        assert r.get(16) == 0
    for _ in range(cp(6) + 1):
        assert r.get(16) == 1
        classes = [cp(4) for _ in range(cp(5))]
        dims = []
        for _ in range(max(classes, default=-1) + 1):
            dims.append(cp(3) + 1)
            sub = cp(2)
            if sub:
                cp(8)
            for _ in range(1 << sub):
                cp(8)
        cp(2)
        rb = cp(4)
        for c in classes:
            for _ in range(dims[c]):
                cp(rb)
    for _ in range(cp(6) + 1):
        w.put(2, r.get(16))
        cp(24), cp(24), cp(24)
        n = cp(6) + 1
        cp(8)
        cascade = []
        for _ in range(n):
            low = cp(3)
            cascade.append(low | (cp(5) << 3 if cp(1) else 0))
        for c in cascade:
            for _ in range(bin(c).count("1")):
                cp(8)
    for _ in range(cp(6) + 1):
        assert r.get(16) == 0
        subs = cp(4) + 1 if cp(1) else 1
        if cp(1):
            for _ in range(cp(8) + 1):
                cp(ilog(channels - 1)), cp(ilog(channels - 1))
        cp(2)
        if subs > 1:
            for _ in range(channels):
                cp(4)
        for _ in range(subs):
            cp(8), cp(8), cp(8)
    flags = []
    for _ in range(cp(6) + 1):
        flags.append(cp(1))
        assert r.get(32) == 0
        cp(8)
    assert r.get(1) == 1
    return w.bytes(), flags


def mod_packet(p, flags):
    """Drop the packet type and window bits, which Wwise's decoder rebuilds."""
    mb = ilog(len(flags) - 1)
    r = Bits(p)
    assert r.get(1) == 0
    mode = r.get(mb)
    if flags[mode]:
        r.get(2)
    v = mode | (r.v >> r.at) << mb
    return v.to_bytes((r.n - r.at + mb + 7) // 8, "little")


# ---------------------------------------------------------------- RIFF
def riff(chunks, big=False):
    e = ">" if big else "<"
    body = b"WAVE"
    for name, data in chunks:
        body += name + struct.pack(e + "I", len(data)) + data
        if len(data) & 1 and name != b"data":
            body += b"\0"
    return (b"RIFX" if big else b"RIFF") + struct.pack(e + "I", len(body)) + body


def smpl(start, end, big=False):
    e = ">" if big else "<"
    return struct.pack(e + "9I", 0, 0, 0, 0, 0, 0, 0, 1, 0) + struct.pack(e + "6I", 0, 0, start, end - 1, 0, 0)


def label(name):
    text = name + b"\0" * (4 - len(name) % 4)
    return b"adtl" + b"labl" + struct.pack("<II", 4 + len(text), 1) + text


def fmt_ex(tag, ch, rate, avg, block, bits, extra):
    return struct.pack("<HHIIHHH", tag, ch, rate, avg, block, bits, len(extra)) + extra


# Speaker masks: mono = front centre, quad = front + back pairs, 5.1 = all of them.
MASKS = {1: 4, 2: 3, 4: 0x33, 6: 0x3F}


def wem_vorbis(ogg, kind, rate, ch, table, loop=None, name=None):
    packets, total = ogg_packets(ogg)
    ident, comment, setup, audio = packets[0], packets[1], packets[2], packets[3:]
    bs = ident[28]
    if kind == "modern":
        head, flags = strip_setup(setup, ch, table)
        stream = struct.pack("<H", len(head)) + head
        first = len(stream)
        body = [mod_packet(p, flags) for p in audio]
        stream += b"".join(struct.pack("<H", len(p)) + p for p in body)
        fields = bytearray(0x30)
        struct.pack_into("<HI", fields, 0, 0, ch | 1 << 8 | MASKS[ch] << 12)
        struct.pack_into("<I", fields, 6, total)
        struct.pack_into("<II", fields, 6 + 0x10, 0, first)
        fields[6 + 0x28], fields[6 + 0x29] = bs & 15, bs >> 4
        chunks = [(b"fmt ", fmt_ex(0xFFFF, ch, rate, len(stream) * rate // max(total, 1), 0, 0, bytes(fields)))]
    else:  # "triad": 2009-era files that keep the three standard Vorbis headers
        stream = b"".join(struct.pack("<Ii", len(p), 0) + p for p in (ident, comment, setup))
        first = len(stream)
        stream += b"".join(struct.pack("<Ii", len(p), 0) + p for p in audio)
        vorb = bytearray(0x28)
        struct.pack_into("<I", vorb, 0, total)
        struct.pack_into("<II", vorb, 0x18, 0, first)
        chunks = [(b"fmt ", fmt_ex(0xFFFF, ch, rate, 0, 0, 0, struct.pack("<HI", 0, MASKS[ch]))),
                  (b"vorb", bytes(vorb))]
    if loop:
        chunks.append((b"smpl", smpl(*loop)))
    if name:
        chunks.append((b"LIST", label(name)))
    return riff(chunks + [(b"data", stream)])


def wem_pcm(pcm, rate, ch, big=False, loop=None, name=None):
    e = ">" if big else "<"
    fmt = struct.pack(e + "HHIIHHHHI", 0xFFFE, ch, rate, rate * ch * 2, ch * 2, 16, 6, 0, MASKS[ch])
    if big:
        pcm = b"".join(pcm[i + 1:i + 2] + pcm[i:i + 1] for i in range(0, len(pcm), 2))
    chunks = [(b"fmt ", fmt)]
    if loop:
        chunks.append((b"smpl", smpl(*loop, big=big)))
    if name:
        chunks.append((b"LIST", label(name)))
    return riff(chunks + [(b"data", pcm)], big)


IMA_STEP = [int(x) for x in (
    "7 8 9 10 11 12 13 14 16 17 19 21 23 25 28 31 34 37 41 45 50 55 60 66 73 80 88 97 107 118 130 143 157 173 "
    "190 209 230 253 279 307 337 371 408 449 494 544 598 658 724 796 876 963 1060 1166 1282 1411 1552 1707 1878 "
    "2066 2272 2499 2749 3024 3327 3660 4026 4428 4871 5358 5894 6484 7132 7845 8630 9493 10442 11487 12635 13899 "
    "15289 16818 18500 20350 22385 24623 27086 29794 32767").split()]
IMA_IDX = [-1, -1, -1, -1, 2, 4, 6, 8]


def wem_ima(pcm, rate, ch):
    """Wwise IMA: 36-byte blocks per channel, 64 samples each."""
    s = struct.unpack("<%dh" % (len(pcm) // 2), pcm)
    out, idx = b"", [0] * ch
    for f in range(0, len(s) // ch - 64, 64):
        for c in range(ch):
            x = s[f * ch + c:(f + 64) * ch + c:ch]
            hist, i, nib = x[0], idx[c], []
            out += struct.pack("<hBB", hist, i, 0)
            for v in x[1:]:
                d = v - hist
                sign = 8 if d < 0 else 0
                n = min(7, abs(d) * 4 // IMA_STEP[i])
                delta = (2 * n + 1) * IMA_STEP[i] >> 3
                hist = max(-32768, min(32767, hist - delta if sign else hist + delta))
                i = max(0, min(88, i + IMA_IDX[n]))
                nib.append(n | sign)
            nib.append(0)
            idx[c] = i
            out += bytes(a | b << 4 for a, b in zip(nib[::2], nib[1::2]))
    extra = struct.pack("<HI", 0, MASKS[ch])
    return riff([(b"fmt ", fmt_ex(2, ch, rate, rate * ch * 36 // 64, 36 * ch, 4, extra)), (b"data", out)])


def wem_ptadpcm(seed, rate, ch, frames, block=0x24):
    """PtADPCM blocks with random, low-step nibbles: only decoding matters here."""
    r = random.Random(seed)
    out = b""
    for _ in range(frames):
        for _ in range(ch):
            h = r.randrange(-2000, 2000)
            nib = bytes(r.choice((5, 6, 7, 8, 9, 10)) | r.choice((5, 6, 7, 8, 9, 10)) << 4 for _ in range(block - 5))
            out += struct.pack("<hhB", h, h + r.randrange(-9, 9), r.randrange(0, 5)) + nib
    extra = struct.pack("<HI", 0, ch | 1 << 8 | MASKS[ch] << 12)
    return riff([(b"fmt ", fmt_ex(0x8311, ch, rate, 0, block * ch, 4, extra)), (b"data", out)])


# ---------------------------------------------------------------- audio
def synth_expr(seed, ch):
    """An ffmpeg aevalsrc expression: a chord with vibrato, a beat and some noise."""
    r = random.Random(seed)
    root = r.choice((110.0, 130.81, 146.83, 164.81, 98.0))
    outs = []
    for c in range(ch):
        parts = []
        for k, ratio in enumerate((1, 1.25, 1.5, 2, 3, 4.01, 6.02)):
            f = root * ratio * (1 + 0.001 * c)
            parts.append("%.3f*sin(2*PI*%.3f*t+%.2f*sin(2*PI*%.2f*t))*(0.6+0.4*sin(2*PI*%.3f*t))" % (
                0.16 / (1 + 0.5 * k), f, r.uniform(0.2, 2), r.uniform(3, 6), r.uniform(0.05, 0.4)))
        parts.append("0.5*exp(-9*mod(t,%.3f))*sin(2*PI*55*t)" % r.uniform(0.4, 0.7))
        parts.append("0.12*(random(%d)*2-1)*exp(-20*mod(t+0.2,%.3f))" % (c, r.uniform(0.2, 0.35)))
        outs.append("0.7*(" + "+".join(parts) + ")")
    return "|".join(outs)


def synth(ffmpeg, seed, rate, ch, secs, args):
    # mod() takes a comma, so the expression is quoted for the filter graph.
    src = "aevalsrc=exprs='%s':s=%d:d=%s:c=%s" % (
        synth_expr(seed, ch), rate, secs, {1: "mono", 2: "stereo", 4: "quad", 6: "5.1"}[ch])
    cmd = [ffmpeg, "-v", "error", "-f", "lavfi", "-i", src] + args + ["-"]
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def build(job):
    ffmpeg, spec = job
    kind, seed, rate, ch, secs, opt = spec
    if kind == "ptadpcm":
        return wem_ptadpcm(seed, rate, ch, int(secs * rate / 64))
    if kind in ("modern", "triad"):
        ogg = synth(ffmpeg, seed, rate, ch, secs,
                    ["-c:a", "libvorbis", "-q:a", str(opt.get("q", 4)), "-f", "ogg"])
        table = {parse_book(Bits(b), True): i for i, b in reversed(list(enumerate(load_codebooks()[1])))
                 } if kind == "modern" else None
        return wem_vorbis(ogg, kind, rate, ch, table, opt.get("loop"), opt.get("name"))
    pcm = synth(ffmpeg, seed, rate, ch, secs, ["-c:a", "pcm_s16le", "-f", "s16le"])
    if kind == "ima":
        return wem_ima(pcm, rate, ch)
    return wem_pcm(pcm, rate, ch, kind == "pcm_be", opt.get("loop"), opt.get("name"))


def pck(wems):
    """An AKPK package: header, language map, empty bank table, stream table, data."""
    langs = struct.pack("<III", 1, 12, 0) + "sfx\0".encode("utf-16le")
    banks = struct.pack("<I", 0)
    ext = struct.pack("<I", 0)
    table_size = 4 + 20 * len(wems)
    head = 8 + 20 + len(langs) + len(banks) + table_size + len(ext)
    at, rows, blob = (head + 15) & ~15, b"", b""
    base = at
    for i, w in enumerate(wems):
        rows += struct.pack("<IIIII", 100000 + i, 16, len(w), (base + len(blob)) // 16, 0)
        blob += w + b"\0" * (-len(w) % 16)
    d = b"AKPK" + struct.pack("<IIIIII", head - 8, 1, len(langs), len(banks), table_size, len(ext))
    d += langs + banks + struct.pack("<I", len(wems)) + rows + ext
    return d.ljust(base, b"\0") + blob


def sets():
    t = {
        "codecs": [
            ("modern", 1, 48000, 2, 3, {}), ("modern", 2, 44100, 1, 2, {}), ("modern", 3, 24000, 1, 2.5, {}),
            ("modern", 4, 32000, 2, 1.7, {"q": 7}), ("triad", 5, 48000, 2, 2, {}), ("triad", 6, 44100, 2, 2, {"q": 1}),
            ("pcm", 7, 44100, 2, 1.5, {}), ("pcm", 8, 48000, 1, 1.5, {}),
            ("ima", 10, 48000, 2, 2, {}), ("ima", 11, 36000, 1, 2, {}), ("ptadpcm", 12, 48000, 2, 1, {}),
            ("ptadpcm", 13, 44100, 1, 1, {}),
        ],
        "loops": [
            ("modern", 20, 48000, 2, 4, {"loop": (30000, 150000)}), ("pcm", 21, 44100, 2, 3, {"loop": (0, 132300)}),
            ("pcm", 22, 48000, 1, 2, {"loop": (1000, 60001), "name": b"battle_theme"}),
            ("triad", 23, 44100, 2, 2, {"loop": (5000, 80000)}),
        ],
        # Big-endian files get their own package: consoles never mix byte orders.
        "bigendian": [("pcm_be", 9, 22050, 1, 1, {}), ("pcm_be", 14, 48000, 2, 1, {})],
        "surround": [("pcm", 30, 48000, 6, 1.5, {}), ("triad", 31, 48000, 6, 2, {}), ("pcm", 32, 44100, 4, 1.5, {})],
        "tiny": [("pcm", 40, 48000, 1, 0.001, {}), ("pcm", 41, 44100, 2, 0.02, {}), ("modern", 42, 48000, 1, 0.05, {}),
                 ("pcm", 43, 8000, 1, 0.5, {}), ("pcm", 44, 96000, 2, 0.5, {})],
    }
    r = random.Random(7)
    b = {
        # Many short voice lines: process start-up dominates in the original.
        "voice": [("modern", 1000 + i, 48000 if i % 4 else 44100, 1, round(r.uniform(1, 5), 2), {"q": 3})
                  for i in range(150)],
        # A few long stereo tracks: encoding dominates.
        "music": [("modern", 2000 + i, 48000 if i % 3 else 44100, 2, round(r.uniform(60, 150), 1), {"q": 6})
                  for i in range(12)],
        # Uncompressed and ADPCM effects.
        "sfx": [(r.choice(("pcm", "pcm", "ptadpcm")), 3000 + i, r.choice((44100, 48000)), r.choice((1, 2)),
                 round(r.uniform(0.3, 4), 2), {}) for i in range(80)],
    }
    return {"test": t, "bench": b, "all": {**t, **b}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--set", default="test", choices=("test", "bench", "all"))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(a.jobs) as ex:
        for name, specs in sets()[a.set].items():
            wems = list(ex.map(build, [(a.ffmpeg, s) for s in specs]))
            data = pck(wems)
            open(os.path.join(a.out, name + ".pck"), "wb").write(data)
            print("%-10s %4d files %8.2f MB" % (name, len(wems), len(data) / 1e6), flush=True)


if __name__ == "__main__":
    main()
