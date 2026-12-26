# Appraise (2026-12-20): is a found item worth crafting on? The built-in lists' instant hint, the market reading
# (which extra stats the dearest listings carry), the targets, the verdict, and the app page. Stubbed tkinter, no
# network (trade client and route search replaced). Run: python tests/smoke_appraise.py
import os, sys, json, inspect
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_appraise as AP
import poe2_pobcraft as PC
import poe2_affixes as AX
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


def item(cls, base, rarity, mods, ilvl=82, extra=""):
    lines = [f"Item Class: {cls}", f"Rarity: {rarity}"]
    lines += ([f"Test Name", base] if rarity == "Rare" else [base])
    lines += ["--------", f"Item Level: {ilvl}", "--------"] + mods + ([extra] if extra else [])
    return "\n".join(lines) + "\n"


# ---- the lists: every item type named exists in the game data, every rule matches a stat that can roll there
pool = AX.ModPool() if hasattr(AX, "ModPool") else None
a = m.App()
a.clog.enabled = False
a._save_config = lambda *x, **k: None
for cls, rules in AP.WANTED.items():
    check(cls in a.pool.data, f"{cls} is an item type in the game data")
    texts = set()
    for base in a.pool.data[cls]:
        for f in PC.families(a.pool.data[cls][base], a.extra.names):
            texts.add(a.extra.names[f.tiers[0][0]][1])
    for label, rx in rules:
        check(any(__import__("re").search(rx, AP.plain(t)) for t in texts), f"{cls}: '{label}' can roll there")
check(AP.wanted_label("Boots", "35% increased Movement Speed") == "movement speed", "boots: movement speed")
check(AP.plain("+44(41-45)% to Fire Resistance") == "+#% to Fire Resistance", AP.plain("+44(41-45)% to Fire Resistance"))
check(AP.wanted_label("Wands", "+3 to Level of all Spell Skills") == "spell skill levels", "wands: spell levels")
check(AP.wanted_label("Wands", "Adds 26 to 44 Physical Damage") is None, "a wand doesn't want physical damage")
check(AP.wanted_label("Helmets", "15% increased Energy Shield Recharge Rate") is None, "recharge isn't % defences")
check(AP.wanted_label("Helmets", "(39-42)% increased Armour and Evasion / +(42-49) to maximum Life") == "% defences",
      "hybrid defence + life counts")

# ---- the instant hint (real copied-item text through analyze_item)
_f = {f.family: f for f in PC.families(a.pool.data["Helmets"]["Gladiatorial Helm"], a.extra.names)}
N_LIFE = a.extra.names[_f["IncreasedLife"].tiers[0][0]][0]
N_FIRE = a.extra.names[_f["FireResistance"].tiers[0][0]][0]
helm = item("Helmets", "Gladiatorial Helm", "Magic", [f"{{ Prefix Modifier \"{N_LIFE}\" (Tier: 1) — Life }}",
                                                      "+168(160-179) to maximum Life",
                                                      f"{{ Suffix Modifier \"{N_FIRE}\" (Tier: 1) — Fire, Resistance }}",
                                                      "+44(41-45)% to Fire Resistance"])
info = AX.analyze_item(helm, a.affixes, a.pool, a.extra)
check(info["item_class"] == "Helmets" and len(info["mods"]) == 2 and all(r["tier"] == 1 for r in info["mods"]),
      info["mods"])
h = AP.hint(info)
check(h["level"] == "look" and "room for 4 more" in h["text"] and "life" in h["text"] and "resistance" in h["text"],
      h)
