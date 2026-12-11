#!/usr/bin/env python3
"""Run seamcheck on every PNG under a folder (used by action.yml, usable alone).

    python3 tools/check_folder.py FOLDER [--exclude GLOB]... [--args="SEAMCHECK ARGS"]

One line per file, then a summary. Exit code: 0 every file tiles, 1 at least one
seam, 2 no seam but at least one file could not be checked (or no PNG found).
If --summary-file cannot be written, one line goes to stderr and the exit code is still the folder verdict.
--quiet is not allowed in --args either (it would empty the per-file numbers; exit 2).
--fix, --preview and --annotate are not allowed in --args: a check must not write
files unless asked with --annotate-dir DIR, which writes one annotated PNG per
failing file into DIR (created if absent; names are unique and never overwrite).
"""
import argparse
import contextlib
import fnmatch
import hashlib
import io
import os
import shlex
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import seamcheck  # noqa: E402

tesc = seamcheck.esc  # terminal-safe text for names taken from the command line


def find_pngs(root, excludes, unreadable=None, special=None):
    found = []
    walk_error = (lambda e: unreadable.append(e.filename)) if unreadable is not None else None
    for dirpath, dirs, files in os.walk(root, onerror=walk_error):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files):
            if not name.lower().endswith(".png"):
                continue
            path = os.path.join(dirpath, name)
            if path.startswith("-"):
                path = "." + os.sep + path  # not an option for seamcheck
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if any(fnmatch.fnmatch(rel, g) for g in excludes):
                continue
            if special is not None:
                try:
                    regular = stat.S_ISREG(os.stat(path).st_mode)
                except OSError:
                    regular = True  # dangling link and the like: seamcheck reports it
                if not regular:  # a FIFO or device would block the read forever
                    special.append((rel, path))
                    continue
            found.append((rel, path))
    return found


def annotate_name(rel, outdir, taken):
    """A name in outdir for rel: flattened path plus a short hash of it, so the same
    basename in two folders never collides; never an existing file or a used name."""
    stem = rel[:-4] if rel.lower().endswith(".png") else rel
    flat = "".join(c if c.isalnum() or c in "-_." else "_" for c in stem.replace("/", "__"))
    flat = flat.lstrip(".-")
    while len(flat.encode("utf-8", "replace")) > 100:  # file name limit is 255 bytes, not characters
        flat = flat[:-1]
    flat = flat or "image"
    tag = hashlib.sha1(rel.encode("utf-8", "surrogateescape")).hexdigest()[:8]
    n = 0
    while True:
        name = "%s-%s%s.annotated.png" % (flat, tag, "" if n == 0 else "-%d" % n)
        path = os.path.join(outdir, name)
        if name not in taken and not os.path.lexists(path):
            taken.add(name)
            return path
        n += 1


def esc(text, prop=False):
    """Escape text for a GitHub workflow command."""
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        text = text.replace(":", "%3A").replace(",", "%2C")
    return text


def plain(text):
    """Text safe to print on a line of its own: no control characters, and it
    cannot start with '::' (which GitHub reads as a workflow command)."""
    text = "".join(c if c.isprintable() else "?" for c in text)
    return "./" + text if text.startswith("::") else text


