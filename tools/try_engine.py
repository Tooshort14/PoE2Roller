"""Asks a packed app for its damage check, the way its window does: python tools/try_engine.py PROGRAM. Used to test a build before a release."""
import glob
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe2_build as BD
import poe2_engine as EN

with open(os.path.join(ROOT, "tests", "builds", "spark_026.xml"), encoding="utf-8") as f:
    xml = f.read()
before = set(glob.glob(os.path.join(tempfile.gettempdir(), "_MEI*")))
start, got, done = time.time(), {}, threading.Event()
engine = EN.Engine([os.path.abspath(sys.argv[1]), EN.FLAG])
engine.load(xml, lambda r, err: (got.update(r=r, err=err), done.set()), BD.Build(xml).stats)
done.wait(120)
n, apart = EN.check(BD.Build(xml).stats, got["r"]["now"]) if got.get("r") else (0, ["nothing"])
print(f"engine {engine.version or '?'} after {time.time() - start:.1f} s, {n} numbers compared, different: {apart} {got.get('err') or ''}")
ring, why, asked = "Rarity: RARE\nDoom Loop\nTopaz Ring\nItem Level: 80\nImplicits: 1\n+30% to Lightning Resistance\n+110 to maximum Life", {}, threading.Event()
engine.ask("why", {"slot": "Ring 1", "text": ring, "dress": False, "goals": {}}, lambda r, err: (why.update(r=r, err=err), asked.set()))
asked.wait(60)
r = why.get("r") or {}
arrow = bool(r.get("survivability")) and all(r.get(k) for k in ("new", "gone", "numbers"))          # which stats of an item do it
print(f"the arrow: {r.get('new')} new, {len(r.get('gone') or [])} gone {why.get('err') or ''}")
p = engine.p
engine.close()
try:
    code = p.wait(30)                                             # it ends by itself...
except Exception:
    code = "still running"
time.sleep(1)
left = set(glob.glob(os.path.join(tempfile.gettempdir(), "_MEI*"))) - before             # ...and takes the folder it unpacked itself into with it
print(f"stopped: {code}, folders left behind: {len(left)}")
sys.exit(0 if n and not apart and arrow and code == 0 and not left else 1)
