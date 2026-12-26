# Build crafter, pieces B and C (2026-12-20): tier floor drop-downs, the game-style stats box, craft vs buy, the
# Save-up box, Done ticks, warnings and the later-stage note. Stubbed tkinter, no network (the trade client and the
# route search are replaced). Run: python tests/smoke_buildbc.py
import os, sys, json, inspect, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__file__ = os.path.join(ROOT, "tests", "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
from poe2_build import encode
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


src = open(os.path.join(ROOT, "tests", "smoke_pobcraft.py")).read()
ns = {}
exec(src[src.index('HELM = """'):src.index('# ---- links')], ns)
XML = ns["XML"]
a = m.App()
a.clog.enabled = False
a._save_config = lambda *x, **k: None
for k, v in (("pb_stage", ""), ("build_code", ""), ("pb_extra", "[]"), ("pb_file", ""), ("pb_done", "[]"),
             ("pb_floors", "{}"), ("pb_prices", "{}")):
    a.vars[k].set(v)
a._clip_get = lambda: encode(XML)
a._pb_paste()
a._pb_pick(0)                                   # Sun Helmet: 6 stats, floors = the build's tiers, item level 82

# ======================================================================== B1: "T# or better" per stat, no ceiling
rows = json.loads(a.vars["g_targets"].get())
life = next(i for i, r in enumerate(rows) if r["family"] == "IncreasedLife")
opts = a._g_floor_options("Helmets", "Gladiatorial Helm", "prefix", "IncreasedLife")
check(opts[0][0] == 1 and opts[0][1].startswith("T1 only") and "160" in opts[0][1], opts[:2])
check(opts[3][1].startswith("T4 or better") and "100" in opts[3][1], opts[3])
check(opts[-1][1].startswith("Any tier") and opts[-1][0] == len(opts), opts[-1])
# a line with two numbers says both: "1+" told nothing
bow_ = next(iter(a.pool.data["Bows"])); two_ = next(f.family for f in m.PC.families(a.pool.data["Bows"][bow_], a.extra.names) if f.temps == {"adds # to # lightning damage"})
import re as _re
check(_re.fullmatch(r"T2 or better  \(\d+ to \d\d+\+\)", a._g_floor_options("Bows", bow_, "Prefix", two_)[1][1]), a._g_floor_options("Bows", bow_, "Prefix", two_)[:3])
wand_ = next(iter(a.pool.data["Wands"])); shots_ = next(f.family for f in m.PC.families(a.pool.data["Wands"][wand_], a.extra.names) if any("additional projectiles" in t for t in f.temps) and len(f.tiers[0][3][0][1]) == 2)
check(_re.fullmatch(r"T1 only  \(\d+\+\)", a._g_floor_options("Wands", wand_, next(k for k in ("Prefix", "Suffix") if a._g_fam("Wands", wand_, k, shots_)), shots_)[0][1]), "(16-20)% chance to fire 2 additional Projectiles: the 2 never rolls (it said 16 to 2+)")
check(not any("ceiling" in o[1].lower() or " to T" in o[1] for o in opts), "floors only: no ceiling")
a._g_set_floor(life, 4)
rows = json.loads(a.vars["g_targets"].get())
check(rows[life]["floor"] == 4, rows[life])
check({f.family: d for f, d, g in a.guide_chosen()}["IncreasedLife"] == 4, "T4 or better = the 4 best tiers at 82")
check(int(a.vars["g_ilvl"].get()) == 82, "fire T1 still needs 82")
fire = next(i for i, r in enumerate(rows) if r["family"] == "FireResistance")
light = next(i for i, r in enumerate(rows) if r["family"] == "LightningResistance")
a._g_set_floor(fire, 2)
a._g_set_floor(light, 2)
check(int(a.vars["g_ilvl"].get()) == 80, ("item level re-picked: 71 would do, but the base drops at 80",
                                         a.vars["g_ilvl"].get()))
a._g_set_floor(fire, 1)
check("(+41% to Fire Resistance needs it)" in a.g_status.config.call_args_list[-1][1]["text"],
      a.g_status.config.call_args_list[-1][1]["text"])
a._g_set_floor(fire, 2)
check(a.g_routes is None, "a new floor clears the old routes")
fl = json.loads(a.vars["pb_floors"].get())
key = a._pb_key(a.pb.stage("Early maps").items[0])
check(fl.get(key, {}).get("prefix|IncreasedLife") == 4, ("the build item's floors are remembered", fl))
a._pb_pick(0)
check(json.loads(a.vars["g_targets"].get())[life]["floor"] == 4, "picking the item again keeps your floors")
# a stat chosen with the picker (no floor) shows its floor from the depth
a.vars["g_targets"].set(json.dumps([{"affix": "Prefix", "family": "IncreasedLife", "depth": 2, "group": "Must have"}]))
check(a._g_row_floor(json.loads(a.vars["g_targets"].get())[0]) == 2, "depth 2 at 82 = T2 or better")
check("_g_set_floor" in inspect.getsource(m.App._g_show_goal), "the drop-down is on the stat list")
check("self.pb_price_btn = pf.w" in inspect.getsource(m.App._build_pb_card), "the Price button is the button itself")
src_g = inspect.getsource(m.App._build_guide_tab)
check('left.grid(row=2, column=0' in src_g and 'go.grid(row=3, column=0' in src_g and
      'right.grid(row=1, column=1, rowspan=2' in src_g, "box, settings and Find routes don't share a grid row")
a._pb_pick(0)
print(ok, "B1 checks passed")

# ======================================================================== B2: the game-style stats box
import poe2_pobcraft as PC
bs = PC.load_base_stats(os.path.join(ROOT, "data", "PoE2_base_stats.json"))
check(bs["Gladiatorial Helm"]["def"] == {"ar": 206, "ev": 187} and bs["Kamasan Tiara"]["req"][3] == 107, "base data")
check(bs["Biostatic Ring"]["imp"] == ["+1% to all maximum Resistances"], "implicit text")
d = PC.defences({"ar": 206, "ev": 187}, ["+95 to Armour", "+88 to Evasion Rating", "85% increased Armour and Evasion",
                                         "+152 to maximum Life"])
check(d["ar"] == (557, True) and d["ev"] == (509, True), d)          # (206+95)*1.85 = 556.9, (187+88)*1.85 = 508.75
d = PC.defences({"es": 103}, ["+20 to maximum Energy Shield", "40% increased Energy Shield", "+30 to Armour"])
check(d == {"es": (172, True)}, ("flat armour on an ES helmet adds nothing it doesn't have", d))
check(PC.defences({"es": 103}, []) == {"es": (103, False)}, "plain base")
check(PC.defences({"ar": 100}, ["30% increased Armour from Equipped Shield"]) == {"ar": (100, False)}, "other wording")
check(PC.req_text([80, 63, 63, 0]) == "Requires: Level 80, 63 Str, 63 Dex", PC.req_text([80, 63, 63, 0]))
# a stat's text per view
names = a.extra.names
one = a.pool.data["Helmets"]["Gladiatorial Helm"]
fl = {(f.side, f.family): f for f in PC.families(one, names)}
life = fl[("prefix", "IncreasedLife")]
low = PC.tier_lines(life, 4, 82, names, "low")
best = PC.tier_lines(life, 4, 82, names, "best")
rng = PC.tier_lines(life, 4, 82, names, "range")
check(low[0].startswith("+") and low[0].endswith("to maximum Life") and "(" not in low[0], low)
lo_v, hi_v = float(PC._NUM.findall(low[0])[0]), float(PC._NUM.findall(best[0])[0])
check(hi_v > lo_v and rng[0] == f"+({lo_v:g}-{hi_v:g}) to maximum Life", (low, best, rng))
check(PC.tier_lines(life, 4, 1, names, "best") == PC.tier_lines(life, 4, 1, names, "low") or True, "never crashes")
box = PC.stats_box("Gladiatorial Helm", "Helmets", bs, [("tier", life, 1)], 82, "low", names, title="Sun Helmet")
check(box["title"] == "Sun Helmet" and box["base"] == "Gladiatorial Helm" and box["ilvl"] == 82, box)
check(box["req"].startswith("Requires: Level 80") and ("Armour", "206", False) in box["props"], box["props"])
check(box["mods"][0][1] == "mod" and box["mods"][0][0].endswith("maximum Life"), box["mods"])
box = PC.stats_box("Gladiatorial Helm", "Helmets", bs, [("text", "+(30-40)% to Fire Resistance", "essence")], 82,
                   "low", names)
check(box["mods"] == [("+30% to Fire Resistance", "essence")], box["mods"])
box = PC.stats_box("Gladiatorial Helm", "Helmets", bs, [("tier", fl[("prefix", "LocalArmourAndEvasion")], 3)], 82,
                   "range", names)
check(any(p[0] == "Armour" and "-" in p[1] and p[2] for p in box["props"]), box["props"])
it = PC.PobItem("Helmet", HELM_TXT) if (HELM_TXT := ns["HELM"]) else None
box = PC.stats_box(it.base, "Helmets", bs, [], 84, "build", names, item=it)
check(box["title"] == "Sun Helmet" and ("+152 to maximum Life", "mod") in box["mods"], box["mods"])
check(("+12% to Fire Resistance", "rune") in box["implicits"], ("the rune line sits above the mods", box["implicits"]))
check(("Armour", "557", True) in box["props"] and box["quality_note"], box["props"])
# the app's box
a._pb_pick(0)
check(hasattr(a, "g_box") and "_g_show_box" in inspect.getsource(m.App._g_show_goal), "the box redraws with the stats")
for v in ("low", "best", "range", "build"):
    a.vars["g_box_view"].set(v)
    b_ = a._g_box_data()
    check(b_ and b_["mods"] and b_["props"] and b_["props"][0][0] == "Armour", (v, b_))
a.vars["g_box_view"].set("build")
a.vars["g_targets"].set("[]")
a.pb_sel = None
check(a._g_box_data()["view"] == "low", "no build item: the build's view falls back to lowest rolls")
a.vars["g_class"].set(""); a.vars["g_base"].set("")
check(a._g_box_data() is None, "empty until something is picked")
a._pb_pick(0)
a.vars["g_box_view"].set("low")
print(ok, "B checks passed")

# ======================================================================== C (module): sellers, choice, save-up
import poe2_trade as TR
s = TR.seller_summary([(10, "a"), (12, "a"), (11, "b"), (30, "c"), (None, "d"), (9, "e"), (50, "f"), (40, "g")])
check(s["sellers"] == 6 and s["n"] == 7 and s["min"] == 9, s)     # a's dearer copy and d's unpriced one don't count
check(abs(s["low"] - (9 + 10 + 11 + 30 + 40) / 5) < 1e-6, ("average of the 5 cheapest sellers", s))
check(TR.seller_summary([]) is None and TR.seller_summary([(None, "x")]) is None, "nothing priced")


class FakeResp:
    def __init__(self, body): self.body, self.headers = body, {}
    def __enter__(self): return self
    def __exit__(self, *e): return False
    def read(self): return json.dumps(self.body).encode()


def opener(req, timeout=20):
    if "/search/" in req.full_url:
        return FakeResp({"id": "Q", "total": 14, "result": ["i1", "i2", "i3"]})
    return FakeResp({"result": [{"listing": {"price": {"amount": 2, "currency": "divine"}, "account": {"name": "x"}}},
                                {"listing": {"price": {"amount": 3, "currency": "divine"}, "account": {"name": "y"}}},
                                {"listing": {"account": {"name": "z"}}}]})


cl = TR.TradeClient("t", gap=0, opener=opener, sleep=lambda s: None)
tot, rows_ = cl.listings({"query": {}}, "Standard")
check(tot == 14 and rows_[0] == ({"amount": 2, "currency": "divine"}, "x") and rows_[2] == (None, "z"), rows_)
P = lambda **k: dict({"craft": None, "bad": None, "unknown": [], "uses": {}, "buy": None, "sellers": 0}, **k)
check(PC.item_choice(P(craft=2.0, buy=1.0, sellers=5)) == ("buy", 1.0), "buying is cheaper")
check(PC.item_choice(P(craft=2.0, buy=1.0, sellers=2)) == ("craft", 2.0), "2 sellers isn't a market price")
check(PC.item_choice(P(craft=2.0, unknown=["Omen of Light"], buy=3.0, sellers=4)) == (None, None),
      "craft at least 2 + unknown vs buy 3: can't tell which is cheaper")
check(PC.item_choice(P(craft=2.0, unknown=["white Sapphire"], buy=0.5, sellers=20)) == ("buy", 0.5),
      "buy 0.5 beats a craft of at least 2")
check(PC.item_choice(P(buy=3.0, sellers=4)) == ("buy", 3.0), "no craft estimate: buy")
check(PC.item_choice(P()) == (None, None) and PC.item_choice(None) == (None, None), "nothing known")
rows = [("Helmet", P(craft=2.0, bad=5.0, uses={"Exalted Orb": 30, "Chaos Orb": 4}, buy=1.0, sellers=5), False),
        ("Gloves", P(craft=1.0, bad=2.0, uses={"Exalted Orb": 10}, buy=4.0, sellers=6), False),
        ("Ring", None, False),
        ("Boots", P(craft=0.5, bad=1.0, uses={"Exalted Orb": 99}), True),
        ("Belt", P(buy=0.4, sellers=1), False)]
t = PC.save_up(rows)
check(abs(t["mix"] - 2.0) < 1e-9 and abs(t["mix_bad"] - 3.0) < 1e-9, ("buy helmet 1 + craft gloves 1; bad 1 + 2", t))
check(abs(t["buy_in_mix"] - 1.0) < 1e-9 and t["currencies"] == {"Exalted Orb": 10}, t)
check(t["craft_all"] == (3.0, ["Ring", "Belt"]) and t["buy_all"] == (5.0, ["Ring", "Belt"]), t)
check(t["unknown"] == ["Ring", "Belt"] and t["done"] == ["Boots"], ("unknown never counts as free; done is out", t))
check(PC.save_up([])["mix"] == 0 and PC.save_up([])["unknown"] == [], "empty stage")
t = PC.save_up([("Helmet", P(craft=5.0, bad=None, uses={}), False), ("Ring", P(craft=1.0, bad=2.0), False)])
check(t["swingy"] == ["Helmet"] and t["mix_bad"] == 2.0 and t["mix"] == 6.0, ("a swingy craft is never its average", t))
# warnings and the later-stage note
it = PC.PobItem("Helmet", ns["HELM"] + "\nCorrupted")
fake = [PC.Match(life, 1, ["+200 to maximum Life"], above=True)]
w = PC.warnings(it, fake, [], implicit_corrupted=True)
check(any("can't be guaranteed" in x for x in w) and any("Sanctify" in x and "Omen of Sanctification" in x and
                                                           "0.78" in x for x in w), w)
check(any("aims for T1" in x for x in w), w)
w = PC.warnings(it, [PC.Match(life, 1, ["x"])] * 4, [])
check(any("4 prefixes" in x and "untick" in x for x in w), w)
check(PC.warnings(PC.PobItem("Helmet", ns["HELM"]), [PC.Match(life, 2, ["x"])], []) == [], "a plain item: no warnings")
print(ok, "C module checks passed")

# ======================================================================== C (app): price a stage, tiles, save-up, done
import threading as _th


class SyncThread:
    def __init__(self, target=None, daemon=None, **k): self.t = target
    def start(self): self.t()


class FakeRes:
    def __init__(self, cost, bad):
        self.c, self.b, self.cost_unknown = cost, bad, set()
        self.uses = {"Exalted Orb": 40, m.GD.BASE: 2}
        self.steps = {}
    def mean_cost(self): return self.c
    def pct_cost(self, q=0.9): return self.b
    def per_item(self, n): return self.uses.get(n, 0) / 2
    def kinds(self): return set(self.uses)


routes_calls, searches = [], []
orig = (m.GD.best_routes, m.TR.TradeClient, m.TR.load_stats, m.threading.Thread, m.AX.fetch_leagues)
m.GD.best_routes = lambda goal, pool, cls, **k: (routes_calls.append((cls, k["base_price"])) or
                                                 {"cheapest": FakeRes(2.0, 5.0)})
SELLERS = {"n": 4}


rooms = []
class FakeClient:
    def __init__(self, *x, **k): pass
    def patient(self, stop=None, room=0): rooms.append(room); return self

    def listings(self, q, lg, n=20):
        searches.append(q)
        if q["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "normal":
            return 5, [({"amount": 100, "currency": "exalted"}, f"w{i}") for i in range(5)]
        return 9, [({"amount": 1, "currency": "divine"}, f"s{i}") for i in range(SELLERS["n"])]


TEXTS = ["# to maximum Life", "# to Armour", "# to Evasion Rating", "#% increased Armour and Evasion",
         "#% to Fire Resistance", "#% to Cold Resistance", "#% to Lightning Resistance", "#% to Chaos Resistance"]
m.TR.TradeClient = FakeClient
m.TR.load_stats = lambda path, fetch=True: {"entries": [{"id": f"explicit.s{i}", "text": t, "type": "explicit"}
                                                        for i, t in enumerate(TEXTS)]}
m.threading.Thread = SyncThread
m.AX.fetch_leagues = lambda: []
a.after = lambda ms, f=None, *x: f(*x) if f else None
a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.004, "chaos orb": 0.02}))
a.vars["chaos_per_div"].set("50"); a.vars["ex_per_chaos"].set("5")
a.vars["pb_prices"].set("{}"); a.vars["pb_done"].set("[]")
a.vars["pb_stage"].set("Early maps"); a._pb_show()
st = a.pb.stage("Early maps")
rares = [it for it in st.items if it.rarity == "rare" and a._pb_targets(it)]
check(rares, "the stage has rares to price")
a._pb_price_stage()
prices = json.loads(a.vars["pb_prices"].get())
check(len(prices) == len(rares) and len(routes_calls) == len(rares), (prices.keys(), routes_calls))
p0 = a._pb_price_of(rares[0])
check(p0["craft"] == 2.0 and p0["bad"] == 5.0 and p0["buy"] == 1.0 and p0["sellers"] == 4 and p0["listed"] == 9, p0)
check(rooms == [6], ("a whole stage leaves room for checking a price in between", rooms))
check(abs(routes_calls[0][1] - 100 / 250) < 1e-9, ("white base price 100 ex = 0.4 div goes into the craft", routes_calls))
fin = [q for q in searches if q["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "nonunique"]
check(fin and fin[0]["query"]["type"] == rares[0].base and len(fin[0]["query"]["stats"][0]["filters"]) >= 1, fin[:1])
check(p0["url"].startswith("https://www.pathofexile.com/trade2/search/poe2/"), p0["url"])
check(p0["uses"].get("Exalted Orb") == 20 and p0["uses"].get(f"{rares[0].base} (white)") == 1, p0["uses"])
lines = a._pb_price_lines(rares[0])
check(any(t_.startswith("Craft ≈") and "bad run" in t_ for t_, _c in lines), lines)
check(any("Buy ≈ 1.0 div · 4 sellers" == t_ for t_, _c in lines), lines)
check(("Cheaper to buy", m.GREEN) in lines, lines)
t, rows = a._pb_saveup_data()
want = sum(m.PC.item_choice(a._pb_price_of(it))[1] for it in rares)
check(abs(t["mix"] - want) < 1e-9 and not t["unknown"] and t["buy_in_mix"] >= 1.0, (t, want))
check("_pb_show_saveup" in inspect.getsource(m.App._pb_show), "the save-up box redraws with the tiles")
# Done takes an item out of the total
a._pb_toggle_done(rares[0])
t, _r = a._pb_saveup_data()
check(len(t["done"]) == 1 and abs(t["mix"] - (want - 1.0)) < 1e-9, t)
a._pb_toggle_done(rares[0])
# too few sellers: buy is unknown, craft wins
SELLERS["n"] = 2
a._pb_price_stage(only=rares[0])
p0 = a._pb_price_of(rares[0])
check(p0["sellers"] == 2 and not m.PC.buy_known(p0) and m.PC.item_choice(p0) == ("craft", 2.0), p0)
check(any("only 2 sellers" in t_ for t_, _c in a._pb_price_lines(rares[0])), a._pb_price_lines(rares[0]))
# a new floor makes the old price stale: shown as not priced, never as the old number
a._pb_pick(a.pb.stage("Early maps").items.index(rares[0]))
rws = a._g_rows()
a._g_set_floor(0, max(1, (rws[0].get("floor") or 1) + 1))
check(a._pb_price_of(rares[0]) is None and a._pb_price_lines(rares[0])[0][0].startswith("Craft or buy: not priced"),
      "stale price hidden")
# no prices loaded: nothing runs, a plain message instead
a.vars["orb_prices"].set("{}")
n0 = len(routes_calls)
a._pb_price_stage()
check(len(routes_calls) == n0 and "Load prices" in a.pb_price_lbl.config.call_args_list[-1][1]["text"], "needs prices")
a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.004}))
# a stat the trade site can't search: buy unknown, not a search for any helmet
m.TR.load_stats = lambda path, fetch=True: {"entries": []}
a._pb_price_stage(only=rares[0])
p0 = a._pb_price_of(rares[0])
check(p0["buy"] is None and p0["why_buy"].startswith("can't search for"), p0)
# no white base listed: the base is unknown, so the craft is too
FakeClient.listings_orig = FakeClient.listings
FakeClient.listings = lambda self, q, lg, n=20: (0, [])
a._pb_price_stage(only=rares[0])
p0 = a._pb_price_of(rares[0])
check(any(u.startswith("white ") for u in p0["unknown"]) and not m.PC.craft_known(p0), p0)
check(any("+ unknown" in t_ for t_, _c in a._pb_price_lines(rares[0])), a._pb_price_lines(rares[0]))
FakeClient.listings = FakeClient.listings_orig
# Find routes on a build item hands its best route to the tile
a._pb_store_planner({"cheapest": FakeRes(3.0, 7.0), "notes": []})
p0 = a._pb_price_of(rares[0])
check(p0["craft"] == 3.0 and p0["bad"] == 7.0 and p0["base_few"] == 0, p0)
a._pb_store_planner({"cheapest": FakeRes(3.0, 7.0), "notes": [], "base_few": 1}); check(a._pb_price_of(rares[0])["base_few"] == 1, "the one seller of its white base isn't forgotten")
a._pb_store_planner({"cheapest": FakeRes(3.0, 7.0), "notes": []}); p0 = a._pb_price_of(rares[0])
# the Buy it instead card
a.vars["pb_prices"].set(json.dumps({**json.loads(a.vars["pb_prices"].get())}))
key = a._pb_key(rares[0]); allp = json.loads(a.vars["pb_prices"].get())
allp[key].update(buy=2.0, sellers=6, listed=11, url="https://www.pathofexile.com/trade2/search/poe2/x?q=1")
a.vars["pb_prices"].set(json.dumps(allp))
a.g_routes = {"cheapest": FakeRes(3.0, 7.0)}
big, facts, summ, cheaper = a._g_buy_info(rares[0])
check(big.startswith("≈ 2.0 div") and ("Sellers", "6") in facts and cheaper and "cheapest sellers" in summ,
      (big, facts, summ, cheaper))
