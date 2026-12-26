#!/usr/bin/env python3
"""Draw the desktop app's icon: Blood's drop on a near-black tile. Needs nothing but Python.
    tools/make_icon.py        # writes gui/assets/icon.{icns,ico,png}
"""
import math
import pathlib
import struct
import zlib

GROUND, RED = (0x0F, 0x0D, 0x0D), (0xDC, 0x1F, 0x3A)


def cover(distance):
    """How much of a pixel is inside a shape whose edge is `distance` pixels away."""
    return min(1.0, max(0.0, 0.5 - distance))


def tile(x, y, half, radius):
    dx, dy = abs(x) - half + radius, abs(y) - half + radius
    return math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - radius


def drop(x, y, k):
    """The drop is what a string around a small and a large circle encloses (`drop_mark` in theme.blood)."""
    x, y = abs(x) / k, y / k + 225.27 - 20
    small, large, apart = 20.0, 158.0, 272.54
    b = (small - large) / apart
    a = math.sqrt(1 - b * b)
    along = -b * x + a * y
    if along < 0:
        return (math.hypot(x, y) - small) * k
    if along > a * apart:
        return (math.hypot(x, y - apart) - large) * k
    return (x * a + y * b - small) * k


def png(size, margin):
    """`margin` is the part of the width left free on each side, as macOS wants."""
    half = size * (0.5 - margin)
    k = half * 1.16 / 450.54
    rows = bytearray()
    for j in range(size):
        rows.append(0)
        for i in range(size):
            x, y = i + 0.5 - size / 2, j + 0.5 - size / 2
            on = cover(drop(x, y, k))
            rows += bytes(round(g + (r - g) * on) for g, r in zip(GROUND, RED))
            rows.append(round(255 * cover(tile(x, y, half, half * 0.45))))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")


def main():
    out = pathlib.Path(__file__).resolve().parent.parent / "gui/assets"
    mac = {n: png(n, 100 / 1024) for n in (32, 64, 128, 256, 512, 1024)}
    kinds = [(b"ic11", 32), (b"ic12", 64), (b"ic07", 128), (b"ic13", 256), (b"ic08", 256), (b"ic14", 512), (b"ic09", 512), (b"ic10", 1024)]
    body = b"".join(kind + struct.pack(">I", len(mac[n]) + 8) + mac[n] for kind, n in kinds)
    (out / "icon.icns").write_bytes(b"icns" + struct.pack(">I", len(body) + 8) + body)

    sizes = (16, 24, 32, 48, 64, 256)
    images = [png(n, 0) for n in sizes]
    at = 6 + 16 * len(sizes)
    ico = struct.pack("<HHH", 0, 1, len(sizes))
    for n, image in zip(sizes, images):
        ico += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(image), at)
        at += len(image)
    (out / "icon.ico").write_bytes(ico + b"".join(images))
    (out / "icon.png").write_bytes(images[-1])


main()
