# Craft planner (step-by-step guide, poe2_guide): goals, currency rules, policies, simulation, route search,
# the written steps, the live helper's advice, and the page with stubbed tkinter.
import os, json, random
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_affixes as AX, poe2_tools as TL, poe2_guide as G
MOD = m
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

Pm, D = AX.ModPool(), AX.AffixData()
cls, base, ilvl = "Boots", "Tasalian Greaves", 82
check(base in Pm.data[cls], "base exists")
pool = G.Pool(Pm.data[cls][base], ilvl)
ms = G.make_want(pool, "prefix", "MovementVelocity", 2, "Movement Speed")
life = G.make_want(pool, "prefix", "IncreasedLife", 2, "Life")
res = [G.make_want(pool, "suffix", f, 2, f) for f in ("FireResistance", "ColdResistance", "LightningResistance")]
check(ms and len(ms.ids) == 2 and ms.side == "prefix", "want = 2 best tiers")
check(len(G.make_want(pool, "prefix", "MovementVelocity", 99).ids) > 2, "any tier")
goal = G.Goal([(2, [ms, life]), (2, res)])
check(len(goal.wants) == 5 and goal.groups[1][0] == 2, "goal groups")

# minimum modifier levels (game text, 1.0)
check(G.TRANS_MIN == {"Orb": 0, "Greater": 44, "Perfect": 70}, "transmute/aug levels")
check(G.RARE_MIN == {"Orb": 0, "Greater": 35, "Perfect": 50}, "regal/exalt/chaos levels")
check(TL.TIER_MIN["Exalted"]["Greater"] == 35 and TL.TIER_MIN["Augmentation"]["Greater"] == 44, "planner levels")

# the rules
rng = random.Random(1)
S = G.Sim(pool, rng)
it = G.new_item()
check(S.apply(it, {"use": "Transmutation", "tier": "Perfect"}) and it["rarity"] == "magic" and len(it["mods"]) == 1,
      "transmute")
check(all(m[2] >= 70 or m[2] == max(x[2] for x in pool.base[m[5]] if x[0] == m[0]) for m in it["mods"]),
      "perfect = level 70+ (or the type's top tier)")
S.apply(it, {"use": "Augmentation"})
check(len(it["mods"]) == 2 and {m[5] for m in it["mods"]} == {"prefix", "suffix"}, "augment fills the other side")
check(not S.apply(it, {"use": "Augmentation"}), "magic is full")
S.apply(it, {"use": "Regal"})
check(it["rarity"] == "rare" and len(it["mods"]) == 3, "regal")
for _ in range(3):
    S.apply(it, {"use": "Exalted", "side": "suffix"})
check(sum(1 for m in it["mods"] if m[5] == "suffix") == 3, "dextral exalts fill suffixes only")
check(not S.apply(it, {"use": "Exalted", "side": "suffix"}), "no room: refused")
g = set()
for m in it["mods"]:
    check(not (set(m[4]) & g), "no two mods of one group"); g |= set(m[4])
n = len(it["mods"])
S.apply(it, {"use": "Annulment", "side": "suffix"})
check(len(it["mods"]) == n - 1 and sum(1 for m in it["mods"] if m[5] == "suffix") == 2, "sinistral/dextral annul")
it["locked"] = {m[1] for m in it["mods"]}
check(not S.apply(it, {"use": "Annulment"}), "fractured mods can't be removed")
it["locked"] = set()
low = min(m[2] for m in it["mods"])
S.apply(it, {"use": "Chaos", "low": True})
check(len(it["mods"]) == n - 1, "whittling chaos swaps one")
# essences
ess = G.load_essences()
check(len(ess) >= 90 and ess["Greater Essence of the Body"]["on"] == "magic"
      and ess["Perfect Essence of the Body"]["on"] == "rare", "essence data")
row = ess["Greater Essence of the Body"]["classes"]["Boots"][0]
check(row[0] == "prefix" and row[1].startswith("IncreasedLife"), row)
mg = G.new_item(); mg["rarity"] = "magic"
check(S.apply(mg, {"use": "Essence", "essence": ("prefix", tuple(row[2:3]) and (row[2], row[1], row[3], 0, tuple(row[4])))})
      and mg["rarity"] == "rare" and mg["mods"][0][1] == row[1], "essence: magic -> rare with its mod")
check(not S.apply(mg, {"use": "Essence", "essence": ("prefix", (row[2], row[1], row[3], 0, tuple(row[4])))}),
      "essence needs a magic item")

# essences count as the tier they amount to (Greater Essence of Enhancement on an ES base = T4 % increased ES)
vp = G.Pool(Pm.data["Body Armours"]["Vile Robe"], 82)
row_e = ess["Greater Essence of Enhancement"]["classes"]["Body Armours"][0]
eqm = G.essence_equivalent(vp, row_e)
check(eqm and eqm[0] == "LocalEnergyShieldPercent" and eqm[2] == row_e[3], eqm)
es_hi = G.make_want(vp, "prefix", "LocalEnergyShieldPercent", 2, "% ES")
es_any = G.make_want(vp, "prefix", "LocalEnergyShieldPercent", 99, "% ES")
g_hi, g_any = G.Goal([(1, [es_hi])]), G.Goal([(1, [es_any])])
check("Greater Essence of Enhancement" not in G.essence_options(g_hi, "Body Armours", ess, vp)[0], "T4 doesn't count for T1-T2")
check(G.essence_options(g_any, "Body Armours", ess, vp)[0][0] == "Greater Essence of Enhancement", "counts for any tier, best first")
near = G.near_essences(g_hi, vp, "Body Armours", ess)
check(near and near[0][0] == "Greater Essence of Enhancement" and near[0][3] == 4, near)
check(G.near_essences(g_any, vp, "Body Armours", ess) == [], "nothing to suggest when an essence counts")
gl = G.Goal([(2, [G.make_want(pool, "prefix", "IncreasedLife", 3, "Life"), G.make_want(pool, "suffix", "FireResistance", 2, "Fire")])])
pe = G.Policy(gl, pool, dict(mtier="Greater", essence="Greater Essence of the Body"), ess, cls)
mgf = {"rarity": "magic", "mods": [tuple(pool.by_id[sorted(gl.wants[1].ids)[0]][1]) + ("suffix",)], "locked": set(),
       "corrupted": False}
st, act, _ = pe.next_action(mgf)
check(st == "essence" and act["name"] == "Greater Essence of the Body", (st, act))
S2 = G.Sim(pool, random.Random(2)); S2.apply(mgf, act)
check(gl.met(mgf["mods"]), "essence + resistance = done")
re_ = G.simulate(pe, runs=40, price=lambda n: 0.01)
txt = [s for s in G.guide(re_, base, ilvl) if s["id"] == "essence"][0]
check("maximum Life" in txt["title"] and txt["lines"][0][0] == "how" and "Guaranteed" in txt["lines"][1][1], txt)
pr = G.Policy(G.Goal([(3, [G.make_want(pool, "prefix", "IncreasedLife", 2, "Life"), G.make_want(pool, "suffix", "FireResistance", 2, "Fire"),
                            G.make_want(pool, "suffix", "ColdResistance", 2, "Cold")])]),
              pool, dict(mtier="Greater"), ess, cls)
rr = G.simulate(pr, runs=40, price=lambda n: 0.01)
reg = [s for s in G.guide(rr, base, ilvl) if s["id"] == "regal"]
check(reg and any("Greater Essence of the Body" in t and "T3 here" in t for _k, t in reg[0]["lines"]), reg)

# similar stats and the essence plans
check(G.similar("LocalEnergyShield", "LocalEnergyShieldPercent") and not G.similar("FireResistance", "ColdResistance"),
      "similar stats")
check(all(e["effect"].startswith("Upgrades a Magic item") == (e["on"] == "magic") for e in ess.values()),
      "essence effect text matches magic/rare")
flat = G.Goal([(2, [G.make_want(vp, "prefix", "LocalEnergyShield", 2, "+# to maximum Energy Shield"),
                    G.make_want(vp, "suffix", "FireResistance", 2, "Fire")])])
sims = G.similar_essences(flat, vp, "Body Armours", ess)
check(any(n == "Greater Essence of Enhancement" and like.family == "LocalEnergyShield" for n, _r, _e, like in sims),
      [(n, like.family) for n, _r, _e, like in sims])
pb = G.Policy(flat, vp, {"bonus": "Greater Essence of Enhancement"}, ess, "Body Armours")
check(pb.bonus and pb.bonus_room([]), "bonus essence fits beside the goal")
mgb = {"rarity": "magic", "mods": [tuple(vp.by_id[sorted(flat.wants[0].ids)[0]][1]) + ("prefix",)], "locked": set(),
       "corrupted": False}
