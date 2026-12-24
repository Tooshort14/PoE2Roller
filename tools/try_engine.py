"""Asks a packed app for its damage check, the way its window does: python tools/try_engine.py PROGRAM. Used to test a build before a release."""
import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_build as BD
import poe2_engine as EN

with open(os.path.join(ROOT, "tests", "builds", "spark_026.xml"), encoding="utf-8") as f:
    xml = f.read()
start, got, done = time.time(), {}, threading.Event()
engine = EN.Engine([os.path.abspath(sys.argv[1]), EN.FLAG])
engine.load(xml, lambda r, err: (got.update(r=r, err=err), done.set()), BD.Build(xml).stats)
done.wait(120)
n, apart = EN.check(BD.Build(xml).stats, got["r"]["now"]) if got.get("r") else (0, ["nothing"])
print(f"engine {engine.version or '?'} after {time.time() - start:.1f} s, {n} numbers compared, different: {apart} {got.get('err') or ''}")
engine.close()
sys.exit(0 if n and not apart else 1)
