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
starts = job["up"]["start"]
start = starts[0]
own = len(a._pb_targets(early)["targets"])
caps = job["up"]["pool"].slots
check(len(starts) >= 200 and all(sum(1 for q in x["mods"] if q[5] == s) <= caps[s] for x in starts for s in caps), "a few hundred of them, and none has more prefixes or suffixes than it can hold")
check(len(starts) >= 12 and {len(x["mods"]) for x in starts} == set(range(own, 7)), ("a finished item has none, some or only unwanted mods in its other slots", [len(x["mods"]) for x in starts]))
wanted = {t["family"] for t in a._pb_targets(early)["targets"]}
check(all(wanted <= {q[0] for q in x["mods"]} and len({g for q in x["mods"] for g in q[4]}) == sum(len(q[4]) for q in x["mods"]) for x in starts), "its own stats are on all of them, and no mod group twice")
check(start["rarity"] == "rare" and all(x[-1] in ("prefix", "suffix") for x in start["mods"]), start)
check(job["up"]["ilvl"] >= job["ilvl"] and not job["up"]["goal"].met(start["mods"]) and sum(h for h, _n in job["up"]["goal"].progress(start["mods"])) >= 0, "not finished yet")
check(a._pb_job(early).get("up") is None and not job["up"]["met"], "nothing before it")
gem = next(i for i in a.pb.stage("Early maps").items if i.slot == "Jewel")
check(a._pb_job(gem)["up"]["met"], "the same jewel in both stages: nothing to do")
# item levels: the early item is planned, and priced, at the level the later one needs
own = a._pb_targets(early, least=0)["ilvl"]; both = a._pb_targets(early)["ilvl"]
check(both == job["ilvl"] == job["up"]["ilvl"] and both >= own, (own, both, job["ilvl"]))
check(a._pb_targets(late)["ilvl"] == a._pb_targets(late, least=0)["ilvl"], "nothing after it: its own level")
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
    def patient(self, stop=None, room=0): return self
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
# what another early one costs: from nothing, also when the early one was itself only kept or crafted on
b0 = a._pb_price_of(early); check(b0 is None and a._pb_worth(early) is None, "not priced: unknown")
a._pb_store_price(a._pb_key(early), dict(P(craft=7.0, bad=9.0, buy=5.0, sellers=4), sig=a._pb_sig(a._pb_targets(early)))); check(a._pb_worth(early) == 5.0, a._pb_worth(early))
check(a._pb_worth(gem) is None and PC.item_choice(a._pb_price_of(gem)) == ("upgrade", 0.0), "kept for nothing, but the first one has no price: another one isn't free")
g0 = a._pb_upgrades()[id(gem)][1]; a._pb_store_price(a._pb_key(g0), dict(P(craft=3.0, bad=4.0), sig=a._pb_sig(a._pb_targets(g0))))
a._pb_store_price(a._pb_key(gem), dict(a._pb_price_of(gem), craft=8.0)); check(a._pb_worth(gem) == 3.0, ("the first one again, then nothing more", a._pb_worth(gem)))
# a search that began with the player's own item isn't the price from scratch
a.vars["g_base"].set(late.base); a.pb_sel = a.pb.stage("Early maps").items.index(late); was = a._pb_price_of(late)["craft"]
fake = {"cheapest": res(30.0, 10, 10, [3.0] * 10, {"Exalted Orb": 10})}; a._g_best_key = lambda R: "cheapest"
a._pb_store_planner(dict(fake, own=True)); check(a._pb_price_of(late)["craft"] == was, "from your own item: not stored")
a._pb_store_planner(dict(fake)); check(a._pb_price_of(late)["craft"] == 3.0, "from a white base: stored")
# the planner's price belongs to a build item only while the planner holds exactly that item's stats: not after other stats, a share code, another level
a.vars["pb_stage"].set("Early maps"); a._pb_pick(a.pb.stage("Early maps").items.index(late)); sig = a._pb_sig(a._pb_targets(late))
check(a._pb_planned() is not None and a._pb_planned()[0] is late, "just loaded")
rows = json.loads(a.vars["g_targets"].get()); a.vars["g_targets"].set(json.dumps(rows[:1])); check(a._pb_planned() is None, "other stats")
a.vars["g_targets"].set(json.dumps(rows)); check(a._pb_planned() is not None, "the same again")
lv = a.vars["g_ilvl"].get(); a.vars["g_ilvl"].set(int(lv) - 20); check(a._pb_planned() is None, "another item level"); a.vars["g_ilvl"].set(lv)
a._pb_store_planner(dict(fake, cheapest=res(90.0, 10, 10, [9.0] * 10, {"Exalted Orb": 10}), plan=None)); check(a._pb_price_of(late)["craft"] == 3.0, "a search for something else")
a._pb_store_planner(dict(fake, plan=sig)); check(a._pb_price_of(late)["craft"] == 3.0, "the search for it")
# prices worked out by an older version (another way of counting) aren't shown any more
old = a._pb_json("pb_prices", {}); k = a._pb_key(late); old[k] = dict(old[k], sig=json.dumps(json.loads(sig)[1:])); keep = a.vars["pb_prices"].get()
a.vars["pb_prices"].set(json.dumps(old)); check(a._pb_price_of(late) is None and json.loads(sig)[0] == PC.COUNTING, "an old price"); a.vars["pb_prices"].set(keep)
# a base below the level the later item needs is never offered, however cheap: it could not become that item
a.vars["pb_stage"].set("Campaign"); a._pb_pick(a.pb.stage("Campaign").items.index(early)); got = {}
real_tb, a._g_trade_bases = a._g_trade_bases, lambda *x, **k: got.update(k) or (None, None, "")
real_pb = a._pb_targets; high = {"on": True}
def lifted(item, least=None):
    p = real_pb(item, least)
    if not p or item is not early or least is not None: return p
    return dict(p, ilvl=max(p["ilvl"], 80), later="helmet of Late maps") if high["on"] else dict(p, later="")
