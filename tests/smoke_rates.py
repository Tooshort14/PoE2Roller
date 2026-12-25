# Which prices a cost is worked out with, and that the app says when they are old (seen in the game 2026-12-22: 7 Chaos
# Orbs showed as 0.4 Divine from a saved 19 Chaos per Divine, while Ange gave 27). Run: python tests/smoke_rates.py
import json, os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "smoke_transaug.py")
exec(open(__file__, encoding="utf-8").read().split("def run(targets")[0])       # the stubs and the app
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


tmp = tempfile.mkdtemp()
m.DATA_DIR, m.CONFIG_FILE = tmp, os.path.join(tmp, "config.json")
a = m.App()
a.clog.enabled = False
last = lambda w: next((c[1]["text"] for c in reversed(w.config.call_args_list) if "text" in c[1]), "")
V, NOW, DAY = a.vars, time.time(), 86400
cost = {"mean": 270.0, "median": 187, "p90": 620, "floor": None, "hits": 600, "capped": 0}

# a new player never loaded prices: the numbers the app came with are used, and called old
check(a._price_note() == "old prices" and "(old prices)" in a.chaos_money(270), a.chaos_money(270))
# Load prices, Get live prices and the Custom route's button all end up here
a._prices_in("L1", {"chaos orb": 0.04, "divine orb": 1.0, "exalted orb": 0.004, "perfect chaos orb": 0.3})
check((V["chaos_per_div"].get(), V["ex_per_chaos"].get(), V["league"].get()) == ("25.00", "10.00", "L1"),
      (V["chaos_per_div"].get(), V["ex_per_chaos"].get(), V["league"].get()))
check(a._price_note() == "" and a.chaos_money(270) == "10.8 Divine  ·  2,700 Exalted", (a._price_note(), a.chaos_money(270)))
check(a._rates() == (25.0, 10.0), a._rates())
# and the costs on the pages follow at once
a.targets = [m.AX.Target(a.affixes.family("Bows", "Suffix", "LocalIncreasedAttackSpeed"), ("T1",))]
seen = []
a.refresh_cost = lambda *k: seen.append(k)
a._prices_in("L1", {"chaos orb": 0.05, "divine orb": 1.0, "exalted orb": 0.005})
check(seen == [()], ("new prices: new costs", seen))
del a.refresh_cost

