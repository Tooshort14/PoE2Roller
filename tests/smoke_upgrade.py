# Build crafter: upgrade paths. An item of an earlier stage that a later stage wants on the same base can be crafted on instead of starting
# over; the later stage's total then counts only the extra work. Stubbed tkinter, no network; the route search is the real one in one place.
# Run: python tests/smoke_upgrade.py
import os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_pobcraft as PC, poe2_guide as GD
from types import SimpleNamespace as NS
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# ---------------------------------------------------------------- which item can become which
def it(name, base, wants, rarity="rare", corrupted=False):
    return NS(name=name, base=base, rarity=rarity, corrupted=corrupted, wants=set(wants))
W = lambda x: x.wants
def named(stages):
    return {k.name: (t, e.name) for k, (t, e) in ((k, v) for k, v in ((next(i for _t, its in stages for i in its if id(i) == key), v) for key, v in PC.upgrade_map(stages, W).items()))}
a1, a2 = it("early ring", "Ruby Ring", "ab"), it("late ring", "Ruby Ring", "abc")
check(named([("A", [a1]), ("B", [a2])]) == {"late ring": ("A", "early ring")}, "same base, two stats stay")
check(named([("A", [a1]), ("B", [it("x", "Topaz Ring", "abc")])]) == {}, "another base: nothing to keep")
check(named([("A", [it("e", "Ruby Ring", "axy")]), ("B", [a2])]) == {}, "one stat of three stays: starting over is the better plan")
check(named([("A", [it("e", "Ruby Ring", "a")]), ("B", [a2])]) == {"late ring": ("A", "e")}, "everything on it stays, also when it's one stat")
check(named([("A", [it("e", "Ruby Ring", "ab", corrupted=True)]), ("B", [a2])]) == {}, "a corrupted item can't be crafted on")
check(named([("A", [it("e", "Ruby Ring", "ab", rarity="unique")]), ("B", [a2])]) == {}, "uniques neither")
check(named([("A", [it("e", "Ruby Ring", "")]), ("B", [a2])]) == {}, "nothing the planner knows")
l1, l2 = it("L1", "Ruby Ring", "abcd"), it("L2", "Ruby Ring", "abce")
check(named([("A", [it("e", "Ruby Ring", "abd")]), ("B", [l2, l1])]) == {"L1": ("A", "e")}, "one item can only become one: the closest")
m1 = it("mid", "Ruby Ring", "abc")
check(named([("A", [a1]), ("M", [m1]), ("B", [l1])]) == {"mid": ("A", "early ring"), "L1": ("M", "mid")}, "from stage to stage, not from the first one again")
check(named([("A", [a1]), ("M", [it("other", "Topaz Ring", "abc")]), ("B", [l1])]) == {"L1": ("A", "early ring")}, "a stage without it in between: kept in the stash")
check(named([("A", [a1])]) == {} and PC.upgrade_map([], W) == {}, "nothing before the first stage")

# ---------------------------------------------------------------- what it costs: only the extra work
def res(spent, done, runs, costs, uses, unknown=()):
    r = GD.Result(None) if False else NS(spent=spent, done=done, runs=runs, costs=costs, uses=uses, cost_unknown=set(unknown))
    r.mean_cost = lambda: r.spent / r.done if r.done else float("inf")
    r.per_item = lambda n: r.uses.get(n, 0) / r.done if r.done else 0.0
    r.pct_cost = lambda q: sorted(r.costs)[min(len(r.costs) - 1, int(q * len(r.costs)))]
    return r
up = PC.upgrade_cost(res(60.0, 10, 10, [6.0] * 10, {GD.BASE: 10, "Exalted Orb": 20}), 5.0, "early ring")
check(abs(up["cost"] - 1.0) < 1e-9 and abs(up["bad"] - 1.0) < 1e-9 and up["uses"] == {"Exalted Orb": 2.0} and not up["unknown"] and up["again"] == 0, ("the item itself is paid in its own stage", up))
up = PC.upgrade_cost(res(110.0, 10, 10, [6.0] * 8 + [31.0] * 2, {GD.BASE: 20, "Exalted Orb": 20}), 5.0, "early ring")
check(abs(up["cost"] - 6.0) < 1e-9 and up["uses"] == {"Exalted Orb": 2.0, "early ring (another one)": 1.0} and up["again"] == 1, ("a craft that goes wrong needs another one", up))
up = PC.upgrade_cost(res(10.0, 10, 10, [1.0] * 10, {GD.BASE: 20, "Exalted Orb": 20}), None, "early ring")
check(up["unknown"] == ["another early ring"], ("its price isn't known: unknown, not free", up))
up = PC.upgrade_cost(res(10.0, 10, 10, [1.0] * 10, {GD.BASE: 10, "Exalted Orb": 20}), None, "early ring")
check(up["unknown"] == [] and up["cost"] == 1.0, "it never goes wrong: its price doesn't matter")
up = PC.upgrade_cost(res(10.0, 10, 10, [1.0] * 10, {GD.BASE: 10}, ("Omen of Light", GD.BASE)), 1.0, "early ring"); check(up["unknown"] == ["Omen of Light"], up)
check(PC.upgrade_cost(None, 1.0, "x")["cost"] is None, "no way found")