a._pb_targets = lifted; a.vars["g_ilvl"].set(a._pb_targets(early)["ilvl"]); a.vars["g_start"].set("base"); a.vars["g_base_price"].set("0"); a._g_prices = lambda: {"sovereign iron": 1.0, "chaos orb": .01}
real_br, m.GD.best_routes = m.GD.best_routes, lambda *x, **k: {}
a._g_find(); check(got.get("need", 0) is None and got.get("goal", 0) is None, ("only bases of the level it needs", got))
high["on"] = False; a.vars["g_ilvl"].set(a._pb_targets(early)["ilvl"]); got.clear(); a._g_find(); check(got.get("goal") is not None, ("nothing later: cheaper bases are fine", got, a.g_status.cget("text"), a.vars["g_base_price"].get(), a.vars["g_start"].get()))
a._g_trade_bases, a._pb_targets, m.GD.best_routes = real_tb, real_pb, real_br
# other floors in the planner: the item level follows them at once
a.vars["pb_stage"].set("Early maps"); a._pb_pick(a.pb.stage("Early maps").items.index(late)); rows = a._g_rows()
for i, r in enumerate(rows):
    if a._g_row_floor(r): a._g_set_floor(i, 99 if False else len(a._g_fam(a.vars["g_class"].get(), a.vars["g_base"].get(), r["affix"], r["family"]).tiers))
check(int(a.vars["g_ilvl"].get()) == a._pb_targets(late)["ilvl"], (a.vars["g_ilvl"].get(), a._pb_targets(late)["ilvl"]))
a.vars["pb_floors"].set("{}")
# starting here: what is unknown stays named
rows_ = [("A", P(craft=2.0, bad=3.0, up=U(cost=.5)), False), ("B", None, False)]
check(m.App._pb_alone(rows_)["unknown"] == ["B"] and abs(m.App._pb_alone(rows_)["mix"] - 2.0) < 1e-9, m.App._pb_alone(rows_))
# other floors for the early item: the upgrade was worked out for another one
fl = {a._pb_key(early): {f"{t['affix'].lower()}|{t['family']}": 1 for t in a._pb_targets(early)["targets"]}}
a.vars["pb_floors"].set(json.dumps(fl))
check("up" not in a._pb_price_of(late) and a._pb_price_of(late)["craft"] == 3.0, ("the rest of the price still holds", a._pb_price_of(late)))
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
fresh, more = run(base_price=1.0), run(base_price=1.0, start=GD.as_made(st, pool, 12), start_repeat=True)
u = PC.upgrade_cost(more, 1.0, "early helmet")
check(fresh is not None and u["cost"] is not None and u["cost"] < fresh.mean_cost(), (u, fresh and fresh.mean_cost()))
# starting from a rare, the orbs for a magic item don't matter: the search has to go on with three different routes, not three copies
tried, real_sim = [], GD.simulate
def spy(pol, **k):
    r = real_sim(pol, **k); tried.append((k["runs"], pol.o)); return r
GD.simulate = spy; run(base_price=40.0, start=st, start_repeat=True); GD.simulate = real_sim
check({o["rtier"] for n, o in tried if n == 12 and o.get("magic") == "annul"} == set(GD.TIERS), {o["rtier"] for n, o in tried if o.get("magic") == "annul"})
print(ok, "checks passed")