# the Prices page and price checks fetch into the price book: when that is newer, the costs use it too
a.book.prices, a.book.cpd, a.book.epc, a.book.league = {"chaos orb": 1 / 27, "divine orb": 1.0, "omen of light": 3.0}, 27.0, 33.0, "L1"
a.book.when = NOW - 3600
V["prices_when"].set(str(NOW - 5 * DAY)); V["orb_prices"].set(json.dumps({"perfect chaos orb": 0.3, "chaos orb": 0.05}))
V["chaos_per_div"].set("19.16"); V["ex_per_chaos"].set("20")
check("prices 5 days old" in a.chaos_money(270), a.chaos_money(270))
a._sync_prices()
check(a._rates() == (27.0, 33.0) and "10.0 Divine" in a.chaos_money(270) and a._price_note() == "", (a._rates(), a.chaos_money(270)))
kept = json.loads(V["orb_prices"].get())
check(abs(kept["chaos orb"] - 1 / 27) < 1e-9 and kept["omen of light"] == 3.0 and kept["perfect chaos orb"] == 0.3, kept)
check(abs(float(V["prices_when"].get()) - a.book.when) < 1, "as old as they are, not as new as the copying")
# an older book changes nothing, and never wins over newer prices
a.book.when, a.book.cpd = NOW - 9 * DAY, 11.0
V["prices_when"].set(str(NOW - 60))
a._sync_prices()
check(a._rates() == (27.0, 33.0), a._rates())
# the window's loop does the copying, whichever page fetched
a.book.when, a.book.cpd = NOW, 28.0
a.after = lambda *x: None
a._poll()
check(a._rates()[0] == 28.0, a._rates())
# a rate typed in by hand is as new as the typing. The other prices aren't: only what is typed gets the new time
V["prices_when"].set(str(NOW - 5 * DAY))
w = m.StatPicker(a)
w._price_typed("chaos_per_div")
check(a._price_note() == "prices 5 days old", "a key that changed nothing (Tab, an arrow) makes no price new")
V["chaos_per_div"].set("30"); w._price_typed("chaos_per_div")
check(a._rates()[0] == 30.0 and a._price_note() == "prices 5 days old", ("Exalted per Chaos is still the old one", a._price_note()))
V["ex_per_chaos"].set("9"); w._price_typed("ex_per_chaos")
check(a._price_note() == "" and a.chaos_money(270) == "9.0 Divine  ·  2,430 Exalted", (a._price_note(), a.chaos_money(270)))
V["est_chaos_tier"].set("Perfect")
check("prices 5 days old" in a.chaos_money(270), ("the price of a Perfect Chaos Orb wasn't typed", a.chaos_money(270)))
V["est_chaos_tier"].set("Orb")
# it stays until the player asks for live prices, whatever a price check fetches meanwhile
a.book.when, a.book.cpd, a.book.epc = NOW, 27.0, 33.0
a._sync_prices()
check(a._rates() == (30.0, 9.0) and json.loads(V["orb_prices"].get())["omen of light"] == 3.0, a._rates())
a.book.when = NOW + 5
V["ex_per_chaos"].set(""); w._price_typed("ex_per_chaos")
a._sync_prices()
check(a._rates() == (30.0, 33.0), ("an emptied field takes the live rate again", a._rates()))
a._prices_in("L1", {"chaos orb": 0.04, "divine orb": 1.0, "exalted orb": 0.004, "perfect chaos orb": 0.3})
check(a._rates() == (25.0, 10.0) and V["price_times"].get() == "{}", ("Load prices replaces it", a._rates()))
# an orb the price book doesn't fetch (Forgemarks) keeps the age it has
V["orb_prices"].set(json.dumps({"greater forgemark of the eel": 0.5, "chaos orb": 0.05})); V["prices_when"].set(str(NOW - 20 * DAY))
a.book.when = NOW
a._sync_prices()
check(a._price_note("chaos orb") == "" and a._price_note("Greater Forgemark of the Eel") == "prices 20 days old",
      (a._price_note("chaos orb"), a._price_note("Greater Forgemark of the Eel")))
a.book.when = NOW + 1
a._sync_prices()
check(a._price_note("Greater Forgemark of the Eel") == "prices 20 days old", "a second fetch doesn't make it newer")

# the first start after the update: nobody knows how old the saved prices are. Old ones from the book never replace them
def first(saved, orbs, age, league="L1", manual=False, book_league="L1"):
    V["prices_when"].set(""); V["price_times"].set("{}"); V["orb_prices"].set(json.dumps(orbs)); V["chaos_per_div"].set(saved)
    V["league"].set(league); V["league_manual"].set(manual)
    a.book.when, a.book.cpd, a.book.league = NOW - age, 19.0, book_league
    a._sync_prices()
    return a._rates()[0]


check(first("27", {"chaos orb": 0.037}, 21 * DAY) == 27.0 and a._price_note() == "old prices", (a._rates(), a._price_note()))
check(first("27", {"chaos orb": 0.037}, 3600) == 19.0 and a._price_note() == "", "today's do")
V["ex_per_chaos"].set(m.DEFAULTS["ex_per_chaos"])
check(first("11.9", {}, 21 * DAY) == 19.0 and "21 days" in a._price_note(), "a new player has none of his own")
check(first("27", {"chaos orb": 0.037}, 3600, "Standard", True, "New League") == 27.0, "prices of another league than the chosen one")
check(first("27", {"chaos orb": 0.037}, 3600, "Old League", False, "New League") == 19.0 and V["league"].get() == "New League",
      "without a choice it is the newest league")
