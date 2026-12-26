"""Runs the tests side by side, on Windows, Mac or Linux. Nothing is clicked: the game and the window are stubbed.

    python tests/run_all.py            every test
    python tests/run_all.py --quick    leaves out the slow ones (SLOW)
"""
import glob
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SLOW = ("smoke_guide.py", "smoke_transaug.py", "smoke_chaos.py", "smoke_lang.py", "smoke_search.py")      # 80% of the total time


def run(path):
    start = time.time()
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    try:
        p = subprocess.run([sys.executable, path], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        ok, out = p.returncode == 0, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        ok, out = False, "took longer than 10 minutes"
    return os.path.basename(path), ok, time.time() - start, out


def main():
    quick = "--quick" in sys.argv[1:]
    tests = sorted(glob.glob(os.path.join(HERE, "smoke_*.py")) + glob.glob(os.path.join(HERE, "test_*.py")))
    slow = [t for t in tests if os.path.basename(t) in SLOW]
    tests = ([] if quick else slow) + [t for t in tests if t not in slow]       # slow ones start first
    if not tests:
        sys.exit("No tests found")
    start = time.time()
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        results = list(pool.map(run, tests))
    failed = [r for r in results if not r[1]]
    for name, _ok, secs, out in failed:
        print(f"FAIL {name} ({secs:.1f}s)")
        print("   " + "\n   ".join(out.strip().splitlines()[-8:]))
    left_out = f", {len(slow)} slow ones not run" if quick and slow else ""
    print(f"{len(results) - len(failed)} of {len(results)} tests passed in {time.time() - start:.0f}s{left_out}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
