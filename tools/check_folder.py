#!/usr/bin/env python3
"""Run seamcheck on every PNG under a folder (used by action.yml, usable alone).

    python3 tools/check_folder.py FOLDER [--exclude GLOB]... [--args="SEAMCHECK ARGS"]

One line per file, then a summary. Exit code: 0 every file tiles, 1 at least one
seam, 2 no seam but at least one file could not be checked (or no PNG found).
--fix and --preview are not allowed in --args: a check must not write files.
"""
import argparse
import contextlib
import fnmatch
import io
import os
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import seamcheck  # noqa: E402


def find_pngs(root, excludes):
    found = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files):
            if not name.lower().endswith(".png"):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if any(fnmatch.fnmatch(rel, g) for g in excludes):
                continue
            found.append((rel, path))
    return found


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")
    p.add_argument("--exclude", action="append", default=[],
                   help="glob on the path relative to FOLDER (repeatable)")
    p.add_argument("--args", default="", help="extra seamcheck options, one string")
    p.add_argument("--summary-file", help="also write a Markdown table here")
    a = p.parse_args(argv)
    if not os.path.isdir(a.folder):
        print("check_folder: not a folder: %s" % a.folder, file=sys.stderr)
        return 2
    extra = shlex.split(a.args)
    for bad in ("--fix", "--preview"):
        if any(x == bad or x.startswith(bad + "=") for x in extra):
            print("check_folder: %s is not allowed here" % bad, file=sys.stderr)
            return 2
    pngs = find_pngs(a.folder, a.exclude)
    if not pngs:
        print("check_folder: no PNG files found under %s" % a.folder, file=sys.stderr)
        return 2
    seams = errors = 0
    rows = []
    for rel, path in pngs:
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = seamcheck.main([path] + extra)
        except SystemExit as e:  # bad option text from argparse
            rc = 2 if e.code in (None, 2) else int(e.code)
        lines = [l for l in out.getvalue().splitlines() if "->" in l]
        detail = "; ".join(l.split(": ", 1)[1] if ": " in l else l for l in lines)
        if rc == 0:
            status = "OK"
        elif rc == 1:
            status = "SEAM"
            seams += 1
            print("::error file=%s::seam found (%s)" % (rel, detail))
        else:
            status = "ERROR"
            errors += 1
            detail = (err.getvalue().strip().splitlines() or ["cannot check"])[-1]
            print("::error file=%s::%s" % (rel, detail))
        print("%s  %s  %s" % (rel, status, detail))
        rows.append((rel, status, detail))
    print("%d checked, %d with a seam, %d could not be checked" % (len(pngs), seams, errors))
    if a.summary_file:
        with open(a.summary_file, "a") as f:
            f.write("| file | result | numbers |\n|---|---|---|\n")
            for rel, st, d in rows:
                f.write("| `%s` | %s | %s |\n" % (rel.replace("|", "\\|"), st, d.replace("|", "\\|")))
            f.write("\n%d checked, %d with a seam, %d could not be checked\n" % (len(pngs), seams, errors))
    return 1 if seams else (2 if errors else 0)


if __name__ == "__main__":
    sys.exit(main())