check(V["prices_league"].get() == "New League", V["prices_league"].get()); V["league_manual"].set(False); V["league"].set("L1"); V["prices_league"].set("L1")

# many people write a decimal comma: "27,5" was read as 275, so every cost was ten times too low
for text, want in (("27,5", 27.5), ("27.5", 27.5), ("1,234", 1234.0), ("1,234.5", 1234.5), ("1.234,5", 1234.5), (" 12 ", 12.0),
                   ("12,25", 12.25), ("0,04", 0.04), (30, 30.0), ("1,234,567", 1234567.0)):
    check(m.AX.number(text) == want, (text, m.AX.number(text)))
for text in ("", "abc", "nan", "inf", "1,2,3", None):
    try:
        m.AX.number(text)
    except ValueError:
        continue
    check(False, ("not a number", text))
V["prices_when"].set(str(NOW)); V["price_times"].set("{}")
V["chaos_per_div"].set("27,5"); V["ex_per_chaos"].set("10")
check(a.chaos_money(270).startswith("9.8 Divine"), a.chaos_money(270))
check(a._rates() == (27.5, 10.0) and abs(a._g_ex_to_div(275) - 1) < 1e-9 and w._rates() == (27.5, 10.0), a._rates())
# Transmute & Augment and a goal that is too rare for an average say it as well
V["prices_when"].set(str(NOW - 2 * DAY))
V["orb_prices"].set(json.dumps({"orb of transmutation": 0.001, "orb of augmentation": 0.002}))
txt = a.ta_cost_text({"p": 0.1, "augs": 0.5, "weighted": True})
check("Divine" in txt and "prices 2 days old" in txt, txt)
check("prices 2 days old" in a.chaos_more_than(400000) and "Divine" in a.chaos_more_than(400000), a.chaos_more_than(400000))
V["prices_league"].set("Old League"); was = V["league"].get(); V["league"].set("New League")
check(a._price_note() == "prices from Old League" and "The costs use prices from Old League" in a._old_prices(), ("another league's prices, however fresh", a._price_note())); V["prices_league"].set("New League"); check("days old" in a._price_note(), a._price_note()); V["prices_league"].set(""); V["league"].set(was)
V["prices_when"].set("rubbish")
check(a._price_note() == "old prices", "a broken setting is no reason to trust them")
# the pages with a Load prices button say it under their result
V["prices_when"].set(str(NOW - 2 * DAY))
from types import SimpleNamespace as NS
a._pl_seq = 1
V["chaos_per_div"].set("25"); V["orb_prices"].set("{}")
a._pl_show(1, [{"kind": "Chaos", "tier": "Orb"}], {"uses": [3.0], "hits_after": [0.5], "p": 0.5, "trials": 100})
check("prices 2 days old: press Get live prices" in last(a.pl_note), last(a.pl_note))
a._g_seq, a._g_show_routes, a._pb_store_planner = 1, lambda *x: None, lambda R: None
a._g_found(1, {"cheapest": NS(cost_unknown=set(), mean_cost=lambda: 1.0, kinds=lambda: set())})
check("prices 2 days old: press Load prices" in last(a.g_status), last(a.g_status))
V["prices_when"].set(str(NOW))
a._g_found(1, {"cheapest": NS(cost_unknown=set(), mean_cost=lambda: 1.0, kinds=lambda: set())})
check("old" not in last(a.g_status) and last(a.g_status).startswith("Done."), last(a.g_status))

# a price nobody has is unknown, never free (owner's rule): the Craft planner counted a white base that isn't on the trade
# site as 0 and showed the rest as the whole cost
class Now:
    def __init__(s, target=None, args=(), daemon=None): s.t, s.a = target, args
    def start(s): s.t(*s.a)


def route(cost, unknown=()):
    return NS(cost_unknown=set(unknown), mean_cost=lambda: cost, pct_cost=lambda q=0.9: cost * 2, uses={}, per_item=lambda n: 1.0,
              steps={}, kinds=lambda: set())