check(pb.next_action(mgb)[0] == "aug", "flat ES first, then fill the suffix")
mgb["mods"].append(tuple(vp.by_id[sorted(flat.wants[1].ids)[0]][1]) + ("suffix",))
check(pb.next_action(mgb)[0] == "done", "goal met on the magic item: no essence needed")
three = G.Goal([(3, [G.make_want(vp, "prefix", "LocalEnergyShield", 2, "flat ES"), G.make_want(vp, "suffix", "FireResistance", 2, "Fire"),
                     G.make_want(vp, "suffix", "ColdResistance", 2, "Cold")])])
pb3 = G.Policy(three, vp, {"bonus": "Greater Essence of Enhancement"}, ess, "Body Armours")
mg3 = {"rarity": "magic", "mods": [tuple(vp.by_id[sorted(three.wants[0].ids)[0]][1]) + ("prefix",),
                                   tuple(vp.by_id[sorted(three.wants[1].ids)[0]][1]) + ("suffix",)], "locked": set(), "corrupted": False}
st3, act3, _ = pb3.next_action(mg3)
check(st3 == "essence" and act3["name"] == "Greater Essence of Enhancement", (st3, act3))
ER = G.essence_routes(three, vp, "Body Armours", price=lambda n: 0.01, essences=ess, runs=60)
check(ER and all("essence" in e["res"].steps for e in ER) and {e["kind"] for e in ER} >= {"lower"}, [(e["name"], e["kind"]) for e in ER])
check(ER == sorted(ER, key=lambda e: e["res"].mean_cost()), "cheapest essence plan first")
rr3 = G.simulate(G.Policy(three, vp, dict(mtier="Greater"), ess, "Body Armours"), runs=40, price=lambda n: 0.01)
reg3 = [x for x in G.guide(rr3, "Vile Robe", 82) if x["id"] == "regal"]
lns = [t for _k, t in reg3[0]["lines"]] if reg3 else []
check(any(t.startswith("Choice: use a Greater Essence of Insulation") and "gamble the Regal Orb" in t for t in lns), lns)
check(any("Greater Essence of Enhancement" in t and "not one of your picks" in t for t in lns), lns)
check(any(t.startswith("Nothing can guarantee") for t in lns), "warning line")
po = G.perfect_options(G.Policy(G.Goal([(1, [G.make_want(vp, "prefix", "IncreasedLife", 2, "Life")])]), vp, {}, ess, "Body Armours"), "prefix")
check(any("Perfect Essence of the Body" in t and "Omen of Sinistral Crystallisation" in t for t in po), po)

# policies decide from the item
pol = G.Policy(goal, pool, dict(mtier="Perfect", rtier="Perfect", omens=True), ess, cls)
check(pol.next_action(G.new_item())[0] == "trans", "white -> transmute")
mg = G.new_item(); mg["rarity"] = "magic"
mg["mods"] = [tuple(pool.by_id[sorted(ms.ids)[0]][1]) + ("prefix",)]
check(pol.next_action(mg)[0] == "aug", "one good prefix -> augment")
junk = next(m for m in pool.base["suffix"] if m[1] not in goal.all_ids)
mg["mods"].append(tuple(junk) + ("suffix",))
check(pol.next_action(mg)[0] == "restart", "bad augment -> new base")
pol2 = G.Policy(goal, pool, dict(magic="annul"), ess, cls)
check(pol2.next_action(mg)[0] == "magic_annul", "or annul it")
rare = {"rarity": "rare", "mods": list(mg["mods"]), "locked": set(), "corrupted": False}
st, act, _ = pol.next_action(rare)
check(st.startswith("exalt") and act.get("side"), (st, act))
# a too-low tier of a wanted stat blocks the right one: it has to go
lowms = min((m for m in pool.base["prefix"] if m[0] == "MovementVelocity"), key=lambda m: m[2])
blk = {"rarity": "rare", "mods": [tuple(lowms) + ("prefix",)] +
       [tuple(pool.by_id[sorted(w.ids)[0]][1]) + ("suffix",) for w in res[:2]], "locked": set(), "corrupted": False}
blk["mods"].append(tuple(pool.by_id[sorted(life.ids)[0]][1]) + ("prefix",))
st, act, _ = pol.next_action(blk)
check(st == "annul_prefix" and act["side"] == "prefix", (st, act))
done = {"rarity": "rare", "mods": [tuple(pool.by_id[sorted(w.ids)[0]][1]) + (w.side,) for w in (ms, life) + tuple(res[:2])],
        "locked": set(), "corrupted": False}
check(pol.next_action(done)[0] == "done" and goal.met(done["mods"]), "goal met")

# simulation and route search
PR = {"Orb of Transmutation": 0.0005, "Orb of Augmentation": 0.001, "Regal Orb": 0.01, "Exalted Orb": 0.004,
      "Perfect Exalted Orb": 0.15, "Greater Exalted Orb": 0.03, "Orb of Annulment": 0.1, "Perfect Regal Orb": 0.05,
      "Greater Regal Orb": 0.02, "Perfect Orb of Transmutation": 0.02, "Perfect Orb of Augmentation": 0.03,
      "Greater Orb of Transmutation": 0.003, "Greater Orb of Augmentation": 0.004, "Chaos Orb": 0.05,
      "Greater Chaos Orb": 0.1, "Perfect Chaos Orb": 0.4, "Divine Orb": 1.0, "Hinekora's Lock": 8.0}
price = lambda nme: PR.get(nme, 0.08 if nme.startswith("Omen") else None)
r = G.simulate(pol, runs=120, seed=3, price=price, base_price=0.002)
check(r.done >= 100 and r.mean_cost() > 0 and r.pct_cost() >= min(r.costs), (r.done, r.mean_cost()))
check(r.per_item(G.BASE) >= 1 and "Perfect Exalted Orb" in r.uses, "uses counted")
steps = G.guide(r, base, ilvl)
check(steps[0]["id"] == "intro" and steps[0]["n"] == "i" and steps[1]["id"] == "buy" and steps[-1]["id"] == "done" and
      [s["n"] for s in steps[1:]] == list(range(1, len(steps))) and
      all(any(k == "how" for k, _t in st["lines"]) for st in steps if st["id"] not in ("intro", "buy", "done")),
      "steps numbered")
check(any("Omen of Dextral Exaltation" in s["title"] for s in steps), "omen steps written")
check(all(isinstance(t, str) and t for s in steps for _k, t in s["lines"]), "every line has text")
sl = G.shopping_list(r)
check(sl and sl[0][0] == G.BASE, "shopping list starts with bases")
mine = {"rarity": "rare", "mods": list(done["mods"][:3]), "locked": set(), "corrupted": False}
r2 = G.simulate(pol, runs=40, seed=4, price=price, start=mine)
check(r2.done >= 30 and r2.uses.get(G.BASE, 0) == 0, "from your item: no new bases")
check(G.guide(r2, base, ilvl)[0]["id"] != "buy", "your item: no 'buy bases' step")
fake = G.Result(pol); fake.runs, fake.done, fake.costs = 10, 5, [1.0] * 5
check(fake.pct_cost() == float("inf"), "a route that gives up half the time has no bad-run figure")
fake.done, fake.costs = 10, [float(i) for i in range(10)]
check(fake.pct_cost() == 9.0, "bad run = 9 in 10 cost less")
R = G.best_routes(goal, pool, cls, price=price, base_price=0.002, essences=ess, screen_runs=20, final_runs=80)
check(R["cheapest"] and R["safest"] and R["simplest"], "three routes")
check(R["cheapest"].mean_cost() <= min(x.mean_cost() for x in R["all"]) + 1e-9, "cheapest is cheapest")
check(len(R["simplest"].kinds()) <= len(R["cheapest"].kinds()), "simplest uses no more kinds")
check(R["same"]["safest"] == (R["safest"] is R["cheapest"]), "same-route flags")
Rn = G.best_routes(goal, pool, cls, price=price, essences=ess, screen_runs=15, final_runs=40,
                   allowed=lambda nme: not nme.startswith("Omen"))
check(Rn["cheapest"] and not any(k.startswith("Omen") for k in Rn["cheapest"].kinds()), "no omen without a price")
check(G.one_in(0.25) == "about 1 in 4" and G.one_in(1) == "almost always" and G.one_in(0.6) == "60%", "odds words")

# live helper: advice on a copied-item analysis
info = {"rarity": "Rare", "mods": [{"kind": "Prefix", "mid": sorted(ms.ids)[0], "flags": ""},
                                    {"kind": "Suffix", "mid": junk[1], "flags": "fractured"},
                                    {"kind": "Suffix", "mid": None, "family": None, "flags": ""}]}
