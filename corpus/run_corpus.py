#!/usr/bin/env python3
"""Run seamcheck's real CLI on every corpus texture; print a confusion table.

Usage: run_corpus.py WORKDIR   (generates into WORKDIR, then checks)
Exit 0 always unless seamcheck cannot run (exit 2) on a file.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SC = os.path.join(HERE, "..", "seamcheck.py")
sys.path.insert(0, HERE)
import make_corpus  # noqa: E402

SETTINGS = [("--ratio 1.0", ["--ratio", "1.0"]),
            ("default (--ratio 2.0)", []),
            ("--ratio 4.0", ["--ratio", "4.0"]),
            ("--exact", ["--exact"])]


def main(work):
    make_corpus.main(work)
    with open(os.path.join(work, "manifest.json")) as fh:
        man = json.load(fh)
    for label, extra in SETTINGS:
        tp = fn = fp = tn = 0
        misses = []
        for m in man:
            r = subprocess.run([sys.executable, SC, os.path.join(work, m["file"])] + extra,
                               capture_output=True, text=True)
            if r.returncode == 2:
                sys.exit("seamcheck could not run on " + m["file"] + r.stderr)
            says_tiles = r.returncode == 0
            if m["tileable"] and says_tiles: tn += 1
            elif m["tileable"]: fp += 1; misses.append((m["file"], "false alarm"))
            elif says_tiles: fn += 1; misses.append((m["file"], "missed seam"))
            else: tp += 1
        print("\n== %s ==" % label)
        print("                    says TILES   says SEAM")
        print("truly tileable  %10d  %10d" % (tn, fp))
        print("truly seamed    %10d  %10d" % (fn, tp))
        for f, why in misses:
            print("  %s: %s" % (why, f))


if __name__ == "__main__":
    main(sys.argv[1])
