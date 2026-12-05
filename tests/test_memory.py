import os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
from PIL import Image

try:
    import resource
except ImportError:  # Windows
    resource = None

SIDE = 3000
# 3000x3000 RGB is 27 MB. The checking process peaks well under LIMIT_MB when it works in
# bands and clearly over it when it holds whole-image copies. Value chosen from measurements.
LIMIT_MB = 120


def _maxrss_mb(raw):
    # Linux reports kilobytes, macOS bytes.
    return raw / (1024 * 1024 if sys.platform == "darwin" else 1024)


HELPER = """
import resource, subprocess, sys
subprocess.run([sys.executable, "-I", sys.argv[1], sys.argv[2]],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
"""


@unittest.skipIf(resource is None or not sys.platform.startswith(("linux", "darwin")),
                 "needs resource.getrusage on Linux or macOS")
class MemoryRegression(unittest.TestCase):
    def test_peak_memory_on_large_image(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "big.png")
            Image.frombytes("RGB", (SIDE, SIDE), os.urandom(SIDE * SIDE * 3)).save(p)
            # A child's ru_maxrss can start from its parent's size, and RUSAGE_CHILDREN is the
            # largest child so far. So a minimal helper process (small, fresh) runs seamcheck
            # and reports its own RUSAGE_CHILDREN: that is this one child, whatever size
            # the test process has.
            out = subprocess.run(
                [sys.executable, "-I", "-c", HELPER, os.path.join(ROOT, "seamcheck.py"), p],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
            peak = _maxrss_mb(float(out.stdout.strip()))
        if os.environ.get("SC_SHOW_PEAK"):
            print("peak_mb=%.1f" % peak, file=sys.stderr)
        self.assertLess(peak, LIMIT_MB, "seamcheck peak %.0f MB, limit %d MB" % (peak, LIMIT_MB))


if __name__ == "__main__":
    unittest.main()