P = lambda **k: dict(dict(craft=None, bad=None, unknown=[], uses={}, buy=None, sellers=0), **k)
U = lambda **k: dict(dict(cost=1.0, bad=2.0, unknown=[], uses={"Exalted Orb": 3.0}, again=0, stage="A", name="early ring"), **k)
check(PC.item_choice(P(craft=5.0, up=U())) == ("upgrade", 1.0) and PC.item_choice(P(craft=5.0, buy=.5, sellers=9, up=U())) == ("buy", .5), "the cheapest of the three")
check(PC.item_choice(P(craft=5.0, up=U(unknown=["Omen of Light"]))) == ("craft", 5.0) and PC.item_choice(P(craft=5.0, up=U(cost=None))) == ("craft", 5.0), "unknown never wins")
check(PC.item_choice(P(up=U(cost=0.0))) == ("upgrade", 0.0), "it has everything already")
t = PC.save_up([("Ring", P(craft=5.0, bad=9.0, uses={"Chaos Orb": 9.0}, up=U()), False), ("Boots", P(craft=2.0, bad=3.0, uses={"Exalted Orb": 1.0}), False)])
check(abs(t["mix"] - 3.0) < 1e-9 and abs(t["mix_bad"] - 5.0) < 1e-9 and t["currencies"] == {"Exalted Orb": 4.0} and t["upgrades"] == [("Ring", "A")], t)
check(abs(t["craft_all"][0] - 7.0) < 1e-9, "craft all: still from the start")
t = PC.save_up([("Ring", P(craft=5.0, up=U(bad=None)), False)]); check(t["swingy"] == ["Ring"], "no bad-run figure: said so")

# ---------------------------------------------------------------- the app: Campaign's helmet becomes Early maps' one
src = open(os.path.join(ROOT, "tests", "smoke_pobcraft.py")).read(); ns = {}
exec(src[src.index('HELM = """'):src.index('# ---- links')], ns)
from poe2_build import encode
a = m.App(); a.clog.enabled = False; a._save_config = lambda *x, **k: None
for k, v in (("pb_stage", ""), ("build_code", ""), ("pb_extra", "[]"), ("pb_file", ""), ("pb_done", "[]"), ("pb_floors", "{}"), ("pb_prices", "{}")):
    a.vars[k].set(v)
CAP = """Rarity: RARE
Plain Cap
Gladiatorial Helm
Item Level: 82
Implicits: 0
+105 to maximum Life
+20% to Fire Resistance
+20% to Cold Resistance"""
a._clip_get = lambda: encode(ns["XML"].replace(ns["HYBRID"], CAP)); a._pb_paste()
early, late = a.pb.stage("Campaign").items[0], a.pb.stage("Early maps").items[0]
stage, frm = a._pb_upgrades()[id(late)]
check(stage == "Campaign" and frm is early and id(early) not in a._pb_upgrades(), a._pb_upgrades())
job = a._pb_job(late)
start = job["up"]["start"]
check(start["rarity"] == "rare" and len(start["mods"]) == len(a._pb_targets(early)["targets"]) and all(x[-1] in ("prefix", "suffix") for x in start["mods"]), start)
check(job["up"]["ilvl"] >= job["ilvl"] and not job["up"]["goal"].met(start["mods"]) and sum(h for h, _n in job["up"]["goal"].progress(start["mods"])) >= 0, "not finished yet")
check(a._pb_job(early).get("up") is None and not job["up"]["met"], "nothing before it")
gem = next(i for i in a.pb.stage("Early maps").items if i.slot == "Jewel")
check(a._pb_job(gem)["up"]["met"], "the same jewel in both stages: nothing to do")
note = " ".join(a._pb_warnings(early)); check("Early maps" in note and "keep it" in note.lower() and f"item level {job['up']['ilvl']}" in note, note)
# a whole pricing round, with a stand-in for the search
class Now:
    def __init__(self, target=None, daemon=None, args=()): self.t, self.a = target, args
    def start(self): self.t(*self.a)