one = dict(info, mods=info["mods"][:1])
check(AP.hint(one)["level"] == "maybe", AP.hint(one))
low = dict(info, mods=[dict(r, tier=5) for r in info["mods"]])
check(AP.hint(low)["level"] == "no" and "Probably not" in AP.hint(low)["text"], AP.hint(low))
check(AP.hint(dict(info, corrupted=True))["level"] == "no", "corrupted")
check(AP.hint(dict(info, unidentified=True))["text"].startswith("Unidentified"), "unidentified")
full = dict(info, rarity="Rare", open={"prefix": 0, "suffix": 0, "cap": 3})
check(AP.hint(full)["level"] == "full" and "price it as it is" in AP.hint(full)["text"], AP.hint(full))
check(AP.hint(dict(info, rarity="Unique"))["level"] == "no", "unique")
check(AP.hint({"item_class": "Jewels", "mods": []})["level"] == "", "no list for jewels: says so")
boots_full = {"item_class": "Boots", "rarity": "Rare", "open": {"prefix": 0, "suffix": 1},
              "mods": [{"kind": "Prefix", "lines": ["+150 to maximum Life"], "tier": 1},
                       {"kind": "Suffix", "lines": ["+44% to Fire Resistance"], "tier": 1}]}
check(AP.hint(boots_full, side_of=lambda lb: "prefix")["level"] == "no" and "movement speed" in
      AP.hint(boots_full, side_of=lambda lb: "prefix")["text"], "boots with no room for movement speed")
check(AP.hint(dict(boots_full, open={"prefix": 1, "suffix": 1}), side_of=lambda lb: "prefix")["level"] == "look",
      "boots with room for movement speed")

# ---- the market reading and the targets
one_b = a.pool.data["Helmets"]["Gladiatorial Helm"]
fams = PC.families(one_b, a.extra.names)
by = {f.family: f for f in fams}
keep = {("prefix", "IncreasedLife"), ("suffix", "FireResistance")}
L = [["+150 to maximum Life", "+44% to Fire Resistance", "90% increased Armour and Evasion", "+40% to Cold Resistance"],
     ["+150 to maximum Life", "+44% to Fire Resistance", "85% increased Armour and Evasion", "+20% to Chaos Resistance"],
     ["+150 to maximum Life", "+44% to Fire Resistance", "88% increased Armour and Evasion", "+38% to Cold Resistance"],
     ["+150 to maximum Life", "+44% to Fire Resistance", "17% increased Rarity of Items found"],
     ["+150 to maximum Life", "+44% to Fire Resistance", "+40% to Cold Resistance", "+40% to Cold Resistance"]]
cnt = AP.extra_counts(L, fams, "Helmets", keep)
check([(f.family, n) for f, n in cnt][:2] == [("LocalArmourAndEvasion", 3), ("ColdResistance", 3)] or
      [(f.family, n) for f, n in cnt][:2] == [("ColdResistance", 3), ("LocalArmourAndEvasion", 3)], cnt)
check(not any(f.family == "ItemFoundRarityIncreasePrefix" for f, n in cnt), "rarity isn't on the helmet list")
check(not any((f.side, f.family) in keep for f, n in cnt), "the item's own stats aren't extras")
# the PoE2 trade site's real shape (seen 2026-12-20): dict lines with [link|text] markup and the affix name
import poe2_trade as TR
check(TR.mod_line({"description": "40% increased [Armour|Armour] and [Evasion|Evasion]", "mods": [{"name": "Predator's",
                   "tier": "P1"}]}) == ("40% increased Armour and Evasion", "Predator's"), "dict line")
check(TR.mod_line({"description": "18% increased [ItemRarity|Rarity of Items] found"})[0] ==
      "18% increased Rarity of Items found", "link text after the bar")
check(TR.mod_line({"description": "+50 to all [Attributes]"})[0] == "+50 to all Attributes", "link with no bar")
check(TR.mod_line("+43 to maximum Life") == ("+43 to maximum Life", None), "plain text still works")
hyb = by["LocalIncreasedArmourAndEvasionAndLife"]
hname = a.extra.names[hyb.tiers[0][0]][0]
c2 = AP.extra_counts([[("40% increased Armour and Evasion", hname), ("+43 to maximum Life", hname)]] * 3, fams,
                     "Helmets", keep, a.extra.names)