GD, shown = m.GD, {}
a.guide_set("Bows", [(a.affixes.family("Bows", "Suffix", "LocalIncreasedAttackSpeed"), 1, "Must have")], "Fanatic Bow", "", 1)
V["g_start"].set("white"); V["g_part"].set(False); V["orb_prices"].set(json.dumps({"chaos orb": 0.04, "sovereign iron": 0.1}))
_find, _ess, _thread, _bases = GD.best_routes, GD.essence_routes, m.threading.Thread, a._g_trade_bases
GD.essence_routes, GD.loosen_tip = lambda *x, **k: [], lambda *x, **k: ""
a.after = lambda ms, fn=None, *x: fn() if fn and ms == 0 else None
m.threading.Thread, m.low_priority_thread = Now, lambda: None
GD.best_routes = lambda *x, **k: (shown.update(k), {"cheapest": route(12.4), "part": None, "essence": []})[1]
for found, free in (((None, None, "Couldn't check base prices on the trade site."), True),
                    ((None, None, "No white Fanatic Bow (item level 60+) listed: its price is unknown."), True),
                    ((50.0, None, ""), False)):
    V["g_base_price"].set(""); V["g_base_auto"].set("")
    a._g_trade_bases, a._g_alt_base = lambda *x, **k: found, None
    a.g_find_btn = m.ttk.Button(); a._g_find()
    check(bool(a.g_routes.get("base_unknown")) == free, (found, a.g_routes.get("base_unknown"), last(a.g_status)))
    txt = a._g_cost(a.g_routes["cheapest"])
    check(txt == ("At least 12.4 div" if free else "≈ 12.4 div"), (found, txt))
    check(("the least it takes" in last(a.g_status)) == free and "free" not in last(a.g_status), last(a.g_status))
# another base was priced before: its price doesn't stay in the box, and never his own one goes
a._g_trade_bases = lambda *x, **k: (90.0, None, ""); V["g_base_price"].set(""); a._g_find(); check((V["g_base_price"].get(), V["g_base_auto"].get()) == ("90", "90"), V["g_base_price"].get())
a._g_trade_bases = lambda *x, **k: (None, None, "Trade site busy: what a white Fanatic Bow costs is unknown."); a._g_find(); check((V["g_base_price"].get(), V["g_base_auto"].get()) == ("", "") and a.g_routes["base_unknown"], ("the last base's price", V["g_base_price"].get()))
V["g_base_price"].set("7"); a._g_find(); check(V["g_base_price"].get() == "7" and not a.g_routes["base_unknown"], "a price he typed is his")
said_, plain_ = [], m.tk.Label
m.tk.Label = lambda *x, **k: (said_.append(str(k.get("text"))), plain_(*x, **k))[1]
_guide, _list = GD.guide, GD.shopping_list
GD.shopping_list = lambda res: []
GD.guide = lambda *x, **k: [{"id": "a", "n": 1, "title": "Step", "lines": [], "uses": {GD.BASE: 20.0, "Chaos Orb": 10.0}}, {"id": "b", "n": 2, "title": "Step", "lines": [], "uses": {GD.BASE: 20.0}}, {"id": "c", "n": 3, "title": "Step", "lines": [], "uses": {"Omen of Light": 1.0, "Chaos Orb": 10.0}},
                            {"id": "d", "n": 4, "title": "Step", "lines": [], "uses": {"Chaos Orb": 10.0}}]
