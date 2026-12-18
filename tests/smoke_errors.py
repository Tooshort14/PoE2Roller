# Error messages shown later from a background thread must not crash (Python deletes "except ... as e" names).
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
a = m.App()
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1
class Label:
    def __init__(self): self.text = None
    def config(self, **k): self.text = k.get("text", self.text)
    configure = config
later = []
a.after = lambda ms, fn=None, *x: later.append(fn) if fn else None
class SyncThread:
    def __init__(self, target=None, daemon=None, args=()): self.t, self.a = target, args
    def start(self): self.t(*self.a)
m.threading.Thread = SyncThread
def boom(*x, **k): raise OSError("no route to host")
# Prices page: poe.ninja unreachable
a.mk_age = Label()
a._league_now = lambda: "Standard"
a.book.refresh = boom
a._mk_refresh()
for fn in later: fn()
check(a.mk_age.text == "Couldn't reach poe.ninja: no route to host", a.mk_age.text)
print(f"{ok} checks passed")