check([(f.family, n) for f, n in c2] == [("LocalIncreasedArmourAndEvasionAndLife", 3)], ("a hybrid stays a hybrid", c2))
fin = AP.finishes(cnt, len(L), {"prefix": 2, "suffix": 2})
check(len(fin) == 2 and len(fin[0]) == 2 and len(fin[1]) == 1, fin)
check(AP.finishes(cnt, len(L), {"prefix": 0, "suffix": 0}) == [], "no room: no targets")
check(AP.finishes(cnt, 40, {"prefix": 2, "suffix": 2}) == [], "3 of 40 isn't a pattern")
check(AP.finishes(cnt, len(L), {"prefix": 2, "suffix": 2}, groups_taken=by["ColdResistance"].groups)[0][0].family ==
      "LocalArmourAndEvasion" and len(AP.finishes(cnt, len(L), {"prefix": 2, "suffix": 2},
                                                   groups_taken=by["ColdResistance"].groups)[0]) == 1, "mod groups")

# ---- the verdict (the owner's rule: beats the unlucky cost = worth; the average only = a gamble)
check(AP.verdict(1.0, 2.0, 3.0, 5)[0] == "worth", "sells above the unlucky cost")
check(AP.verdict(1.0, 4.0, 3.0, 5)[0] == "gamble", "above the average only")
# your own item is worth 10 and crafting on it costs 2: a finished one for 11 is less than you'd have
check(AP.verdict(12.0, 14.0, 11.0, 5, own=True) == ("no", "you'd get more by selling it as it is"), AP.verdict(12.0, 14.0, 11.0, 5, own=True))
check("your item plus even an unlucky craft" in AP.verdict(12.0, 14.0, 15.0, 5, own=True)[1] and "your item plus an average craft" in AP.verdict(12.0, 14.0, 13.0, 5, own=True)[1], "says what is in it")
check(AP.verdict(1.0, None, 3.0, 5)[0] == "gamble", "too swingy to bound: at best a gamble")
check(AP.verdict(4.0, 8.0, 3.0, 5)[0] == "no", "below the average")
check(AP.verdict(1.0, 2.0, 3.0, 2)[0] == "unknown", "2 sellers isn't a market price")
check(AP.verdict(1.0, 2.0, None, 0)[0] == "unknown", "nobody sells one")
check(AP.verdict(None, None, 3.0, 5)[0] == "unknown", "no route")
check("nobody sells" in AP.verdict(1.0, 2.0, None, 0)[1] and AP.verdict(1.0, 2.0, None, 0, listed=True) == ("unknown", "the finished ones for sale have no price that can be read"), "listed in a currency without a rate isn't nobody")
check([AP.finish_order({"verdict": (k, ""), "cost": 1, "sell": 1})[0] for k in ("worth", "gamble", "unknown", "no")] == [0, 1, 2, 3], "one way doesn't pay and the other is unknown: the item is unknown, not \"Not worth it\"")
check(AP.verdict(1.0, 2.0, 3.0, 5, unknown=["Omen of Light"])[0] == "unknown", "an unpriced part")
check(AP.verdict(5.0, 9.0, 3.0, 5, unknown=["Omen of Light"])[0] == "no", "below even the priced part: not worth it")
print(ok, "module checks passed")

# ======================================================================== the app: page, popup button, the work
import threading as _th
check("Appraise" in m.NAV_PAGES and m.NAV_PAGES["Appraise"] == "items" and "Appraise" in m.NAV_ICONS, "sidebar page")
check(isinstance(m.GD.Result.p, property) and "r.p," in inspect.getsource(m.App._ap_work), "GD.Result.p is a property")
check("_ap_start" in inspect.getsource(m.App._check_popup) and "_ap_hint" in inspect.getsource(m.App._check_popup),
      "the F6 popup has the hint and the Appraise button")
check("_ap_start" in inspect.getsource(m.App._build_check_tab), "Item check has an Appraise button")
h = a._ap_hint(info, helm)
check(h["level"] == "look", h)
check(a._ap_hint(info, helm + "Corrupted\n")["level"] == "no", "a corrupted copy: no")
check(a._ap_hint(info, helm + "Unidentified\n")["text"].startswith("Unidentified"), "an unidentified copy")
src_pop = inspect.getsource(m.App._check_popup)
check('hint["level"] in ("look", "maybe", "full", "")' in src_pop, "no Appraise button when there's nothing to build on")