def steps(**k): said_.clear(); a.g_routes = dict({"cheapest": route(12.4), "base": "Fanatic Bow", "ilvl": 80, "base_unknown": False, "base_div": 0.02}, **k); a._g_show_steps(a.g_routes["cheapest"]); return [x for x in said_ if x.startswith("≈ ") and "\n" in x]
got = steps(base_unknown=True, base_div=0.0); check([x.split("\n")[-1] for x in got] == ["at least " + a._g_money(.4)[2:], "no price", "at least " + a._g_money(.4)[2:], a._g_money(.4)], ("what each step costs, with a base and an omen without a price", got))
got = steps(); check([x.split("\n")[-1] for x in got] == [a._g_money(.8), a._g_money(.4), "at least " + a._g_money(.4)[2:], a._g_money(.4)], ("the price the routes were worked out with, not what stands in the box", got))
part_, low_ = route(5.0), route(6.0); more = {"part": part_, "part_div": 0.05, "part_label": "T1 speed", "lowil": low_, "lowil_info": (60, 0.01 / a._g_ex_to_div(1), [])}
def base_of(res, **k): return a._g_base_div(dict(a.g_routes, **more, **k), res)
steps(); check([round(base_of(x), 6) for x in (a.g_routes["cheapest"], part_, low_)] == [0.02, 0.05, 0.01] and base_of(a.g_routes["cheapest"], base_unknown=True) is None and base_of(part_, base_unknown=True) == 0.05, "every route with the price of its own kind of base")
helper = NS(app=a, _tell=lambda *x, **k: None, _show=lambda *x, **k: None)
for more_, res_, spent, gap in (({}, "cheapest", 0.02, False), (more, "part", 0.05, False), ({"base_unknown": True}, "cheapest", 0.0, True), ({"own": True}, "cheapest", 0.0, False)):
    a.g_routes = dict({"cheapest": route(12.4), "base": "Fanatic Bow", "ilvl": 80, "base_unknown": False, "base_div": 0.02}, **more_); a.g_routes[res_].policy = None
    m.GuideHelper.set_route(helper, a.g_routes[res_]); check(abs(helper.luck.spent - spent) < 1e-9 and bool(helper.luck.unknown) == gap, ("the luck card begins with what this base cost, and a base without a price is said", res_, more_.keys(), helper.luck.spent, helper.luck.unknown))
m.tk.Label, GD.guide, GD.shopping_list = plain_, _guide, _list
GD.best_routes, GD.essence_routes, m.threading.Thread, a._g_trade_bases = _find, _ess, _thread, _bases
a.g_routes = {"cheapest": route(3.0, ["Omen of Light"])}
check(a._g_cost(a.g_routes["cheapest"]) == "At least 3.0 div", a._g_cost(a.g_routes["cheapest"]))
a._g_seq = 1
a._g_found(1, {"cheapest": route(3.0, ["Omen of Light"])})
check("No price for: Omen of Light" in last(a.g_status) and "free" not in last(a.g_status), last(a.g_status))
a.g_routes = R = {"cheapest": route(3.0), "part": route(5.0), "part_label": "T1 speed", "base_unknown": True}
a._g_found(1, R)
check("crafting from it: ≈ 5.0 div; rolling it yourself: At least 3.0 div. Which is cheaper depends" in last(a.g_status),
      last(a.g_status))
R["base_unknown"] = False
a._g_found(1, R)
check("Rolling it yourself is cheaper." in last(a.g_status) and "At least" not in last(a.g_status), last(a.g_status))

# no route because the only essence that gives a stat has no price (1.0.1's two, on the day they came out): it says that, and not
# that the stats don't fit together
base_ = next(iter(a.pool.data["Wands"]))
fam_ = next(f for f in a.affixes.families("Wands", True) if "inflict Corrupted Blood" in f.label())
a._g_ess = GD.load_essences()
a.guide_set("Wands", [(fam_, 1, "Must have")], base_, "", 1)
GD.best_routes = lambda *x, **k: {"cheapest": None, "hard": []}
GD.essence_routes, m.threading.Thread, a._g_trade_bases = lambda *x, **k: [], Now, lambda *x, **k: (50.0, None, "")
for prices, said in (({"chaos orb": 0.04, "sovereign iron": 0.1}, "Essence of the Sanguar, and that has no price yet"),
                     ({"chaos orb": 0.04, "sovereign iron": 0.1, "essence of the sanguar": 5.0}, "may not fit together")):
    V["orb_prices"].set(json.dumps(prices)); V["g_base_price"].set("1")
    a.g_find_btn = m.ttk.Button(); a._g_find()
    check(said in last(a.g_status), (said, last(a.g_status)))