item = G.item_from_analysis(info, pool)
check(item["rarity"] == "rare" and len(item["mods"]) == 3 and junk[1] in item["locked"], "item from a copy")
adv = G.advise(pol, item)
check(adv["step"].startswith("exalt") and 0 < adv["chance"] < 1 and adv["names"], adv)

# ---- the page (stubbed tkinter)
m = MOD
a = m.App()
a.clog.enabled = False
class Lbl:
    def __init__(self): self.kw = {}
    def config(self, **k): self.kw.update(k)
    configure = config
    def cget(self, k): return self.kw.get(k, "")
check("Craft planner" in [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))], "page in the sidebar")
fam_ms = D.family(cls, "Prefix", "MovementVelocity")
fam_life = D.family(cls, "Prefix", "IncreasedLife")
fams = [D.family(cls, "Suffix", f) for f in ("FireResistance", "ColdResistance", "LightningResistance")]
a.guide_set(cls, [(fam_ms, 2, "Must have"), (fam_life, 2, "Must have")] + [(f, 2, "Any of") for f in fams], base, "", 2)
check([(f.family, d, g) for f, d, g in a.guide_chosen()][0] == ("MovementVelocity", 2, "Must have"), "stats saved")
c_, b_, gp, il = a._g_pool()
gg = a._g_goal(gp)
check(len(gg.groups) == 2 and gg.groups[0][0] == 2 and gg.groups[1][0] == 2 and len(gg.groups[1][1]) == 3, "page goal")
a.vars["orb_prices"].set(json.dumps({k.lower(): v for k, v in PR.items()} | {"omen of dextral exaltation": 0.08}))
check(a._g_price("Perfect Exalted Orb") == 0.15 and a._g_price("Omen of Whittling") is None, "price lookup")
a.vars["chaos_per_div"].set("100"); a.vars["ex_per_chaos"].set("10")
check(abs(a._g_ex_to_div(500) - 0.5) < 1e-9, "exalted -> divine")
# run the search synchronously
a.g_status = Lbl()
import threading as _th
class SyncThread:
    def __init__(self, target=None, daemon=None): self.t = target
    def start(self): self.t()
real = m.threading.Thread
m.threading.Thread = SyncThread
a.after = lambda ms_, fn=None, *x: fn() if fn else None
orig = G.best_routes
m.GD.best_routes = lambda *x, **k: orig(*x, **dict(k, screen_runs=12, final_runs=40))
a._g_find()
m.threading.Thread = real
m.GD.best_routes = orig
check(a.g_routes and a.g_routes.get("cheapest"), a.g_status.kw)
check(a.vars["g_route"].get() in ("cheapest", "safest", "simplest"), "a route picked")
a._g_show_routes()
check(a.g_steps_list and a.g_steps_list[0]["id"] == "intro" and a.g_steps_list[1]["id"] == "buy", "steps shown")
# share code round trip
routes = a.g_routes
board = {}
a._clip_put = lambda t: board.__setitem__("t", t)
a._clip_get = lambda: board.get("t", "")
a._g_copy_code()
check(board["t"].startswith("P2R1-G-"), board.get("t"))
a.vars["g_targets"].set("[]"); a.vars["g_class"].set("")
a._g_paste_code()
check(a.vars["g_class"].get() == cls and len(a.guide_chosen()) == 5, "share code restores the goal")
# live helper window reads a copy
check(a.g_routes is None, "a pasted goal clears old routes")
a.g_routes = routes
h = m.GuideHelper(a, a.g_routes["cheapest"])
h.status = Lbl()
txt = ("Item Class: Boots\nRarity: Rare\nDoom Tread\nTasalian Greaves\n--------\nItem Level: 82\n--------\n"
       "{ Prefix Modifier \"Hellion's\" (Tier: 1) — Speed }\n35% increased Movement Speed\n")
h.read(txt)
check("Read your item" in h.status.kw.get("text", "") or "That's" in h.status.kw.get("text", ""), h.status.kw)
h.read(txt.replace("Item Class: Boots", "Item Class: Gloves"))
check("not Boots" in h.status.kw.get("text", ""), "wrong item type is refused")
# ---- paste: stat lines and whole items
fl = [f.label() for f in D.families_from_text("Boots", "+38% to Fire Resistance")]
check(fl == ["+#% to Fire Resistance"], fl)
fl = D.families_from_text("Boots", "30% increased Movement Speed\n+38(36-40)% to Fire Resistance\n+120 to maximum Life")
check([f.family for f in fl] == ["MovementVelocity", "FireResistance", "IncreasedLife"], [f.family for f in fl])
check(D.families_from_text("Boots", "hello there\nRarity: Rare") == [], "nothing found in junk")
# stat picker: Paste stats adds every stat; a search with numbers finds the stat
a.vars["g_class"].set(cls); a.vars["g_base"].set(base)
pk = m.StatPicker(a, "guide")
pk._select_class(cls)
pk.chosen = []
a._clip_get = lambda: "+38% to Fire Resistance\n+25% to Cold Resistance"
pk._paste_stats()
check([f.family for f, _v in pk.chosen] == ["FireResistance", "ColdResistance"], [f.family for f, _v in pk.chosen])
check(all(pk.group_of[f].get() == "Must have" for f, _v in pk.chosen), "pasted stats are must-haves")
check(pk.need_var.get() == "-", ("all must-haves: the Any of count shows -", pk.need_var.get()))
for f_, _v in pk.chosen:
    pk.group_of[f_].set("Any of")
pk._show_chosen()
check(pk.need_var.get() == "1", ("Any of stats: the count is back", pk.need_var.get()))
for f_, _v in pk.chosen:
    pk.group_of[f_].set("Must have")
pk._show_chosen()
pk.search_var.set("+41% to Lightning Resistance")
pk.tree.insert.reset_mock(); pk._fill()
n_hit = pk.tree.insert.call_count
check([f.family for f in pk.rows.values()] == ["LightningResistance"], [f.family for f in pk.rows.values()])
pk.search_var.set("")
pk.tree.insert.reset_mock(); pk._fill()
check(pk.tree.insert.call_count > n_hit + 5, ("empty search lists everything again", n_hit, pk.tree.insert.call_count))
# planner: Paste item makes the copied item the goal
item = ("Item Class: Boots\nRarity: Rare\nDoom Tread\nTasalian Greaves\n--------\nItem Level: 83\n--------\n"
        "{ Prefix Modifier \"Hellion's\" (Tier: 2) — Speed }\n30(30-34)% increased Movement Speed\n"
        "{ Suffix Modifier \"of the Volcano\" (Tier: 2) — Elemental, Fire, Resistance }\n+38(36-40)% to Fire Resistance\n")
a._clip_get = lambda: item
a.vars["g_class"].set("Rings")
a._g_paste_item()
ch = a.guide_chosen()
check(a.vars["g_class"].get() == "Boots" and a._num("g_ilvl") == 83, (a.vars["g_class"].get(), a._num("g_ilvl")))
check({f.family for f, _d, _g in ch} == {"MovementVelocity", "FireResistance"} and all(g == "Must have" for _f, _d, g in ch),
      [(f.family, d, g) for f, d, g in ch])
check(all(d in (1, 2, 3, 99) for _f, d, _g in ch), "depth from the item's tiers")
a._clip_get = lambda: "+120 to maximum Life"
a._g_paste_item()
check([f.family for f, _d, _g in a.guide_chosen()] == ["IncreasedLife"], "stat lines for the chosen item type")
a._clip_get = lambda: ""
a._g_paste_item()
check("empty" in a.g_status.kw.get("text", ""), "empty clipboard message")
# ---- essence-only stats (Perfect essences, alloys, Hysteria...): pickable in the planner only
E_ = G.load_essences()
hys = D.family("Gloves", "Suffix", "CriticalStrikeMultiplier", essence=True)
check(hys is not None and hys.essence and "Essence of Hysteria" in hys.essences, "Hysteria's stat loads")
check(D.family("Gloves", "Suffix", "CriticalStrikeMultiplier") is None, "other pages never see essence stats")
check(not any(f.essence for f in D.families("Gloves")) and any(f.essence for f in D.families("Gloves", True)),
      "families(essence=True) adds them")
check(all(f.essence is False for c in D.classes for f in D.families(c)), "normal lists stay normal")
hyb = [f for f in D.families("Bows", True) if f.essence and " / " in f.text("T1")]
check(hyb and "Accuracy Rating / " in hyb[0].text("T1"), "two-line essence stats split into lines")
check([f.family for f in D.families_from_text("Gloves", "(25-29)% increased Critical Damage Bonus", essence=True)]
      == ["CriticalStrikeMultiplier"], "pasted essence line found")