class SyncThread:
    def __init__(self, target=None, args=(), daemon=None, **k): self.t, self.a = target, args
    def start(self): self.t(*self.a)


class FakeRes:
    def __init__(self, cost, bad, p=0.6):
        self.c, self.b, self.pp, self.cost_unknown = cost, bad, p, set()
        self.uses = {"Exalted Orb": 30}
        self.steps = {}
    def mean_cost(self): return self.c
    def pct_cost(self, q=0.9): return self.b
    @property
    def p(self): return self.pp                       # a property on GD.Result too
    def per_item(self, n): return self.uses.get(n, 0) / 3
    def kinds(self): return set(self.uses)


calls, queries = [], []
orig = (m.GD.best_routes, m.TR.TradeClient, m.TR.load_stats, m.threading.Thread, m.AX.fetch_leagues)
m.GD.best_routes = lambda goal, pool, cls, **k: (calls.append(k) or {"cheapest": FakeRes(1.0, 2.0)})
DEAR = [["+150 to maximum Life", "+44% to Fire Resistance", "90% increased Armour and Evasion",
         "+40% to Cold Resistance"]] * 12 + [["+150 to maximum Life", "+44% to Fire Resistance"]] * 8
STATE = {"as_is": 5, "sell": 4.0, "n": 20}


class FakeClient:
    def __init__(self, *x, **k): pass
    def patient(self, stop=None, room=0): c = FakeClient(); c.waits = True; return c
    def book(self, n):
        booked.append(n)
        if n > STATE.get("room", 99) and not getattr(self, "waits", False): raise TR.RateLimited("too many requests: try again in 8 minutes")
    def items(self, q, lg, n=20):
        queries.append(("items", q))
        return 30, [({"amount": 9, "currency": "divine"}, f"d{i}", [TR.mod_line({"description": l}) for l in DEAR[i]])
                    for i in range(STATE["n"])]
    def listings(self, q, lg, n=20):
        queries.append(("listings", q))
        if len([1 for k, _q in queries if k == "listings"]) > STATE.get("answers", 99): raise TR.RateLimited("too many requests: try again in 8 minutes")
        rar = q["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"]
        if rar == "magic":
            return STATE["as_is"], [({"amount": 50, "currency": "exalted"}, f"m{i}") for i in range(STATE["as_is"])]
        both = len(q["query"]["stats"][0]["filters"]) == 4                                          # the finish with two more stats
        return 12, [({"amount": STATE["both"] if both and "both" in STATE else STATE["sell"], "currency": STATE.get("coin", "divine")}, f"s{i}") for i in range(STATE.get("few", 6) if both else 6)]


booked = []
TEXTS = ["# to maximum Life", "#% to Fire Resistance", "#% increased Armour and Evasion", "#% to Cold Resistance",
         "#% to Lightning Resistance", "#% to Chaos Resistance", "# to Armour", "# to Evasion Rating"]
m.TR.TradeClient = FakeClient
m.TR.load_stats = lambda path, fetch=True: {"entries": [{"id": f"explicit.s{i}", "text": t, "type": "explicit"}
                                                        for i, t in enumerate(TEXTS)]}
m.threading.Thread = SyncThread
m.AX.fetch_leagues = lambda: []
a.after = lambda ms, f=None, *x: f(*x) if f else None
a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.004, "chaos orb": 0.02}))
a.vars["chaos_per_div"].set("50"); a.vars["ex_per_chaos"].set("5")
a._ap_start(helm)
out = a.ap_last
check(out and not out["error"] and len(out["finishes"]) == 2, (out or {}).get("error"))
check([f.family for f, n in out["counts"]][:2] in (["LocalArmourAndEvasion", "ColdResistance"],
                                                    ["ColdResistance", "LocalArmourAndEvasion"]), out["counts"])