GD.best_routes, GD.essence_routes, m.threading.Thread, a._g_trade_bases = _find, _ess, _thread, _bases

# the Custom route: a step without a price made the route look cheap, "Worth it" and even "Cheapest"
V["prices_when"].set(str(NOW)); V["chaos_per_div"].set("25"); V["ex_per_chaos"].set("10"); V["pl_base_price"].set("0")
V["orb_prices"].set(json.dumps({"chaos orb": 0.04}))
CHAOS, EXALT = {"kind": "Chaos", "tier": "Orb"}, {"kind": "Exalted", "tier": "Perfect"}
sim = {"uses": [5.0, 1.0], "hits_after": [0.2, 0.5], "p": 0.5, "trials": 100}
for sell, words, never in (("100", "can't tell whether it's worth it", "Worth it: "), ("2", "Not worth it: sells for 2.0", "unknown"),
                           ("", "At least", "worth it")):
    V["pl_sell_price"].set(sell)
    a._pl_show(1, [CHAOS, EXALT], sim)
    said = last(a.pl_sum)
    check(words.lower() in said.lower() and "at least" in said and never not in said, (sell, said))
a._pl_show(1, [CHAOS], {"uses": [5.0], "hits_after": [0.5], "p": 0.5, "trials": 100})
check("At least" not in last(a.pl_sum), last(a.pl_sum))
rows = [("cheap but a price is missing", [EXALT], {"p": 0.5, "finished_div": 0.1, "missing": {"perfect exalted orb"}}),
        ("all prices known", [CHAOS], {"p": 0.5, "finished_div": 0.4, "missing": set()})]
a.pl_best_tree = W(); a.pl_best_tree.get_children.return_value = ("i1",)
a._pl_best_show(rows)
put = [c[1]["values"] for c in a.pl_best_tree.insert.call_args_list]
check([p[0] for p in put] == ["all prices known", "cheap but a price is missing"] and put[1][2].startswith("at least "), put)
check("Cheapest: all prices known" in last(a.pl_best_lbl), last(a.pl_best_lbl))
a._pl_best_show(rows[:1])
check("Cheapest" not in last(a.pl_best_lbl) and "price" in last(a.pl_best_lbl), last(a.pl_best_lbl))

# the Vaal page, the Craft odds window and "Best next orb" say how old their prices are, too
V["prices_when"].set(str(NOW - 3 * DAY)); V["price_times"].set("{}")
V["orb_prices"].set(json.dumps({"vaal orb": 0.01, "exalted orb": 0.004, "chaos orb": 0.04}))
V["vaal_cls"].set("Rings"); V["vaal_base"].set("Any base"); V["vaal_unique"].set("Not a unique")
a.vaal_targets = [a.vaal.enchant_chances("Rings", None, False, None, False)[0][0]]
a._vaal_refresh()
check("Divine" in last(a.vl_sum) or "Ex" in last(a.vl_sum), last(a.vl_sum))
check("prices 3 days old" in last(a.vl_sum), last(a.vl_sum))
written, real_label = [], m.tk.Label


class Noted(real_label):
    def __init__(self, *x, **k):
        super().__init__(*x, **k)
        written.append(str(k.get("text", "")))


m.tk.Label = Noted
import poe2_overlay as OV
a.icons = OV.IconCache(tempfile.mkdtemp(), lambda url: (_ for _ in ()).throw(OSError("offline")))
RING = ("Item Class: Rings\nRarity: Rare\nDoom Coil\nSapphire Ring\n--------\nItem Level: 82\n--------\n"
        '{ Prefix Modifier "Stout" (Tier: 5) — Life }\n+75(60-79) to maximum Life\n')
a.targets = [m.AX.Target(a.affixes.family("Rings", "Suffix", "FireResistance"), ("T1", "T2"))]
V["item_class"].set("Rings")
a.open_odds(RING)
check(any("prices 3 days old" in t for t in written), [t for t in written if "ost" in t or "rice" in t])
del written[:]
V["prices_when"].set(str(NOW))
a.open_odds(RING)
check(not any("Costs: " in t for t in written), [t for t in written if "Costs: " in t])
m.tk.Label = real_label