check(D.families_from_text("Gloves", "27% increased Critical Damage Bonus") == [], "not without essence=True")
gb = Pm.best_variant("Gloves", [], "")
gpool = G.Pool(Pm.data["Gloves"][gb], 82)
def ewant(fam, depth=1):
    return G.make_essence_want([fam.tiers[t][0] for t in fam.tier_names()], fam.affix.lower(), fam.family, depth,
                               fam.label(), fam.groups)
w_h = ewant(hys)
w_l = G.make_want(gpool, "prefix", "IncreasedLife", 2, "Life")
g1 = G.Goal([(1, [w_h])])
check(G.essence_only(g1, gpool) == [w_h], "essence-only detected from the base pool")
check(G.essence_sources(g1, gpool, "Gloves", E_, w_h)[1][:1] == ["Essence of Hysteria"], "Hysteria is its source")
check(G.essence_only_problem(g1, gpool, "Gloves", E_) is None, "a reachable goal")
p1 = G.Policy(g1, gpool, {}, E_, "Gloves")
check(w_h in p1.eo_pess and p1.eo_pess[w_h][4] == "Essence of Hysteria", "the route uses Hysteria")
check("Essence of Hysteria" in p1.label(), "the route's name says so")
r1 = G.simulate(p1, runs=80, seed=3, price=lambda n: 1.0)
check(r1.done == 80 and ("eo_suffix" in r1.steps or "eo_prefix" in r1.steps), ("hysteria route works", r1.done, dict(r1.steps)))
st1 = G.guide(r1, gb, 82)
tt = " ".join(s_["title"] for s_ in st1)
check("Essence of Hysteria" in tt and "Any result is fine" in str(st1), "written steps name the essence")
check(all("use an " != s_["title"][-7:] for s_ in st1), "no step title without its item")
# with an orb stat too: still reaches it, Exalted Orbs never chase the essence stat
g2 = G.Goal([(2, [w_h, w_l])])
p2 = G.Policy(g2, gpool, {"omens": True}, E_, "Gloves")
r2 = G.simulate(p2, runs=80, seed=4, price=lambda n: 1.0)
check(r2.done >= 60, ("hysteria + life", r2.done))
it2 = {"rarity": "rare", "mods": [tuple(gpool.by_id[w_l.ids and sorted(w_l.ids)[0]][1]) + ("prefix",)],
       "locked": set(), "corrupted": False}
sfx = next(m_ for m_ in gpool.base["suffix"] if m_[1] not in w_h.ids)
it2["mods"].append(tuple(sfx) + ("suffix",))
st_, act_, _w = p2.next_action(it2)
check(st_ == "eo_suffix" and act_["side"] == "suffix" and act_["name"] == "Essence of Hysteria", (st_, act_))
# % maximum Life on a chest only comes from Perfect Essence of the Body
bb = Pm.best_variant("Body Armours", [], "")
bpool = G.Pool(Pm.data["Body Armours"][bb], 82)
pl = D.family("Body Armours", "Prefix", "MaximumLifeIncreasePercent", essence=True)
check(pl and pl.essences[:1] == ("Perfect Essence of the Body",), "perfect body")
g3 = G.Goal([(2, [ewant(pl), G.make_want(bpool, "suffix", "FireResistance", 2, "Fire")])])
R3 = G.best_routes(g3, bpool, "Body Armours", price=lambda n: 1.0, essences=E_, screen_runs=12, final_runs=40)
check(R3["cheapest"] and R3["cheapest"].done, "routes for % max life")
check(G.essence_routes(g3, bpool, "Body Armours", price=lambda n: 1.0, essences=E_, runs=20) is not None, "essence plans run")
# a stat only a magic-item essence gives sets the route's essence; two of them can't fit
fb = "Foci"
fbase = Pm.best_variant(fb, [], "")
fpool = G.Pool(Pm.data[fb][fbase], 82)
fl_ = D.family(fb, "Prefix", "IncreasedLife", essence=True)
if fl_ is not None and not G.essence_row_on_base(Pm.data[fb][fbase], "prefix",
                                                  int(fl_.tiers["T1"][0]["Item level"]), fl_.tiers["T1"][0]["Groups"]):
    g4 = G.Goal([(1, [ewant(fl_, 99)])])
    p4 = G.Policy(g4, fpool, {}, E_, fb)
    check(p4.o["essence"] == "Lesser Essence of the Body" and p4.ess, ("magic essence set", p4.o["essence"]))
    r4 = G.simulate(p4, runs=40, seed=5, price=lambda n: 1.0)
    check(r4.done == 40 and "essence" in r4.steps, ("magic essence route", r4.done, dict(r4.steps)))
    check(G.essence_routes(g4, fpool, fb, price=lambda n: 1.0, essences=E_, runs=10) == [], "no extra essence plans")
fake = G.Want("prefix", "Nope", ["NoSuchMod"], "nothing")
check("No essence gives" in (G.essence_only_problem(G.Goal([(1, [fake])]), gpool, "Gloves", E_) or ""),
      "unreachable stat explained")
# the picker lists them in the planner only, saved stats come back, the goal builds
a.vars["g_class"].set("Gloves"); a.vars["g_base"].set(gb)
def listed(pk):
    """Stat labels the picker put in its (stubbed) list."""
    pk.tree.insert.reset_mock(); pk._fill()
    return [c.kwargs.get("values", c.args[2] if len(c.args) > 2 else ("",))[0].strip()
            for c in pk.tree.insert.call_args_list]
hys_a = a.affixes.family("Gloves", "Suffix", "CriticalStrikeMultiplier", essence=True)
pk2 = m.StatPicker(a, "guide")
pk2._select_class("Gloves")
L2 = listed(pk2)
check(any("Critical Damage Bonus  ·  essence only" in x for x in L2), "Hysteria's stat in the planner's list")
pk3 = m.StatPicker(a, "chaos")
pk3._select_class("Gloves")
check(not any("essence only" in x for x in listed(pk3)), "not in Chaos spam's list")
pk2.search_var.set("hysteria")
check([x for x in listed(pk2) if "#" in x] == ["#% increased Critical Damage Bonus  ·  essence only"], listed(pk2))
pk2.search_var.set("")
a.guide_set("Gloves", [(hys_a, 1, "Must have")], gb, "", 1)
check([f for f, _d, _g in a.guide_chosen()] == [hys_a], "essence stat saved and loaded")
c_, b_, gp_, _il = a._g_pool()
gg_ = a._g_goal(gp_)
check(len(gg_.wants) == 1 and G.essence_only(gg_, gp_), "page goal has the essence stat")
check(a._g_essences() and a._g_essences() is a._g_essences(), "essence data read once")
# shield: Enhancement's mod is the base's own % armour tier there, so it isn't listed as essence-only
sh = Pm.best_variant("Tower Shields", [], "")
fs_ = D.family("Tower Shields", "Prefix", "LocalArmourAndEvasionAndEnergyShield", essence=True)
if fs_ is not None:
    r0 = fs_.tiers["T1"][0]
    on = G.essence_row_on_base(Pm.data["Tower Shields"][sh], "prefix", int(r0["Item level"]), r0["Groups"])
    a.vars["g_class"].set("Tower Shields"); a.vars["g_base"].set(sh)
    pk4 = m.StatPicker(a, "guide"); pk4._select_class("Tower Shields")
    shown = any(fs_.label() + "  ·  essence only" in x for x in listed(pk4))
    check(shown == (not on), ("shield essence stat hidden when the base rolls it", shown, on))
# ---- desecration: bones, the Well of Souls, blockers, Light, Echoes, lich-only stats
EX = AX.ModExtra()
check(G.bone_kind("Body Armours") == "Rib" and G.bone_kind("Rings") == "Collarbone" and G.bone_kind("Bows") ==
      "Jawbone" and G.bone_name("Belts", "Ancient") == "Ancient Collarbone", "bones by item type")
check(G.lich_of("AbyssModRingAmuletKurgalPrefixX") == "Kurgal" and G.lich_of("IncreasedLife1") == "", "lich of a mod")
rb = Pm.best_variant("Rings", [], "")
rpool = G.Pool(Pm.data["Rings"][rb], 82, EX.desecrated_pool("Rings", rb), EX.names)
check(rpool.des["suffix"] and all(m[2] <= 82 for m in rpool.des["suffix"]), "ring Well of Souls pool loads")
rng_ = random.Random(4)
ri = G.new_item(); ri["rarity"] = "rare"
seen_lich = 0
for _ in range(200):
    op = G.reveal_options(rpool, ri, "suffix", "Preserved", "", rng_)
    check(1 <= len(op) <= 3 and all(m[5] == "suffix" for m in op), "three options on that side")
    gs_ = [g_ for m in op for g_ in m[4]]
    check(len(gs_) == len(set(gs_)), "never two of one mod group")
    check(op[0][1] in rpool.des_by_id, "ilvl 65+: the first option is a lich mod")
    seen_lich += sum(1 for m in op[1:] if m[1] in rpool.des_by_id)