def main(argv=None):
    p = seamcheck._Parser(description=__doc__, allow_abbrev=False,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")  # put "--" before it if the name starts with a dash
    p.add_argument("--exclude", action="append", default=[],
                   help="glob on the path relative to FOLDER (repeatable)")
    p.add_argument("--args", default="", help="extra seamcheck options, one string")
    p.add_argument("--annotate-dir", metavar="DIR",
                   help="write an annotated PNG for each failing file into DIR")
    p.add_argument("--summary-file", help="also write a Markdown table here")
    argv = list(sys.argv[1:] if argv is None else argv)
    # argparse refuses a value that starts with "--" after a separate "--args";
    # join the pair so that --args "--exact" works like --args=--exact.
    for i, t in enumerate(argv):
        if t == "--args" and i + 1 < len(argv):
            argv[i:i + 2] = ["--args=" + argv[i + 1]]
            break
    a = p.parse_args(argv)
    if not os.path.isdir(a.folder):
        print("check_folder: not a folder: %s" % tesc(a.folder), file=sys.stderr)
        return 2
    try:
        extra = shlex.split(a.args)
    except ValueError as e:
        print("check_folder: cannot read --args: %s" % tesc(e), file=sys.stderr)
        return 2
    for x in extra:
        name = x.split("=", 1)[0]
        if name == "--help" or (name.startswith("-h") and not name.startswith("--")):
            print("check_folder: %s is not allowed here" % tesc(x), file=sys.stderr)
            return 2
        # argparse accepts abbreviations such as --fi, so refuse every prefix
        if name.startswith("--") and len(name) >= 3 and any(
                w.startswith(name) for w in ("--fix", "--preview", "--annotate", "--quiet")):
            print("check_folder: %s is not allowed here" % tesc(x), file=sys.stderr)
            return 2
    unreadable = []
    special = []
    pngs = find_pngs(a.folder, a.exclude, unreadable, special)
    if a.summary_file:
        # the summary is appended to: never to a file this run is checking
        for _, q in pngs + special:
            try:
                same = os.path.samefile(q, a.summary_file)
            except OSError:
                same = False
            if same:
                print("check_folder: --summary-file is an input file: %s" % tesc(a.summary_file), file=sys.stderr)
                return 2
    if a.annotate_dir is not None:
        adir = os.path.realpath(a.annotate_dir)
        if os.path.exists(adir) and not os.path.isdir(adir):
            print("check_folder: not a folder: %s" % tesc(a.annotate_dir), file=sys.stderr)
            return 2
        # never check our own earlier output
        pngs = [(r, q) for r, q in pngs
                if os.path.dirname(os.path.realpath(q)) != adir]
    taken = set()
    if not pngs and not special:
        print("check_folder: no PNG files found under %s" % tesc(a.folder), file=sys.stderr)
        return 2
    seams = 0
    errors = len(unreadable) + len(special)
    rows = []
    for d in unreadable:
        d = os.path.relpath(d, a.folder).replace(os.sep, "/")
        print("::error file=%s::%s" % (plain(esc(d, True)), "folder cannot be read"))
        print("%s  ERROR  folder cannot be read" % plain(d))
        rows.append((plain(d), "ERROR", "folder cannot be read"))
    for rel, _ in special:
        print("::error file=%s::%s" % (plain(esc(rel, True)), "not a regular file, skipped"))
        print("%s  ERROR  not a regular file, skipped" % plain(rel))
        rows.append((plain(rel), "ERROR", "not a regular file, skipped"))
    for rel, path in pngs:
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = seamcheck.main([path] + extra)
        except SystemExit as e:  # bad option text from argparse
            rc = 2 if e.code in (None, 2) else int(e.code)
        lines = [l for l in out.getvalue().splitlines() if "->" in l]
        # colour lines keep only their numbers; --alpha lines keep their label
        detail = "; ".join(l if l.startswith("alpha ") else
                           l.split(": ", 1)[1] if ": " in l else l for l in lines)
        if rc == 0:
            status = "OK"
        elif rc == 1:
            status = "SEAM"
            seams += 1
            print("::error file=%s::%s" % (plain(esc(rel, True)), plain(esc("seam found (%s)" % detail))))
            if a.annotate_dir is not None:
                try:
                    os.makedirs(a.annotate_dir, exist_ok=True)
                    target = annotate_name(rel, a.annotate_dir, taken)
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        arc = seamcheck.main([path] + extra + ["--annotate", target])
                    if arc != 1:
                        raise OSError("annotation not written")
                    detail += "; annotated: " + os.path.basename(target)
                except (OSError, SystemExit) as e:
                    print("check_folder: cannot annotate %s: %s" % (tesc(rel), tesc(e)), file=sys.stderr)
        else:
            status = "ERROR"
            errors += 1
            detail = (err.getvalue().strip().splitlines() or ["cannot check"])[-1]
            print("::error file=%s::%s" % (plain(esc(rel, True)), plain(esc(detail))))
        print("%s  %s  %s" % (plain(rel), status, plain(detail)))
        rows.append((plain(rel), status, plain(detail)))
    print("%d checked, %d with a seam, %d could not be checked" % (len(pngs) + len(special), seams, errors))
    if a.summary_file:
        try:
            with open(a.summary_file, "a") as f:
                f.write("| file | result | numbers |\n|---|---|---|\n")
                for rel, st, d in rows:
                    f.write("| `%s` | %s | %s |\n" % (rel.replace("|", "\\|"), st, d.replace("|", "\\|")))
                f.write("\n%d checked, %d with a seam, %d could not be checked\n" % (len(pngs) + len(special), seams, errors))
        except OSError as e:
            # The folder verdict stays the exit code: a summary that cannot be written must not look like a seam.
            print("check_folder: cannot write summary file %s: %s" % (tesc(a.summary_file), tesc(e.strerror or e)), file=sys.stderr)
    return 1 if seams else (2 if errors else 0)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # a forced-ASCII stream: escape, do not traceback
        try:
            _s.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError, OSError):
            pass
    sys.exit(main())
