"""pre-commit entry point: run seamcheck on every file given on the command line.

    seamcheck-hook [--ratio R] [--exact] [--alpha] FILE [FILE ...]

Prints seamcheck's output for each file, headed by its name. Exit code: 1 if
any file has a seam, else 2 if any file could not be checked, else 0.
"""
import argparse
import sys

import seamcheck


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ratio", type=float)
    p.add_argument("--exact", action="store_true")
    p.add_argument("--alpha", action="store_true")
    p.add_argument("files", nargs="+")
    a = p.parse_args(argv)
    opts = []
    if a.ratio is not None:
        opts += ["--ratio", repr(a.ratio)]
    if a.exact:
        opts.append("--exact")
    if a.alpha:
        opts.append("--alpha")
    seams = errors = 0
    for f in a.files:
        print("== %s" % seamcheck.esc(f))
        sys.stdout.flush()
        try:
            rc = seamcheck.main(opts + ["--", f])
        except SystemExit as e:  # bad option text from argparse
            rc = 2 if e.code in (None, 2) else int(e.code)
        seams += rc == 1
        errors += rc not in (0, 1)
    return 1 if seams else (2 if errors else 0)


if __name__ == "__main__":
    sys.exit(main())