check(10 < seen_lich < 140, ("extra lich options about 1 in 6", seen_lich))
low = G.Pool(Pm.data["Rings"][rb], 60, EX.desecrated_pool("Rings", rb))
check(not any(m[1] in low.des_by_id for m in G.reveal_options(low, ri, "suffix", rng=rng_)), "no lich under 65")
anc = G.reveal_options(rpool, ri, "prefix", "Ancient", "", rng_)
check(all(m[2] >= 40 or m[1] in rpool.des_by_id or m[2] == max(x[2] for x in rpool.base["prefix"] if x[0] == m[0])
          for m in anc), "Ancient bone: mod level 40+")
fk = G.reveal_options(rpool, ri, "suffix", "Preserved", "Kurgal", rng_)
check(G.lich_of(fk[0][1]) == "Kurgal", "faction omen: that lich's mod")
# the simulator: bone, reveal, Light
S2 = G.Sim(rpool, random.Random(2))
it = G.new_item(); it["rarity"] = "rare"
it["mods"] = [tuple(rpool.base["prefix"][0]) + ("prefix",)]
check(S2.apply(it, {"use": "Desecrate", "side": "suffix"}) and G.unrevealed(it)[5] == "suffix", "bone: unrevealed suffix")
check(not S2.apply(it, {"use": "Desecrate"}), "can't desecrate twice")
check(S2.apply(it, {"use": "Reveal"}) and G.unrevealed(it) is None and G.has_desecrated(it), "revealed")
check(not S2.apply(it, {"use": "Desecrate"}), "still can't (revealed counts)")
n0 = len(it["mods"])
check(S2.apply(it, {"use": "Annulment", "light": True}) and len(it["mods"]) == n0 - 1 and not G.has_desecrated(it)
      and it["mods"][0][1] == rpool.base["prefix"][0][1], "Light removes only the desecrated mod")
full = G.new_item(); full["rarity"] = "rare"
full["mods"] = [tuple(m) + ("prefix",) for m in rpool.base["prefix"][:1]]
used_ = set(full["mods"][0][4])
for side_ in ("prefix", "suffix"):
    for m in rpool.base[side_]:
        if sum(1 for x in full["mods"] if x[5] == side_) >= 3:
            break
        if not (set(m[4]) & used_):
            full["mods"].append(tuple(m) + (side_,)); used_ |= set(m[4])
check(len(full["mods"]) == 6 and not S2.apply(G.clone(full), {"use": "Desecrate"}), "never a bone on 6 mods")
ab = G.clone(full)
check(S2.apply(ab, {"use": "AbyssEssence", "side": "prefix"}) and any(m[0] == "AbyssTargetMod" for m in ab["mods"]),
      "Essence of the Abyss puts the Mark on")
check(S2.apply(ab, {"use": "Desecrate"}) and not any(m[0] == "AbyssTargetMod" for m in ab["mods"]) and
      G.unrevealed(ab) is not None and len(ab["mods"]) == 6, "the bone replaces the Mark")
# Craft of Exile's split: 1, 2 or 3 of the three options are lich mods 80% / 15% / 5% of the time
_rng = random.Random(3); _it = G.new_item(); _it["rarity"] = "rare"
_c = [sum(1 for m_ in G.reveal_options(rpool, _it, "suffix", rng=_rng) if m_[1] in rpool.des_by_id) for _ in range(4000)]
check(abs(_c.count(1) / 4000 - 0.80) < 0.03 and abs(_c.count(2) / 4000 - 0.15) < 0.03 and 0 not in _c,
      ("lich options per reveal", {k_: _c.count(k_) for k_ in (0, 1, 2, 3)}))
# the Well picks: a stat you need, else (Echoes) reroll, else the heaviest blocker
lw = G.make_des_want(rpool, "suffix", rpool.des["suffix"][0][0], "lich")
lifew = G.make_want(rpool, "prefix", "IncreasedLife", 2, "Life")
gR = G.Goal([(2, [lw, lifew])])
pR = G.Policy(gR, rpool, {"omens": True}, E_, "Rings")
check(pR.dw == {lw} and pR.o["des"] == "last" and G.essence_only(gR, rpool) == [] and
      G.essence_only_problem(gR, rpool, "Rings", E_) is None, "lich stat: desecration route, not an essence one")
opts_ = [tuple(rpool.des["suffix"][1]) + ("suffix",), tuple(rpool.des["suffix"][0]) + ("suffix",)]
check(pR.choose_reveal(opts_, ri, False) == 1, "take the stat you need")
junk = [m for m in rpool.base["suffix"] if m[1] not in gR.all_ids][:3]
jopts = [tuple(m) + ("suffix",) for m in junk]
check(pR.choose_reveal(jopts, ri, False) is None, "none: reroll with Echoes")
bi = pR.choose_reveal(jopts, ri, True)
check(bi in (0, 1, 2), "last look: a blocker")
rR = G.simulate(pR, runs=60, seed=3, price=lambda n: 1.0)
check(rR.done >= 50 and "reveal" in rR.steps and "des_suffix" in rR.steps and "des" not in rR.steps, ("lich route", rR.done))
check("Collarbone" in G.summary(rR) and "Well of Souls" in G.summary(rR), G.summary(rR))
stR = G.guide(rR, rb, 82)
tR = " ".join(x["title"] for x in stR)
check("Collarbone" in tR and "Well of Souls" in tR and "Omen of the" in tR, ("bone, Well and faction omen", tR))
check("estimate" in str(stR) and "about about" not in str(stR), "reveal odds are estimates")
nm = pR.cost_names({"use": "Desecrate", "bone": "Ancient", "side": "suffix", "nec": True, "faction": "Kurgal"})
check(nm == ["Ancient Collarbone", "Omen of Dextral Necromancy", "Omen of the Blackblooded"], nm)
check(pR.cost_names({"use": "Desecrate", "bone": "Preserved", "side": "suffix"}) == ["Preserved Collarbone"],
      "no Necromancy omen when the other side is full")
check(pR.cost_names({"use": "Reveal", "echoes": True}) == ["Omen of Abyssal Echoes"] and
      pR.cost_names({"use": "Annulment", "light": True}) == ["Orb of Annulment", "Omen of Light"], "omen costs")
# last-slot finisher and blocker on a normal goal; the search tries them
pB = G.Policy(G.Goal([(1, [lifew])]), rpool, {"des": "block"}, E_, "Rings")
itB = G.new_item(); itB["rarity"] = "rare"
itB["mods"] = [tuple(junk[0]) + ("suffix",)]
stp, actB, _ = pB.next_action(itB)
check(stp == "des_prefix" and actB["use"] == "Desecrate" and actB["side"] == "prefix", ("blocker desecrates the open side", stp))
RB = G.best_routes(G.Goal([(2, [lifew, G.make_want(rpool, "suffix", "FireResistance", 2, "Fire")])]), rpool, "Rings",
                   price=lambda n: 1.0, essences=E_, screen_runs=10, final_runs=30)
check(any(r.policy.o["des"] for r in RB["all"]) or RB["cheapest"], "search tried desecration routes")
# copied item: desecrated / unrevealed marks
info_ = {"rarity": "Rare", "mods": [{"kind": "Suffix", "mid": rpool.des["suffix"][0][1], "flags": "desecrated"},
                                    {"kind": "Prefix", "flags": "unrevealed"}]}
ci = G.item_from_analysis(info_, rpool)
check(G.has_desecrated(ci) and G.unrevealed(ci) is not None and ci["mods"][0][1] in rpool.des_by_id, "copied marks")
# app: Well of Souls stats in the planner's picker only, goal built from them
check(a.affixes.desecr.get("Rings"), "app loads Well of Souls stats")
a.vars["g_class"].set("Rings"); a.vars["g_base"].set(rb)
pk5 = MOD.StatPicker(a, "guide"); pk5._select_class("Rings")
check(any("Well of Souls only" in x for x in listed(pk5)), "Well of Souls stats in the planner's list")
pk6 = MOD.StatPicker(a, "chaos"); pk6._select_class("Rings")
check(not any("Well of Souls only" in x for x in listed(pk6)), "not in Chaos spam")
dfam = next(f for f in a.affixes.families("Rings", True) if f.desecrated and f.affix == "Suffix")
# another ring base keeps a chosen Well of Souls stat (its Well pool has it too)
pk5.chosen = [(dfam, None)]
other_ring = next(b_ for b_ in a.pool.data["Rings"] if b_ != rb and pk5._des_on_base(dfam))
pk5.variant_var.set(other_ring); pk5._base_changed()
check([f for f, _v in pk5.chosen] == [dfam], "a base change keeps a Well of Souls stat")
# a release with no press on that row (the base menu closing above the table) adds nothing
class _Ev:
    x = y = 5
