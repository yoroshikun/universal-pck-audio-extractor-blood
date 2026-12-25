#!/usr/bin/env python3
"""Time extractor builds on the same packages, taking turns.

Usage: bench.py --resources DIR --pck FILE [--pck FILE ...] [--runs N] NAME=PROGRAM ...

DIR is a `resources` folder with config.json and whatever else a program expects there (the
original needs lib/quickbms). Each run gets a new copy in a temporary folder. The first round
only warms the file cache, and isn't counted. Tools the original calls must be on PATH. A run that
takes over 15 seconds counts as hung (the original sometimes deadlocks) and is left out of the times.
"""
import argparse
import os
import resource
import shutil
import statistics
import subprocess
import tempfile
import time


def run(program, resources, pck):
    with tempfile.TemporaryDirectory() as top:
        root = os.path.join(top, "resources")
        shutil.copytree(resources, root, ignore=shutil.ignore_patterns("input", "output", "processing"))
        os.mkdir(os.path.join(root, "input"))
        shutil.copy(pck, os.path.join(root, "input"))
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.perf_counter()
        try:
            r = subprocess.run([program], cwd=top, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=15)
        except subprocess.TimeoutExpired:
            return None
        wall = time.perf_counter() - start
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        if r.returncode:
            raise SystemExit(f"{program}: exit {r.returncode}: {r.stderr.decode()[-400:]}")
        made = sum(len(names) for _, _, names in os.walk(os.path.join(root, "output")))
        cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
        return wall, cpu, made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resources", required=True)
    ap.add_argument("--pck", action="append", required=True)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("programs", nargs="+")
    args = ap.parse_args()
    programs = [p.split("=", 1) for p in args.programs]
    programs = [(name, os.path.abspath(path)) for name, path in programs]
    for name, path in programs:
        print(f"{name}: {os.path.getsize(path):,} bytes")
    for pck in args.pck:
        times = {name: [] for name, _ in programs}
        hung = {name: 0 for name, _ in programs}
        for i in range(args.runs + 1):
            for name, path in programs:
                r = run(path, args.resources, pck)
                if r is None:
                    hung[name] += 1
                elif i:
                    times[name].append(r)
        base = statistics.median(t[0] for t in times[programs[0][0]])
        for name, _ in programs:
            wall = [t[0] for t in times[name]]
            mid = statistics.median(wall)
            print(f"{os.path.basename(pck):12} {name:10} {mid:7.3f} s ({min(wall):.3f}-{max(wall):.3f})"
                  f"  cpu {statistics.median(t[1] for t in times[name]):6.2f} s"
                  f"  {times[name][0][2]} files  {base / mid:.1f}x"
                  + (f"  ({hung[name]} runs hung)" if hung[name] else ""), flush=True)


if __name__ == "__main__":
    main()