# "0,125" is an eighth, not 125; "1,250" stays a thousand
for typed, value in (("0,125", 0.125), ("0,333", 0.333), ("-0,500", -0.5), ("1,250", 1250.0), ("1,250,000", 1250000.0), ("12,5", 12.5),
                     ("0,5", 0.5), ("0.125", 0.125), ("00,125", 0.125)):
    check(m.AX.number(typed) == value, (typed, m.AX.number(typed), value))

# the box "Chaos per Divine" is empty: the pages use the rate the app knows, a typed price is never free
V["prices_when"].set(str(NOW)); V["price_times"].set("{}"); V["orb_prices"].set(json.dumps({"exalted orb": 0.004}))
a.book.cpd, a.book.epc = 27.0, 10.0
V["chaos_per_div"].set("")
ess = {"kind": "Essence", "tier": "Orb", "price": "40,5"}
assert "Essence" in m.TL.TYPED_PRICE_STEPS
check(abs(a._pl_price_div(ess)[0] - 40.5 / 27) < 1e-9 and not a._pl_price_div(ess)[1], ("a typed price with a comma", a._pl_price_div(ess)))
V["pl_base_price"].set("540"); V["pl_sell_price"].set("")
a._pl_show(1, [EXALT | {"tier": "Orb"}], {"uses": [1.0], "hits_after": [0.5], "p": 0.5, "trials": 100})
check("20.00" in last(a.pl_sum), ("540 Chaos for the base is 20 Divine", last(a.pl_sum)))
V["chaos_per_div"].set("25"); V["pl_base_price"].set("0")
check(a._pl_price_div({"kind": "Essence", "tier": "Orb", "price": "x"})[1], "a price nobody can read is missing")

# one name for two things, "Exalted Orb + Omen of ...": the older price counts
V["price_times"].set(json.dumps({"omen of sinistral exaltation": NOW - 20 * DAY}))
check(a._price_note("Exalted Orb + Omen of Sinistral Exaltation") == "prices 20 days old", a._price_note("Exalted Orb + Omen of Sinistral Exaltation"))
check(a._price_note("Exalted Orb") == "", a._price_note("Exalted Orb"))
# Build crafter: an old price of something the routes use is said, one of something else isn't
for uses, words in (({"Omen of Sinistral Exaltation": 1.0, "Exalted Orb": 3.0}, "20 days old"), ({"Exalted Orb": 3.0}, "")):
    a._pb_used = set(); a._pb_stop = False
    a._pb_store_price("x", {"uses": uses})
    a._pb_price_done()
    said = last(a.pb_price_lbl)
    check((words in said) if words else "days old" not in said, (uses, said))
V["price_times"].set("{}")

# rates typed in a version that kept no times, live prices never fetched: an old price file doesn't replace them
OLD = {"chaos orb": 0.05, "divine orb": 1.0, "exalted orb": 0.0025}
def first_start(cpd, epc, days):
    V["prices_when"].set(""); V["price_times"].set("{}"); V["orb_prices"].set("")
    V["chaos_per_div"].set(cpd); V["ex_per_chaos"].set(epc); V["league_manual"].set(False)
    a.book.cpd, a.book.epc, a.book.prices, a.book.when = 19.0, 20.0, dict(OLD), NOW - days * DAY
    a._sync_prices()
    return str(V["chaos_per_div"].get()), str(V["ex_per_chaos"].get())
check(first_start("27", "33", 21) == ("27", "33"), "his rates stay")
base_cpd, base_epc = m.DEFAULTS["chaos_per_div"], m.DEFAULTS["ex_per_chaos"]
check(first_start(base_cpd, base_epc, 21) == ("19.00", "20.00"), "the ones the app came with are replaced")
check(first_start("27", "33", 0) == ("19.00", "20.00"), "and prices of today replace both")
print(count, "checks passed")
