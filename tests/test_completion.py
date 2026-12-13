"""The bash completion must offer every option that --help lists."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "completions", "seamcheck.bash")


def help_flags():
    out = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "seamcheck.py"), "--help"],
                         capture_output=True, text=True, check=True).stdout
    flags = set()
    for line in out.splitlines():
        if re.match(r"^  -", line):  # option lines only, not wrapped prose
            flags.update(re.findall(r"(?<![\w-])(--?[A-Za-z][\w-]*)", line.split("  ", 2)[1]))
    return flags


def offered(script_path):
    """Source the script in bash and return what completing a lone dash offers."""
    cmd = ('source "$1"; COMP_WORDS=(seamcheck.py -); COMP_CWORD=1; _seamcheck; '
           'printf "%s\\n" "${COMPREPLY[@]}"')
    r = subprocess.run(["bash", "-c", cmd, "bash", script_path],
                       capture_output=True, text=True, check=True)
    return set(r.stdout.split())


def missing(script_path):
    return help_flags() - offered(script_path)


class CompletionTest(unittest.TestCase):
    def test_help_parse_is_sane(self):
        flags = help_flags()
        self.assertIn("--ratio", flags)
        self.assertIn("-h", flags)
        self.assertGreaterEqual(len(flags), 10)

    def test_every_flag_offered(self):
        self.assertEqual(missing(SCRIPT), set())

    def test_mutation_missing_flag_is_detected(self):
        with open(SCRIPT) as f:
            text = f.read()
        mutated = text.replace(" --lenient", "", 1)
        self.assertNotEqual(mutated, text)
        with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "tests")) as d:
            p = os.path.join(d, "mutant.bash")
            with open(p, "w") as f:
                f.write(mutated)
            self.assertEqual(missing(p), {"--lenient"})


if __name__ == "__main__":
    unittest.main()