seen = []
def routes(goal, pool, cls, **k):
    seen.append(k)
    n, worth = 10, k["base_price"]
    if k.get("start"):
        return {"cheapest": res((worth + .5) * n, n, n, [worth + .5] * n, {GD.BASE: n, "Exalted Orb": 5 * n})}
    return {"cheapest": res((worth + 4.0) * n, n, n, [worth + 4.0] * n, {GD.BASE: n, "Chaos Orb": 50 * n})}
class Client:
    def __init__(self, *x): pass
    def base_query(self, *x): return {}
    def listings(self, q, lg, *x): return 0, []
real = (m.threading.Thread, m.TR.TradeClient, m.TR.load_stats, m.AX.fetch_leagues, m.GD.best_routes, m.low_priority_thread)
m.threading.Thread, m.TR.TradeClient, m.TR.load_stats, m.AX.fetch_leagues, m.GD.best_routes, m.low_priority_thread = Now, Client, lambda c: {"result": []}, lambda: [], routes, lambda: None
a.after = lambda ms, fn=None, *x: fn() if fn and ms == 0 else None
a._g_prices = lambda: {"chaos orb": .04, "exalted orb": .004}
a._pb_pricing = False; a.vars["pb_stage"].set("Early maps")
a._pb_price_stage(only=late)
p = a._pb_price_of(late)
check(p["up"]["cost"] == .5 and p["up"]["stage"] == "Campaign" and p["up"]["unknown"] == [] and sum(1 for k in seen if k.get("start")) == 1, p)
check([k["start_repeat"] for k in seen if k.get("start")] == [True], "a dead end needs another one")
lines = [t for t, _c in a._pb_price_lines(late)]
check(any("Campaign" in t and "≈" in t for t in lines) and any("Cheapest: upgrade" in t for t in lines), lines)
n = len(seen); a._pb_price_stage(only=gem); p = a._pb_price_of(gem)
check(sum(1 for k in seen[n:] if k.get("start")) == 0 and PC.item_choice(p) == ("upgrade", 0.0) and any("keep it" in t for t, _c in a._pb_price_lines(gem)), ("no search for that", p))
data, _rows = a._pb_saveup_data(a.pb.stage("Early maps"))
check(len(data["upgrades"]) == 2 and {s for _l, s in data["upgrades"]} == {"Campaign"} and abs(data["mix"] - .5) < 1e-9, data)
# other floors for the early item: the upgrade was worked out for another one
fl = {a._pb_key(early): {f"{t['affix'].lower()}|{t['family']}": 1 for t in a._pb_targets(early)["targets"]}}
a.vars["pb_floors"].set(json.dumps(fl))
check("up" not in a._pb_price_of(late) and a._pb_price_of(late)["craft"] == 4.0, ("the rest of the price still holds", a._pb_price_of(late)))
a.vars["pb_floors"].set("{}"); check("up" in a._pb_price_of(late), "and back")
m.threading.Thread, m.TR.TradeClient, m.TR.load_stats, m.AX.fetch_leagues, m.GD.best_routes, m.low_priority_thread = real

# ---------------------------------------------------------------- the real search: finishing the early item is less work than starting over
price = lambda n: 1.0
pool = job["up"]["pool"]
def want(side, fam, tier): return GD.make_want(pool, side, fam, tier, fam)
goal = GD.Goal([(2, [want("prefix", "IncreasedLife", 4), want("suffix", "ColdResistance", 4)])])
def mod(side, fam, tier): return tuple(sorted([x for x in pool.base[side] if x[0] == fam], key=lambda x: -x[2])[tier - 1]) + (side,)
st = dict(GD.new_item(), rarity="rare", mods=[mod("prefix", "IncreasedLife", 3)])
run = lambda **k: GD.best_routes(goal, pool, "Helmets", price=price, essences={}, omens_ok=False, screen_runs=12, final_runs=60, **k)["cheapest"]
fresh, more = run(base_price=1.0), run(base_price=1.0, start=st, start_repeat=True)
u = PC.upgrade_cost(more, 1.0, "early helmet")
check(fresh is not None and u["cost"] is not None and u["cost"] < fresh.mean_cost(), (u, fresh and fresh.mean_cost()))
print(ok, "checks passed")
