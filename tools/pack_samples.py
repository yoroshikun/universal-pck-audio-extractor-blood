#!/usr/bin/env python3
"""Write tests/fixtures/samples.bin: every 101st sample of each fixture, in the order of the packages.

Usage: pack_samples.py WAV_FOLDER

WAV_FOLDER is `output/wav` after converting tests/fixtures/*.pck with "cleanup": false, on a Mac: a
build whose samples match expected.txt.
"""
import array
import os
import re
import sys

out = array.array("h")
for package in sorted(os.listdir(sys.argv[1])):
    folder = os.path.join(sys.argv[1], package)
    number = lambda name: int(re.match(r"\d+", name[len(package) + 1:]).group())
    for name in sorted(os.listdir(folder), key=number):
        with open(os.path.join(folder, name), "rb") as f:
            out.extend(array.array("h", f.read()[44:])[::101])
with open(os.path.join(os.path.dirname(__file__), "../tests/fixtures/samples.bin"), "wb") as f:
    f.write(out.tobytes())