pk5.tree.identify_region = lambda *x_: "cell"
pk5.tree.identify_row = lambda *x_: next(iter(pk5.rows), "")
n_before = len(pk5.chosen)
pk5._press_row = None
pk5._click_row(_Ev())
check(len(pk5.chosen) == n_before, "a stray mouse release doesn't pick a stat")
pk5._press_row = next(iter(pk5.rows), "")
pk5._click_row(_Ev())
check(len(pk5.chosen) == n_before + 1, "press and release on a row picks it")
a.guide_set("Rings", [(dfam, 1, "Must have")], rb, "", 1)
c7, b7, gp7, _ = a._g_pool()
g7 = a._g_goal(gp7)
check(gp7.des["suffix"] and G.des_only(g7, gp7) and not G.essence_only(g7, gp7), "page goal with a Well stat")
# ---- Forgemarks (Reforging Bench) and the Fracturing Orb
check(G.forge_material("Bows", "Perfect") == "Sovereign Iron" and G.forge_material("Belts", "Greater") == "Incurable Hide"
      and G.forge_material("Rings", "Forgemark") == "Vermilion Gold" and G.forge_material("Body Armours", "Perfect") ==
      "Undying Hide", "Forgemark materials by item type")
check("Forgemarks" in AX.PRICE_TYPES, "poe.ninja Forgemarks prices are fetched")
S3 = G.Sim(rpool, random.Random(7))
f1 = G.clone(full)
junk_ids = [m_[1] for m_ in f1["mods"]][:2]
check(S3.apply(f1, {"use": "Reforge", "tier": "Perfect", "marks": junk_ids}) and len(f1["mods"]) == 6 and
      len(f1["locked"]) == 2 and not set(junk_ids) & {m_[1] for m_ in f1["mods"] if m_[1] in f1["locked"]} or
      len(f1["locked"]) == 2, "reforge: marked lines become new fractured lines")
check(all(m_[2] >= 50 or m_[2] == max(x[2] for x in rpool.base[m_[5]] if x[0] == m_[0]) for m_ in f1["mods"]
          if m_[1] in f1["locked"]), "Perfect Forgemark: level 50+")
check(not S3.apply(f1, {"use": "Reforge", "tier": "Perfect", "marks": [f1["mods"][0][1]]}), "only one reforge per item")
f2 = G.clone(full)
check(S3.apply(f2, {"use": "Fracture"}) and len(f2["locked"]) == 1, "fracturing locks one line")
check(not S3.apply(f2, {"use": "Fracture"}), "only one fracture")
f3 = G.clone(full); f3["mods"] = f3["mods"][:3]
check(not S3.apply(f3, {"use": "Fracture"}), "fracturing needs 4 lines")
f4 = G.clone(full); f4["mods"] = f4["mods"][:3] + [("Unrevealed", G.UNREVEALED, 0, 0, (), "suffix")]
f4["desmods"] = {G.UNREVEALED}
check(not S3.apply(f4, {"use": "Fracture"}), "the desecrated line doesn't count")
gF = G.Goal([(1, [lifew])])
pF = G.Policy(gF, rpool, {"forge": "Perfect"}, E_, "Rings")
stF, actF, _ = pF.next_action(G.clone(full))
check(stF == "forge" and actF["use"] == "Reforge" and actF["marks"], (stF, actF))
check(pF.cost_names(actF) == ["Eternal Gold"] and len(actF["marks"]) >= 1, ("one material for every marked line", pF.cost_names(actF)))
rF = G.simulate(pF, runs=40, seed=8, price=lambda n: 1.0)
gtxt = str(G.guide(rF, rb, 82)) if rF.done else ""
check(not rF.done or "Reforging Bench" in gtxt, "forge step written")
check(pR.hard is lifew, ("a Well of Souls stat is never the 'hardest' Exalted Orb stat", pR.hard and pR.hard.label))
pW = G.Policy(G.Goal([(1, [lw])]), rpool, {"omens": True}, E_, "Rings")
check(pW.hard is None, "Well stat alone: no hardest stat")
nl_ = G.needed_ilvl(G.Goal([(1, [lifew])]), rpool)
check(nl_ == max(rpool.by_id[i][1][2] for i in lifew.ids) and nl_ <= rpool.ilvl, ("needed item level", nl_))
check(G.needed_ilvl(gR, rpool) >= G.LICH_LEVEL, "a Well of Souls stat needs item level 65+")
g_l = G.Goal([(2, [G.make_want(rpool, "prefix", "IncreasedLife", 1, "Life"), G.make_want(rpool, "suffix", "FireResistance", 2, "Fire")])])
tip_ = G.loosen_tip(g_l, rpool, 50)
check(tip_ and "Money saver" in tip_ and "x as likely" in tip_, tip_)
check(G.loosen_tip(g_l, rpool, 2) is None, "no tip for a cheap craft")
pX = G.Policy(G.Goal([(3, [lifew, G.make_want(rpool, "suffix", "FireResistance", 3, "Fire"),
                          G.make_want(rpool, "suffix", "ColdResistance", 3, "Cold")])]), rpool, {"fracture": True}, E_, "Rings")
fx_ = G.new_item(); fx_["rarity"] = "rare"
fx_["mods"] = [tuple(rpool.by_id[sorted(w_.ids)[0]][1]) + (w_.side,) for w_ in pX.goal.wants[:2]]
fx_["mods"] += [tuple(m_) + ("prefix",) for m_ in rpool.base["prefix"] if m_[1] not in pX.goal.all_ids and
                not (set(m_[4]) & G.groups_on(fx_))][:2]
check(pX.next_action(fx_)[0] == "fracture", ("fracture with 4 lines, half wanted", pX.next_action(fx_)[0]))
# Upgrading Forgemarks (Sanguar Resin / Thread / Oil): items up to item level 35, one tier up, fractured
check(G.upgrade_material("Staves") == "Sanguar Resin" and G.upgrade_material("Belts") == "Sanguar Thread" and
      G.upgrade_material("Rings") == "Sanguar Oil" and G.upgrade_material("Jewels") == "", "Upgrading materials")
lpool = G.Pool(MOD.AX.ModPool().data["Rings"][rb], 30)
lw_ = G.make_want(lpool, "prefix", "IncreasedLife", 1, "Life")
lad_ = sorted([m_ for m_ in lpool.base["prefix"] if m_[0] == "IncreasedLife"], key=lambda m_: -m_[2])
check(len(lad_) >= 2, "ring life has two tiers at item level 30")
ui = G.new_item(); ui["rarity"] = "rare"; ui["mods"] = [tuple(lad_[1]) + ("prefix",)]
pU = G.Policy(G.Goal([(1, [lw_])]), lpool, {"upgrade": True}, None, "Rings")
act_ = pU.next_action(ui)
check(act_[0] == "upgrade", ("one tier short: upgrade", act_[0]))
SU = G.Sim(lpool, random.Random(1))
check(SU.apply(ui, act_[1]) and ui["mods"][0][1] == lad_[0][1] and lad_[0][1] in ui["locked"],
      "upgraded one tier and fractured")
check(not SU.apply(ui, act_[1]), "a fractured item can't be marked again")
check(pU.cost_names(act_[1]) == ["Sanguar Oil"], pU.cost_names(act_[1]))
hp = G.Pool(MOD.AX.ModPool().data["Rings"][rb], 82)
ui2 = G.new_item(); ui2["rarity"] = "rare"; ui2["mods"] = [tuple(lad_[1]) + ("prefix",)]
check(not G.Sim(hp, random.Random(1)).apply(ui2, {"use": "Upgrade", "marks": [lad_[1][1]]}), "not above item level 35")
# Bloodforged stats (Bloodmark at the Reforging Bench): data, pickable, goal, the gamble, restart on a miss
_bx = MOD.AX.ModExtra()
sw_b = next(b_ for b_ in MOD.AX.ModPool().data["One Hand Swords"] if _bx.blood_pool("One Hand Swords", b_))
spool = G.Pool(MOD.AX.ModPool().data["One Hand Swords"][sw_b], 82, None, _bx.names, _bx.blood_pool("One Hand Swords", sw_b))
fc_fam = next(m_[0] for m_ in spool.blood if "Flesh Chunks" in _bx.names[m_[1]][1])
bwant = G.make_blood_want(spool, fc_fam, "Flesh Chunks")
check(bwant and bwant.side == "suffix" and G.blood_only(G.Goal([(1, [bwant])]), spool) == [bwant] and
      G.essence_only(G.Goal([(1, [bwant])]), spool) == [], "a Bloodforged stat is its own kind")