check("_g_buy_card" in inspect.getsource(m.App._g_show_routes), "the 4th card is drawn with the routes")
for strip in (False, True):
    a._g_buy_card(rares[0], 3, strip=strip)                  # draws without errors as a card and as a strip
a.g_routes = None
big, facts, summ, cheaper = a._g_buy_info(rares[0]); allp[key].update(buy=None, sellers=0, listed=None, why_buy="trade site busy (x)"); a.vars["pb_prices"].set(json.dumps(allp))
big, facts, summ, cheaper = a._g_buy_info(rares[0]); check(("Sellers", "?") in facts and ("Listed", "?") in facts and "busy" in summ, ("not asked isn't 0 sellers", facts))
allp[key].update(listed=0, why_buy="nobody sells it"); a.vars["pb_prices"].set(json.dumps(allp)); check(("Sellers", "0") in a._g_buy_info(rares[0])[1], "asked, and nobody sells it")
# the save-up box when nothing has a price: unknown, never 0 and never "nothing to craft"
def box(): texts.clear(); a._pb_show_saveup(st); return dict(zip(texts[::2], texts[1::2]))
texts, plain = [], m.tk.Label; m.tk.Label = lambda *x, **k: (texts.append(str(k.get("text"))), plain(*x, **k))[1]
all_ = json.loads(a.vars["pb_prices"].get()); none = {a._pb_key(it): dict(allp[key], sig=a._pb_sig(a._pb_targets(it)), t=int(m.time.time()), craft=None, bad=None, buy=None, sellers=0, uses={}, unknown=[]) for it in rares}
a.vars["pb_prices"].set(json.dumps(none)); got = box(); n = len(rares)
check(all(got[k].startswith("unknown") and "≈" not in got[k] for k in ("Cheapest mix", "Bad run", "Craft all", "Buy all", "Collect")), ("nothing priced", got))
one = dict(none); one[a._pb_key(rares[0])] = dict(none[a._pb_key(rares[0])], craft=2.0, bad=5.0, uses={"Exalted Orb": 40}); a.vars["pb_prices"].set(json.dumps(one)); got = box()
if n > 1: check(got["Cheapest mix"].startswith("≈ 2.0 div") and "unknown" in got["Cheapest mix"] and "≈ 5.0 div" in got["Bad run"] and "unknown" in got["Bad run"] and got["Buy all"].startswith("unknown") and "Exalted Orb" in got["Collect"] and "unknown" in got["Collect"], ("one of them priced: that and the rest unknown", got))
m.tk.Label = plain; a.vars["pb_prices"].set(json.dumps(all_))
# a white base from one seller isn't a market price: the estimate says so
FakeClient.listings_orig = FakeClient.listings
FakeClient.listings = lambda self, q, lg, n=20: (1, [({"amount": 500, "currency": "exalted"}, "rich")]) if q["query"]["filters"]["type_filters"]["filters"]["rarity"]["option"] == "normal" else self.listings_orig(q, lg, n)
SELLERS["n"] = 4; m.TR.load_stats = lambda path, fetch=True: {"entries": [{"id": f"explicit.s{i}", "text": t, "type": "explicit"} for i, t in enumerate(TEXTS)]}
a._pb_price_stage(only=rares[0]); got = a._pb_price_lines(rares[0]); check(any("only 1 seller" in t_ and c_ == m.ORANGE and "white" in t_ for t_, c_ in got), got); FakeClient.listings = FakeClient.listings_orig
a._pb_price_stage(only=rares[0]); check(not any("white" in t_ for t_, c_ in a._pb_price_lines(rares[0])), a._pb_price_lines(rares[0]))
# warnings on the tile and in the pick message
corr = m.PC.PobItem("Helmet", ns["HELM"].replace("Implicits: 0", "Implicits: 1\n+1% to all maximum Resistances")
                    + "\nCorrupted")
check(any("can't be guaranteed" in w_ for w_ in a._pb_warnings(corr)), a._pb_warnings(corr))
check(not any("can't be guaranteed" in w_ for w_ in a._pb_warnings(rares[0])), "the build's own helmet isn't corrupted")
(m.GD.best_routes, m.TR.TradeClient, m.TR.load_stats, m.threading.Thread, m.AX.fetch_leagues) = orig
print(ok, "checks passed")