fin = out["finishes"][0]
check(len(fin["add"]) == 2 and fin["sell"] == 4.0 and fin["sellers"] == 6, fin)
check(fin["verdict"][0] == "worth", ("sells 4 > bad run 2", fin["verdict"]))
check(abs(out["as_is"]["low"] - 0.2) < 1e-9 and out["as_is"]["sellers"] == 5, out["as_is"])
check(calls[0]["start_repeat"] is True and abs(calls[0]["base_price"] - 0.2) < 1e-9 and calls[0]["start"] is not None,
      ("a dead end buys another item like yours at its market price", calls[0]))
kinds = [k for k, q in queries]
check(kinds.count("items") == 1 and kinds.count("listings") == 3, ("1 reading + as-is + 2 finishes", kinds))
dear = next(q for k, q in queries if k == "items")
check(dear["sort"] == {"price": "desc"} and dear["query"]["type"] == "Gladiatorial Helm" and
      dear["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "rare", dear)
check(len(dear["query"]["stats"][0]["filters"]) == 2, "the reading searches your 2 stats")
# the first finish isn't worth it and the second one is: the big answer is the second one
costs = [FakeRes(9.0, 12.0), FakeRes(1.0, 2.0)]; was = m.GD.best_routes
m.GD.best_routes = lambda *x, **k: {"cheapest": costs.pop(0)}
a._ap_start(helm); m.GD.best_routes = was
check([f["verdict"][0] for f in a.ap_last["finishes"]] == ["worth", "no"], [f["verdict"] for f in a.ap_last["finishes"]])
# items like yours can't be priced: their value stays unknown, never 0
calls.clear(); queries.clear()
STATE["as_is"] = 1
a._ap_start(helm)
fin = a.ap_last["finishes"][0]
check(calls[0].get("start_repeat") in (None, False) and fin["unknown"] == ["your item"] and
      fin["verdict"][0] == "unknown", (calls[0], fin["verdict"]))
STATE["sell"] = 0.5
a._ap_start(helm)
check(a.ap_last["finishes"][0]["verdict"][0] == "no", ("sells below even the currency: not worth it",
                                                       a.ap_last["finishes"][0]["verdict"]))
STATE.update(as_is=5, sell=4.0, n=3)
a._ap_start(helm)
check(a.ap_last["error"].startswith("Unknown: only 3 rares") and not a.ap_last["finishes"], a.ap_last["error"])
STATE["n"] = 20
# a full rare: priced as it is, no market reading and no planner
full_txt = helm.replace("Rarity: Magic", "Rarity: Rare").replace("Gladiatorial Helm\n", "Doom Crown\nGladiatorial Helm\n")
fi = AX.analyze_item(full_txt, a.affixes, a.pool, a.extra)
calls.clear(); queries.clear()
orig_job = m.App._ap_job
m.App._ap_job = lambda self, info, text: dict(orig_job(self, info, text), room={"prefix": 0, "suffix": 0})
a._ap_start(full_txt)
m.App._ap_job = orig_job
check(not calls and [k for k, q in queries] == ["listings"] and a.ap_last["as_is"] and
      "no open slot" in a.ap_last["error"], (calls, [k for k, q in queries], a.ap_last["error"]))
# ...but not when the site can't search for one of its stats: what one without it costs isn't its price
fire_, TEXTS[1] = TEXTS[1], "# to something else"; queries.clear(); m.App._ap_job = lambda self, info, text: dict(orig_job(self, info, text), room={"prefix": 0, "suffix": 0})
a._ap_start(full_txt); m.App._ap_job = orig_job; TEXTS[1] = fire_
check(not queries and not a.ap_last["as_is"] and "can't search for" in a.ap_last["error"] and "Fire Resistance" in a.ap_last["error"], (len(queries), a.ap_last["as_is"], a.ap_last["error"]))
# the trade site allows 30 questions in ten minutes: without room for all of an appraisal nothing is asked, and what wasn't asked is never "nobody sells it" or "not worth it"
texts, plain = [], m.tk.Label
m.tk.Label = lambda *x, **k: (texts.append(str(k.get("text"))), plain(*x, **k))[1]
def appraise(**state): was = dict(STATE); STATE.update(state); queries.clear(); booked.clear(); texts.clear(); a._ap_start(helm); STATE.clear(); STATE.update(was); return a.ap_last, " | ".join(texts)
out, said = appraise(room=5); check(booked == [9] and not queries and "busy" in out["error"] and "Sell it as it is: unknown (not asked)" in said and "nobody" not in said, (booked, len(queries), out["error"], said))
out, said = appraise(as_is=0); check("unknown (nobody sells one like it)" in said, said)
out, said = appraise(answers=2, sell=4.0); check(len(out["finishes"]) == 1 and out["finishes"][0]["verdict"][0] == "worth" and "Only 1 of 2 ways to finish it was checked" in said and "busy" in said, said)
out, said = appraise(answers=2, sell=0.5); check(out["finishes"][0]["verdict"][0] == "unknown" and "the other one wasn't checked" in out["finishes"][0]["verdict"][1] and "Not worth it" not in said, (out["finishes"][0]["verdict"], said))
out, said = appraise(sell=0.5, both=60, few=2); check([f["verdict"][0] for f in out["finishes"]] == ["unknown", "no"] and "Unknown" in said.split("OTHER FINISH")[0] and "Not worth it" not in said.split("OTHER FINISH")[0], ("two sellers at 60: that one is unknown, and it comes first", said))
line = a._sc_market({"market": out})[0]; check(line.startswith("Unknown: only 2 sellers"), ("the scanner says so, too", line))
out, said = appraise(coin="some-new-orb"); check("unknown (no price that can be read)" in said and "nobody sells" not in said, ("six for sale in an orb without a rate", said))
turn_ = a.__dict__.get("_league_turn", 0); before_ = a.ap_last; real_book = FakeClient.book if hasattr(FakeClient, "book") else None
job0_ = a._ap_plan(AX.analyze_item(helm, a.affixes, a.pool, a.extra), helm)[1]; same_ = a._same_league(); a._league_turn = turn_ + 1; a.ap_busy = True; a._ap_work(job0_, dict(a._g_prices()), None, None, same_)
check(a.ap_last is before_ and not a.ap_busy and "another league" in a.ap_status.config.call_args_list[-1][1]["text"], ("he went to another league meanwhile: nothing of the one before is shown", a.ap_status.config.call_args_list[-1]))
done_ = []; STATE["room"] = 5; job_ = a._ap_plan(AX.analyze_item(helm, a.affixes, a.pool, a.extra), helm)[1]; queries.clear(); a._ap_work(job_, dict(a._g_prices()), done_.append, lambda t: None); STATE.pop("room")
check(len(done_) == 1 and not done_[0]["error"] and len(done_[0]["finishes"]) == 2, ("three in a row need 27 questions and 26 fit in ten minutes: the scanner's third one waits, it isn't refused", done_[0]["error"]))
out, said = appraise(answers=1); check(not out["finishes"] and "Sell it as it is: ≈" in said, said); m.tk.Label = plain
# a list stat at a low tier isn't built on; no prices loaded: nothing is asked
weak = helm.replace("(Tier: 1)", "(Tier: 6)")
queries.clear()
a.vars["orb_prices"].set("{}")
a._ap_start(helm)
check(not queries and "Load prices" in a.ap_status.config.call_args_list[-1][1]["text"], "needs prices first")
a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.004}))
# open in the Craft planner: your item, its stats and the finish
a._ap_start(helm)
a._ap_to_planner(a.ap_last, 0)
rows = json.loads(a.vars["g_targets"].get())
check(a.vars["g_start"].get() == "item" and a.vars["g_item_text"].get() == helm and len(rows) == 4 and
      a.vars["g_base"].get() == "Gladiatorial Helm" and {r["family"] for r in rows} >=
      {"IncreasedLife", "FireResistance"}, rows)
check([r["floor"] for r in rows] == [1, 1, 2, 2], "your stats at their tier, the extras T2 or better")
a._ap_start("")
check("No item on the clipboard" in a.ap_status.config.call_args_list[-1][1]["text"], "empty clipboard")
(m.GD.best_routes, m.TR.TradeClient, m.TR.load_stats, m.threading.Thread, m.AX.fetch_leagues) = orig
print(ok, "checks passed")