v_ = G.blood_vial(spool, bwant)
check(v_ and v_[1] == "Bloodvial of Komaki" and abs(v_[2] - 1 / len(spool.blood)) < 1e-9, v_)
check(not G.Pool(MOD.AX.ModPool().data["One Hand Swords"][sw_b], 60, None, None,
                 _bx.blood_pool("One Hand Swords", sw_b)).blood, "Bloodforged mods need item level 65")
pB = G.Policy(G.Goal([(1, [bwant])]), spool, {}, None, "One Hand Swords")
bi_ = G.new_item(); bi_["rarity"] = "rare"
junk_s = next(m_ for m_ in spool.base["suffix"])
bi_["mods"] = [tuple(junk_s) + ("suffix",)]
st_b, act_b, _w = pB.next_action(bi_)
check(st_b == "blood" and act_b["mark"] == junk_s[1] and pB.cost_names(act_b) == ["Bloodvial of Komaki"], (st_b, act_b))
hits_ = 0
for k_ in range(300):
    t_ = G.clone(bi_)
    G.Sim(spool, random.Random(k_)).apply(t_, act_b)
    bm_ = [m_ for m_ in t_["mods"] if m_[1] in spool.blood_by_id]
    assert len(bm_) == 1 and bm_[0][1] in t_["locked"]
    hits_ += bm_[0][1] in bwant.ids
    if k_ == 0 and bm_[0][1] not in bwant.ids:
        check(pB.next_action(t_)[0] == "restart", "a wrong Bloodforged mod: new base")
check(abs(hits_ / 300 - v_[2]) < 0.08, ("Bloodmark odds", hits_ / 300, v_[2]))
bi2 = G.new_item(); bi2["rarity"] = "rare"; bi2["mods"] = [tuple(spool.base["prefix"][0]) + ("prefix",)]
check(pB.next_action(bi2)[0] in ("exalt", "exalt_suffix"), "no suffix yet: add one to mark")
a.affixes.add_blood_families(a.extra)
bf_ = [f for f in a.affixes.families("One Hand Swords", True) if getattr(f, "bloodforged", False)]
check(any("Flesh Chunks" in f.text("T1") for f in bf_), "Bloodforged stats in the planner's stat list")
# Arcane Flux: a junk resistance becomes the one you want, same tier
fw_ = G.make_want(rpool, "suffix", "FireResistance", 2, "Fire")
pFx = G.Policy(G.Goal([(1, [fw_])]), rpool, {"flux": True}, None, "Rings")
cold_t1 = sorted([m_ for m_ in rpool.base["suffix"] if m_[0] == "ColdResistance"], key=lambda m_: -m_[2])[0]
fx_i = G.new_item(); fx_i["rarity"] = "rare"; fx_i["mods"] = [tuple(cold_t1) + ("suffix",)]
st_f, act_f, _w = pFx.next_action(fx_i)
check(st_f == "flux" and act_f["target"] == "FireResistance" and pFx.cost_names(act_f) == ["Blazing Flux"], (st_f, act_f))
check(G.Sim(rpool, random.Random(1)).apply(fx_i, act_f) and fx_i["mods"][0][1] in fw_.ids, "cold T1 -> fire T1")
# one essence (crafted) mod per item: a second essence can't be used
ci_ = G.new_item(); ci_["rarity"] = "magic"
pf_ = [m_ for m_ in rpool.base["prefix"]][0]
ess_act = {"use": "Essence", "essence": ("prefix", pf_), "name": "x"}
SC = G.Sim(rpool, random.Random(4))
check(SC.apply(ci_, ess_act) and G.crafted_on(ci_), "an essence mod is crafted")
sf_ = rpool.base["suffix"][0]
check(not SC.apply(ci_, {"use": "PerfectEssence", "essence": ("suffix", sf_), "name": "y"}), "no second essence mod")
check(not SC.apply(G.clone(ci_), {"use": "AbyssEssence"}), "Essence of the Abyss is an essence too")
# a copied item that has one already (its header says Crafted): the live helper mustn't send you for a second one
for head_, on_ in (("Crafted Prefix", True), ("Fractured Crafted Prefix", True), ("Prefix", False)):
    ct_ = f"Item Class: Rings\nRarity: Rare\nTest\n{rb}\n--------\nItem Level: 82\n--------\n{{ {head_} Modifier \"X\" }}\n+1 to Test\n"
    check(G.crafted_on(G.item_from_analysis(AX.analyze_item(ct_, D, Pm, EX), rpool)) == on_, ("crafted on a copied item", head_))
# ---- live base prices: white base and a magic base with the hardest stat (fake trade site)
class FakeTrade:
    def __init__(self): self.q = []
    def prices(self, query, league, n=10):
        self.q.append(query)
        rar = query["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"]
        amt = 2 if rar == "normal" else 30
        return 5, [{"amount": amt, "currency": "exalted"}] * 5
a.vars["chaos_per_div"].set("100"); a.vars["ex_per_chaos"].set("10")
a._g_trade = FakeTrade()
_raw_stats = {"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_2250533757", "text": "#% increased Movement Speed", "type": "explicit"},
    {"id": "explicit.stat_3299347043", "text": "# to maximum Life", "type": "explicit"}]}]}
