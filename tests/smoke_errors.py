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
a._league_now, real_leagues, m.AX.fetch_leagues = lambda: "Standard", m.AX.fetch_leagues, boom
a.book.refresh = boom
a._mk_refresh()
for fn in later: fn()
check(a.mk_age.text == "Couldn't reach poe.ninja: no route to host", a.mk_age.text); m.AX.fetch_leagues = real_leagues

# Prices page: the 3-to-1 card says what is unknown and shows only what pays
class Rows:
    def __init__(self): self.rows = []
    def get_children(self): return list(range(len(self.rows)))
    def delete(self, *a): self.rows = []
    def insert(self, _p, _w, values): self.rows.append(values)
a.mk_pay, a.mk_pay_note, kept = Rows(), Label(), (a.book.prices, a.book.volumes)
a.book.prices, a.book.volumes = {}, {}
a._mk_pays(); check(not a.mk_pay.rows and "Refresh the prices" in a.mk_pay_note.text, a.mk_pay_note.text)
a.book.prices = {"storm rune": .01, "greater storm rune": .05, "iron rune": .01, "greater iron rune": .02, "essence of haste": .1}
a.book.volumes = {"storm rune": 900, "greater storm rune": 2}
a._mk_pays()
check([r[:2] for r in a.mk_pay.rows] == [("Storm Rune", "Greater Storm Rune")] and a.mk_pay.rows[0][4].startswith("+") and a.mk_pay.rows[0][5] == "little traded", a.mk_pay.rows)
check(a.mk_pay_note.text.startswith("1 of the 2 known recipes") and "Estimates" in a.mk_pay_note.text, a.mk_pay_note.text)
a.book.prices, a.book.volumes = kept
print(f"{ok} checks passed")
