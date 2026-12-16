"""Keeps docs/first-run.md honest: builds its tiles from the page's own script
and checks the quoted output lines and exit codes."""
import os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "docs", "first-run.md")


def doc_script():
    text = open(DOC, encoding="utf-8").read()
    i = text.index("    import math")
    j = text.index("\n\n", text.index("    clean.save"))
    return "\n".join(l[4:] for l in text[i:j].split("\n")) + "\n"


class FirstRunDoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sc-firstrun-")
        path = os.path.join(cls.tmp, "make_tiles.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(doc_script())
        r = subprocess.run([sys.executable, "-I", "-B", path], cwd=cls.tmp)
        assert r.returncode == 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def sc(self, *args):
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(ROOT, "seamcheck.py"), *args],
                           cwd=self.tmp, capture_output=True, text=True)
        return r.returncode, r.stdout.splitlines()

    def test_seamed(self):
        rc, out = self.sc("seamed.png")
        self.assertEqual(rc, 1)
        self.assertEqual(out[0], "left/right: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM")
        self.assertEqual(out[1], "top/bottom: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM")
        self.assertEqual(out[2], "DOES NOT TILE")

    def test_clean(self):
        rc, out = self.sc("clean.png")
        self.assertEqual(rc, 0)
        self.assertEqual(out[0], "left/right: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok")
        self.assertEqual(out[1], "top/bottom: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok")
        self.assertEqual(out[2], "TILES")

    def test_exact(self):
        rc, out = self.sc("clean.png", "--exact")
        self.assertEqual(rc, 1)
        self.assertEqual(out[0], "left/right: seam mean 3.33 max 10, interior mean 2.06, edges differ -> SEAM")
        self.assertEqual(out[1], "top/bottom: seam mean 3.33 max 10, interior mean 2.06, edges differ -> SEAM")
        self.assertEqual(out[2], "DOES NOT TILE")


if __name__ == "__main__":
    unittest.main()