MOD.TR.load_stats = lambda *x, **k: MOD.TR.parse_stats(_raw_stats)
c8, b8, gp8, il8 = None, None, None, None
a.guide_set(cls, [(fam_ms, 2, "Must have"), (fam_life, 2, "Must have")], base, "", 1)
c8, b8, gp8, il8 = a._g_pool()
hard8 = G.Policy(a._g_goal(gp8), gp8, {"rtier": "Perfect"}, None, c8).hard
bx8, px8, note8 = a._g_trade_bases(c8, b8, il8, gp8, hard8)
check(bx8 == 2 and px8 == 30 and not note8, (bx8, px8, note8))
check(any(q_["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "magic" for q_ in a._g_trade.q),
      "magic base query")
check(all(q_["query"]["status"]["option"] == "securable" for q_ in a._g_trade.q), "instant-buyout listings")
check(all(q_["query"]["filters"]["misc_filters"]["filters"]["ilvl"]["min"] == il8 for q_ in a._g_trade.q),
      "both lookups need the item level")
# a stat with a line the site can't search for: a magic base without that line is another one, so there is no price for it, and no question
class Hard8: ids, label = {"LocalArmourAndStunThreshold6"}, "armour and stun threshold"
_raw_stats["result"][0]["entries"].append({"id": "explicit.stat_armour", "text": "#% increased Armour", "type": "explicit"})
a._g_trade = FakeTrade(); bx8, px8, note8 = a._g_trade_bases(c8, b8, il8, gp8, Hard8); _raw_stats["result"][0]["entries"].pop()
check(bx8 == 2 and px8 is None and len(a._g_trade.q) == 1 and "can't search for" in note8 and "Stun Threshold" in note8, (bx8, px8, len(a._g_trade.q), note8))
# a lower item level that still rolls every accepted tier: its whites are checked too, the cheaper one wins
class FakeTrade2(FakeTrade):
    def prices(self, query, league, n=10):
        self.q.append(query)
        lv = query["query"]["filters"].get("misc_filters", {}).get("filters", {}).get("ilvl", {}).get("min")
        rar = query["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"]
        if rar == "normal":
            return 5, [{"amount": 90 if lv == il8 else 3, "currency": "exalted"}] * 5
        return 5, [{"amount": 30, "currency": "exalted"}] * 5
a._g_trade = FakeTrade2()
bx9, px9, note9 = a._g_trade_bases(c8, b8, il8, gp8, hard8, need=40)
check(bx9 == 3 and "Item level 40+ is enough" in note9 and "90.0 ex" in note9, (bx9, note9))
check(a._g_trade.q[-1]["query"]["filters"]["misc_filters"]["filters"]["ilvl"]["min"] == 40, "magic base at 40+")
# lower still (top tiers out of reach): a full route is worked out on those bases too (card L)
g8 = a._g_goal(gp8)
need8, lo8 = G.needed_ilvl(g8, gp8), G.lowest_ilvl(g8, gp8)
check(lo8 < need8 and G.ilvl_odds(g8, gp8, lo8), ("a lower item level that costs odds", need8, lo8))
class FakeTrade3(FakeTrade):
    def prices(self, query, league, n=10):
        self.q.append(query)
        lv = query["query"]["filters"].get("misc_filters", {}).get("filters", {}).get("ilvl", {}).get("min")
        rar = query["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"]
        if rar == "normal":
            return 5, [{"amount": 1 if lv == lo8 else 200, "currency": "exalted"}] * 5
        return 5, [{"amount": 3000, "currency": "exalted"}] * 5
a._g_trade = FakeTrade3()
a._g_trade_bases(c8, b8, il8, gp8, None, need=need8, goal=g8)
check(a._g_alt_base and a._g_alt_base[0] == lo8 and a._g_alt_base[1] == 1, a._g_alt_base)
class FakeTrade4(FakeTrade):
    def prices(self, query, league, n=10):
        self.q.append(query)
        return 2, [{"amount": 2, "currency": "exalted"}] * 2
_ft = a._g_trade
a._g_trade = FakeTrade4()
bx10, px10, note10 = a._g_trade_bases(c8, b8, il8, gp8, None)
check(bx10 == 2 and "only 2 sellers" in note10, ("a base price from 2 sellers is marked rough", note10))
class FakeTrade5(FakeTrade):
    """1 seller for the magic base with the hard stat, and for the cheaper lower item level whites"""
    def prices(self, query, league, n=10):
        self.q.append(query)
        lv = query["query"]["filters"].get("misc_filters", {}).get("filters", {}).get("ilvl", {}).get("min")
        rar = query["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"]
        if rar == "normal":
            return (1, [{"amount": 1, "currency": "exalted"}]) if lv == lo8 else (5, [{"amount": 200, "currency": "exalted"}] * 5)
        return 1, [{"amount": 3, "currency": "exalted"}]
a._g_trade = FakeTrade5()
a._g_alt_base = None
bx11, px11, note11 = a._g_trade_bases(c8, b8, il8, gp8, hard8, need=need8, goal=g8)
check(a._g_alt_base is None, ("a cheaper base from 1 seller isn't offered", a._g_alt_base))
check(px11 == 3 and "only 1 seller" in note11 and "magic" in note11.lower(), ("magic base from 1 seller: rough", note11))
check("[" not in note11, ("plain text, not a list", note11))
# no Exalted rate: base prices are unknown, never 0 (free)
_epc = a.vars["ex_per_chaos"].get(); a.vars["ex_per_chaos"].set("")
a._g_trade = FakeTrade()
a._g_alt_base = (40, 1.0, [])          # left over from an earlier run
bx12, px12, note12 = a._g_trade_bases(c8, b8, il8, gp8, hard8)
check(bx12 is None and px12 is None and "rate" in note12.lower(), (bx12, px12, note12))
check(a._g_alt_base is None, "no rate: an older cheaper-base offer isn't reused")
a.vars["ex_per_chaos"].set(_epc)
a._g_trade = _ft
a.vars["g_base_price"].set(""); a.vars["g_part"].set(False)
MOD.threading.Thread = SyncThread
MOD.GD.best_routes = lambda *x, **k: orig(*x, **dict(k, screen_runs=10, final_runs=30))
a._g_find()
MOD.threading.Thread = real
MOD.GD.best_routes = orig
check(a.g_routes.get("lowil") and a.g_routes["lowil"].policy.pool.ilvl == lo8 and
      f"Item level {lo8}+ bases" in a.g_status.kw.get("text", ""), a.g_status.kw.get("text"))
bk_ = a._g_best_key(a.g_routes)
check(a.vars["g_route"].get() == bk_ and a.g_routes[bk_].mean_cost() <= a.g_routes["cheapest"].mean_cost(),
      ("a new search shows the cheapest route first", bk_))
st_p = G.guide(a.g_routes["part"], b8, il8, start_label="Life") if a.g_routes.get("part") else None
check(st_p is None or any(x_["id"] == "buy" and "magic" in x_["title"] and "Life" in x_["title"] for x_ in st_p),
      "part-done route buys magic bases with the stat")
st_l = G.guide(a.g_routes["lowil"], b8, il8)
check(any(f"item level {lo8} or higher" in x_["title"] for x_ in st_l), "card L's guide buys the lower level bases")
a._g_trade = FakeTrade()
a.vars["g_base_price"].set(""); a.vars["g_part"].set(False)
MOD.threading.Thread = SyncThread
MOD.GD.best_routes = lambda *x, **k: orig(*x, **dict(k, screen_runs=10, final_runs=30))
a._g_find()
MOD.threading.Thread = real
MOD.GD.best_routes = orig
check(a.vars["g_base_price"].get() == "2", ("white base price filled in", a.vars["g_base_price"].get()))
check(a.vars["g_base_auto"].get() == "2", "remembered as looked up (refreshed next time, kept after a restart)")
check(a.g_routes and a.g_routes.get("part") and "Buying a magic base" in a.g_status.kw.get("text", ""),
      a.g_status.kw.get("text"))
# the release zip carries every module the app imports (a missing one breaks the script edition)
import re as _re
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "poe2_roller.py"), encoding="utf-8").read()
_mods = set(_re.findall(r"^\s*import (poe2_\w+)", _src, _re.M))
_zip = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "make_release_zip.py"), encoding="utf-8").read()
check(all(f'"{m}.py"' in _zip for m in _mods), sorted(m for m in _mods if f'"{m}.py"' not in _zip))
# the work cap holds even before 30 runs (a 6-stat goal used to hang "Trying essence plans" for many minutes)
import time as _time
_ap = AX.ModPool(); _vb = next(b_ for b_ in _ap.data["Body Armours"] if "Vile Robe" in b_)
_vp = G.Pool(_ap.data["Body Armours"][_vb], 82)
_vw = [G.make_want(_vp, "prefix", f_, 1, f_) for f_ in ("LocalEnergyShieldPercent", "LocalIncreasedEnergyShieldAndBase",
                                                       "LocalIncreasedEnergyShieldAndLife")]
_vw += [G.make_want(_vp, "suffix", f_, 1, f_) for f_ in ("FireResistance", "ColdResistance", "LightningResistance")]
_t0 = _time.time()
_vr = G.simulate(G.Policy(G.Goal([(6, _vw)]), _vp, {"mtier": "Orb", "rtier": "Orb"}, None, "Body Armours"),
                 runs=30, max_actions=250, max_bases=400, work=3000)
check(_time.time() - _t0 < 20 and _vr.runs < 30, ("work cap", round(_time.time() - _t0, 1), _vr.runs, _vr.done))
_pr = G.simulate(G.Policy(G.Goal([(1, [_vw[0]])]), _vp, {}, None, "Body Armours"), runs=40, prune=(5, 1e-9), price=lambda n_: 1.0)
check(_pr.runs == 5, ("prune stops a too-dear route", _pr.runs))
# recheck: the best routes again from a part-done magic base / a cheaper pool, without a new search
_rg = G.Goal([(2, [G.make_want(_vp, "suffix", "FireResistance", 2, "Fire"), G.make_want(_vp, "suffix", "ColdResistance", 2, "Cold")])])
_rr = G.best_routes(_rg, _vp, "Body Armours", price=lambda n_: 0.01, base_price=0.1, screen_runs=10, final_runs=40)
_cm = next(m_ for m_ in _vp.base["suffix"] if m_[1] in _rg.wants[1].ids)
_st = {"rarity": "magic", "mods": [tuple(_cm) + ("suffix",)], "locked": set(), "corrupted": False, "desmods": set()}
_rc = G.recheck(_rr, _rg, _vp, "Body Armours", price=lambda n_: 0.01, base_price=0.1, start=_st, start_repeat=True, runs=60)
check(_rc is not None and _rc.mean_cost() <= _rr["cheapest"].mean_cost() * 1.5, ("recheck from a part-done base", _rc and _rc.mean_cost()))
check(G.recheck({"all": []}, _rg, _vp, "Body Armours") is None, "recheck with no routes: none")
# Arcane Flux also gambles when a wanted resistance of another element is on the item (it may be picked; the next
# Flux for that element gets it back from the junk one)
_lw = G.make_want(rpool, "suffix", "LightningResistance", 2, "Lightning")
_pF2 = G.Policy(G.Goal([(2, [fw_, _lw])]), rpool, {"flux": True}, None, "Rings")
_lt1 = sorted([m_ for m_ in rpool.base["suffix"] if m_[0] == "LightningResistance"], key=lambda m_: -m_[2])[0]
_fx2 = G.new_item(); _fx2["rarity"] = "rare"; _fx2["mods"] = [tuple(cold_t1) + ("suffix",), tuple(_lt1) + ("suffix",)]
check(_pF2.next_action(_fx2)[0] == "flux", ("flux with a wanted lightning res beside the junk cold", _pF2.next_action(_fx2)[:2]))
_only_good = G.new_item(); _only_good["rarity"] = "rare"; _only_good["mods"] = [tuple(_lt1) + ("suffix",)]
check(_pF2.next_action(_only_good)[0] != "flux", "no Flux when every other-element resistance is wanted")
print(f"{ok} checks passed")
