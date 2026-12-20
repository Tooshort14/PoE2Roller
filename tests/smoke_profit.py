# Craft for profit: starter list, pricing rule, verdicts, build links and import, and the page (stubbed tkinter).
import os
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import json
import poe2_affixes as AX, poe2_profit as PF, poe2_trade as TR, poe2_build as BD
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


A = AX.AffixData(); MP = AX.ModPool()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- the starter list: every craft's stats exist, fit one base and at most 3 prefixes / 3 suffixes
ideas = PF.load_ideas(os.path.join(ROOT, "data", PF.IDEAS_FILE))
check(len(ideas) >= 40, len(ideas))
check(len({i["id"] for i in ideas}) == len(ideas), "ids unique")
check(len({PF.idea_key(i) for i in ideas}) == len(ideas), "no duplicate crafts")
for it in ideas:
    fams = PF.families(it, A)
    check(fams is not None, f"{it['id']}: every stat is in the data")
    base = PF.pick_base(MP, it["cls"], fams)
    ids = {m[1] for t in ("prefix", "suffix") for m in MP.data[it["cls"]][base][t]}
    for f, d in fams:
        check({r["Mod ID"] for r in f.rows(f.tier_names()[:d])} & ids, f"{it['id']}: {f.family} rolls on {base}")
    check(sum(f.affix == "Prefix" for f, _d in fams) <= 3 and sum(f.affix == "Suffix" for f, _d in fams) <= 3,
          f"{it['id']}: fits 3+3")
    check(len({(f.affix, f.family) for f, _d in fams}) == len(fams), f"{it['id']}: no stat twice")

# --- tier calibration: flattening keeps each stat's total chance, measured stats use their own setting
raw = AX.ModPool(tier_alpha=1.0); cal = AX.ModPool()
check(isinstance(cal.tier_alpha, dict) and cal.tier_alpha["default"] == 1.0, "calibration file loaded by default (Craft of Exile as-is unless measured flatter)")
for cls_, base_, fam_ in (("Wands", "Twisted Wand", "WandMoreSpellDamage"), ("Bows", "Fanatic Bow", "LocalPhysicalDamagePercent"),
                          ("Rings", "Gold Ring", "IncreasedLife")):
    r_ = [m for m in raw.data[cls_][base_]["prefix"] if m[0] == fam_]
    c_ = [m for m in cal.data[cls_][base_]["prefix"] if m[0] == fam_]
    check(abs(sum(m[3] for m in r_) - sum(m[3] for m in c_)) < 1e-6, f"{fam_}: total weight kept")
    top_r, top_c = max(r_, key=lambda m: m[2]), max(c_, key=lambda m: m[2])
    check(top_c[3] >= top_r[3] - 1e-9, f"{fam_}: top tier never rarer than before")
def _fw(pool, fam):
    side = pool.data["Wands"]["Twisted Wand"]
    return sorted(m[3] for k in ("prefix", "suffix") for m in side[k] if m[0] == fam)
w_raw, w_cal = _fw(raw, "GlobalIncreaseColdSpellSkillGemLevelWeapon"), _fw(cal, "GlobalIncreaseColdSpellSkillGemLevelWeapon")
check(len(w_raw) > 1 and abs(w_cal[0] / w_cal[-1] - (w_raw[0] / w_raw[-1]) ** 0.35) < 1e-6, "wand cold levels: measured setting 0.35")
check(_fw(raw, "WandMoreSpellDamage") == _fw(cal, "WandMoreSpellDamage"), "wand spell damage: measured steep, kept as Craft of Exile")
check(AX.flatten_tiers([["F", "a", 1, 100, []], ["F", "b", 2, 400, []]], 0.0)[0][3] == 250, "0 = tiers equally likely")

# --- one price per seller, the average of the 3 cheapest sellers
ls = [(10, "a"), (5, "b"), (6, "b"), (7, "c"), (None, "d"), (8, "e"), (30, "f")]
p = PF.price_from(ls)
check(p["n"] == 5 and abs(p["price"] - (5 + 7 + 8) / 3) < 1e-9 and p["low"] == 5, p)
check(PF.price_from([]) is None, "no listings: no price")

# --- the pricing rule on a real ring craft with a fake trade site
ring = next(i for i in ideas if i["id"] == "ring-life-fire-cold")
fams = PF.families(ring, A)
lines = PF.target_lines(fams)
check(len(lines) == 3 and all(lines), lines)
life_t2 = A.family("Rings", "Prefix", "IncreasedLife").tiers["T2"][0]["Mod"]
check(TR.tier_line(life_t2)[0] in lines[0], ("aims at the T2 floor", lines[0], life_t2))


class Idx:
    def find_all(self, line, local=False):
        return [("explicit.stat_" + str(abs(hash(AX.template(line))) % 10 ** 9), "x")]
idx = TR.StatIndex([]) if False else None
stats_file = os.path.join(ROOT, "tests", "trade_stats_sample.json")
calls = []


def fake(plan):
    def ask(q):
        calls.append(q)
        return plan.pop(0)
    return ask


FakeIndex = lambda: TR.StatIndex(TR.parse_stats({"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_3299347043", "text": "# to maximum Life", "type": "explicit"},
    {"id": "explicit.stat_3372524247", "text": "#% to Fire Resistance", "type": "explicit"},
    {"id": "explicit.stat_4220027924", "text": "#% to Cold Resistance", "type": "explicit"},
    {"id": "explicit.stat_1671376347", "text": "#% to Lightning Resistance", "type": "explicit"}]}]}))


def run(plan, n_stats=3):
    calls.clear()
    try:
        return PF.price_idea("Rings", "Gold Ring", 82, fams[:n_stats], FakeIndex(), fake(list(plan)), False)
    except Exception as e:
        return {"error": repr(e)}


solid = run([(40, [(c, f"s{c}") for c in (100, 120, 130, 150, 400)])])
check(solid.get("confidence") == "solid" and solid["sellers"] == 5 and abs(solid["price"] - 350 / 3) < 1e-6, solid)
check(len(calls) == 1 and calls[0]["query"]["status"]["option"] == "securable", "one instant-buyout search")
check(calls[0]["sort"] == {"price": "asc"}, "cheapest first")
rough = run([(2, [(500, "x"), (600, "y")]), (30, [(c, f"t{c}") for c in (80, 90, 95, 99)])])
check(rough["confidence"] == "rough" and rough["need"] == 2 and rough["of"] == 3 and len(calls) == 2, rough)
check(calls[1]["query"]["stats"][0]["type"] == "count" and calls[1]["query"]["stats"][0]["value"]["min"] == 2,
      "relaxed search = any 2 of the 3")
thin = run([(2, [(500, "x"), (600, "y")]), (3, [(80, "a")])])
check(thin["confidence"] == "thin" and thin["price"] == 550, thin)
none = run([(0, []), (0, [])])
check(none["confidence"] == "none" and none["price"] is None, "no match never means valuable")
two = run([(1, [(900, "x")])], n_stats=2)
check(two["confidence"] == "thin" and len(calls) == 1, "two stats: no relaxing")

# a stat the trade site can't search: not priced at all (a looser search would compare different items)
part_idx = lambda: TR.StatIndex(TR.parse_stats({"result": [{"id": "explicit", "entries": [
    {"id": "explicit.stat_3299347043", "text": "# to maximum Life", "type": "explicit"}]}]}))
calls.clear()
up = PF.price_idea("Rings", "Gold Ring", 82, fams, part_idx(), fake([(5, [])]), False)
check(up["confidence"] == "unpriceable" and not calls, up)
check(PF.cheapest_base([(1, "a", "X"), (2, "b", "Gold Ring"), (None, "c", "Gold Ring")], {"Gold Ring"})
      == ("Gold Ring", 2), "cheapest usable base")
check(PF.base_query("Boots", "Tasalian Greaves", 80)["query"]["type"] == "Tasalian Greaves", "armour keeps its base")
check("Runeforged" not in " ".join(PF.craftable_bases(MP, "Boots", PF.families(ideas[14], A))), "no Runeforged bases")

# --- verdicts: only solid or rough prices count, 30% over the average cost
check(PF.verdict(10, 13.5, "solid") == "worth", "worth")
check(PF.verdict(10, 12, "solid") == "close", "close")
check(PF.verdict(10, 8, "rough") == "loss", "loss")
for c in ("thin", "none", "unpriceable"):
    check(PF.verdict(10, 100, c) == "unsure", c)
check(PF.verdict(None, 100, "solid") == "unsure" and PF.verdict(float("inf"), 100, "solid") == "unsure",
      "unknown cost is never profit")
check(PF.verdict(10, None, "solid") == "unsure", "unknown price is never profit")

# --- build links: allowed hosts only, poe.ninja refused with a way round
check(PF.build_url("https://pobb.in/eQVFNoqVZrza") == ("https://pobb.in/eQVFNoqVZrza/raw", None), "pobb.in")
check(PF.build_url("pobb.in/abc/raw")[0] == "https://pobb.in/abc/raw", "pobb.in raw")
check(PF.build_url("https://poe2db.tw/pob/AbC12")[0] == "https://poe2db.tw/pob/AbC12/raw", "poe2db")
check(PF.build_url("https://pastebin.com/xyz12")[0] == "https://pastebin.com/raw/xyz12", "pastebin")
u, why = PF.build_url("https://poe.ninja/poe2/pob/d596")
check(u is None and "Path of Building" in why, why)
check(PF.build_url("https://evil.example/x")[0] is None and "supported" in PF.build_url("https://evil.example/x")[1],
      "other hosts refused")
check(PF.build_url("eJy9W11v3") == (None, None), "a code is not a link")


class R:
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.body


seen = {}
def opener(req, timeout=0):
    seen["ua"], seen["url"] = req.get_header("User-agent"), req.full_url
    return R(b"  CODE123 \n")
check(PF.fetch_build("https://pobb.in/x/raw", "0.15.0", opener) == "CODE123", "fetch returns the code")
check("PoE2Roller/0.15.0" in seen["ua"], seen)

# --- build import: rare gear -> crafts, uniques skipped, best tiers first
life_t1 = A.family("Rings", "Prefix", "IncreasedLife").tiers["T1"][0]["Mod"]
fire_t1 = A.family("Rings", "Suffix", "FireResistance").tiers["T1"][0]["Mod"]
num = lambda mod: TR.tier_line(mod)[0]
ring_text = ("Rarity: RARE\nDoom Loop\nGold Ring\nItem Level: 82\nImplicits: 1\n+8% to Lightning Resistance\n"
             f"{num(life_t1)}\n{num(fire_t1)}\n+12 to Strength\n")
xml = ("<PathOfBuilding2><Build level='90' className='Witch'/><Items activeItemSet='1'>"
       f"<Item id='1'>{ring_text}</Item><Item id='2'>Rarity: UNIQUE\nBlackheart\nIron Ring\nImplicits: 0\n</Item>"
       "<ItemSet id='1'><Slot name='Ring 1' itemId='1'/><Slot name='Ring 2' itemId='2'/></ItemSet></Items>"
       "</PathOfBuilding2>")
code = BD.encode(xml)
got = PF.ideas_from_build(code, A, MP)
check(len(got) == 1 and got[0]["cls"] == "Rings" and got[0]["base"] == "Gold Ring", got)
fam_names = [s["family"] for s in got[0]["stats"]]
check(fam_names[:2] == ["IncreasedLife", "FireResistance"] and "LightningResistance" not in fam_names, fam_names)
check(PF.pob_item(ring_text)[3][0] == num(life_t1), "implicit lines are skipped")
check(PF.tier_of(A.family("Rings", "Prefix", "IncreasedLife"), num(life_t1)) == "T1", "tier by value")
check(PF.base_from_text("Item Class: Rings\nRarity: Rare\nDoom Loop\nGold Ring\n--------\n") == "Gold Ring", "base")
check(PF.base_from_text("Item Class: Rings\nRarity: Magic\nSapphire Ring of Thirst\n--------\n")
      == "Sapphire Ring of Thirst", "magic: the name line")
pasted = PF.ideas_from_text("+120 to maximum Life\n+40% to Fire Resistance\n+33% to Cold Resistance", "Rings", A, MP)
check(pasted and [s["family"] for s in pasted["stats"]] == ["IncreasedLife", "FireResistance", "ColdResistance"],
      pasted)

# --- the page (stubbed tkinter)
a = m.App()
a.clog.enabled = False
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
check("Craft for profit" in names and m.NAV_PAGES["Craft for profit"] == "market", "page in the sidebar")
check(any(t[0] == "Craft for profit" for t in a.HOME_TILES) and any(t[0] == "Craft for profit" for t in a.SAFE_TILES),
      "home tiles")
m.DATA_DIR = os.path.join("/tmp", "cfp_test"); os.makedirs(m.DATA_DIR, exist_ok=True)
try:
    os.remove(os.path.join(m.DATA_DIR, "craft_profit.json"))
except OSError:
    pass
a._cfp_load()
check(len(a.cfp_ideas) == len(ideas), len(a.cfp_ideas))
# results shown: a worth-it craft is green; an uncertain one is hidden until asked for
a.cfp_results = {"ring-life-fire-cold": {"cost": 10, "bad": 25, "sell": 15, "conf": "solid", "sellers": 6,
                                         "verdict": "worth", "base": "Gold Ring"},
                 "ring-rarity": {"cost": 5, "sell": 50, "conf": "thin", "sellers": 1, "verdict": "unsure"}}
inserted = []
a.cfp_tree.insert = lambda parent, idx, iid=None, values=(), tags=(): inserted.append((iid, values, tags))
a.cfp_tree.get_children = lambda *x: []
a.cfp_tree.selection = lambda: ()
a.cfp_unsure.get = lambda: False
a._cfp_show()
first = inserted[0]
check(first[0] == "ring-life-fire-cold" and first[2] == ("worth",) and "6 sellers" in first[1][6], first)
check(not any(i == "ring-rarity" for i, _v, _t in inserted), "uncertain hidden")
check(first[1][5].startswith("+"), ("profit shown", first[1]))
a.cfp_results["ring-attack"] = {"cost": 68.7, "bad": None, "bad_inf": True, "sell": 0.27, "conf": "solid",
                                "sellers": 20, "verdict": "loss"}
inserted.clear(); a._cfp_show()
row = next(v for i, v, t in inserted if i == "ring-attack")
check(row[5] == "-68.4 Div" and row[3] == "very high", ("a loss reads in Divines", row))
a.cfp_results.pop("ring-attack")
inserted.clear(); a.cfp_unsure.get = lambda: True; a._cfp_show()
check(any(i == "ring-rarity" and t == ("unsure",) for i, _v, t in inserted), "uncertain shown when asked")
# Craft this: the planner gets the craft's stats and base
a.cfp_tree.selection = lambda: ("ring-life-fire-cold",)
a._cfp_craft()
tg = json.loads(a.vars["g_targets"].get())
check([t["family"] for t in tg] == ["IncreasedLife", "FireResistance", "ColdResistance"] and
      all(t["depth"] == 2 for t in tg) and a.vars["g_base"].get() == "Gold Ring", (tg, a.vars["g_base"].get()))
# remove a starter craft: remembered, saved, not shown again after a reload
a._cfp_remove()
check(not a._cfp_idea("ring-life-fire-cold"), "removed")
a._cfp_load()
check(not a._cfp_idea("ring-life-fire-cold") and len(a.cfp_ideas) == len(ideas) - 1, "stays removed")
# add from the clipboard (a copied item) and from a build code
a.clipboard_get = lambda: ("Item Class: Boots\nRarity: Rare\nGale Tread\nTasalian Greaves\n--------\n"
                           "Item Level: 82\n--------\n35% increased Movement Speed\n+90 to maximum Life\n"
                           "+30% to Lightning Resistance\n")
n0 = len(a.cfp_ideas)
a._cfp_add_clip()
check(len(a.cfp_ideas) == n0 + 1 and a.cfp_ideas[-1]["cls"] == "Boots", a.cfp_ideas[-1])
a._cfp_add_clip()
check(len(a.cfp_ideas) == n0 + 1, "the same craft isn't added twice")
a._cfp_add(PF.ideas_from_build(code, A, MP), "the build")
check(a.cfp_ideas[-1]["source"] == "build" and a.cfp_ideas[-1]["base"] == "Gold Ring", "build craft added")
saved = json.load(open(os.path.join(m.DATA_DIR, "craft_profit.json")))
check(len(saved["ideas"]) == 2 and "ring-life-fire-cold" in saved["removed"], "own crafts saved, starter not copied")
# no prices yet: the check refuses with a hint instead of guessing
a.vars["orb_prices"].set("{}")
a.cfp_note.config.reset_mock(); a._cfp_check()
check(any("Load prices" in str(c) for c in a.cfp_note.config.call_args_list[-3:]), "asks for prices first")
check(not getattr(a, "_cfp_busy", False), "nothing started")
# --- a full price run on one craft, with a fake trade site (the worker thread runs inline here)
import threading as _th, poe2_prices as PR
class SyncThread:
    def __init__(self, target=None, daemon=None): self.t = target
    def start(self): self.t()
m.threading.Thread = SyncThread
a.after = lambda ms, fn=None, *x: fn() if fn else None
prices = {"perfect orb of transmutation": 0.1, "perfect orb of augmentation": 0.2, "perfect regal orb": 0.15,
          "perfect exalted orb": 0.3, "orb of transmutation": 0.001, "orb of augmentation": 0.001,
          "regal orb": 0.01, "exalted orb": 0.02, "greater exalted orb": 0.05, "greater regal orb": 0.03,
          "orb of annulment": 0.1, "chaos orb": 0.02, "greater chaos orb": 0.05, "perfect chaos orb": 0.2,
          "greater orb of transmutation": 0.003, "greater orb of augmentation": 0.003, "divine orb": 1.0}
a.vars["orb_prices"].set(json.dumps(prices))
a.vars["g_all_omens"].set(False)
a.book.cpd, a.book.epc = 100.0, 0.5
a._league_now = lambda: "Standard"
a.book.refresh = lambda lg: None
asked = []
class FakeClient:
    wait_until = 0
    def listings(self, q, lg, n=20):
        asked.append(q)
        if q["query"]["filters"]["type_filters"]["filters"].get("rarity") == {"option": "normal"}:   # white base
            assert q["query"]["filters"]["type_filters"]["filters"]["category"] == {"option": "accessory.ring"}
            return 30, [({"amount": 1, "currency": "chaos"}, "x", "Runemastered Ring"),
                        ({"amount": 2, "currency": "chaos"}, "b1", "Gold Ring"),
                        ({"amount": 3, "currency": "chaos"}, "b2", "Prismatic Ring")]
        return 25, [({"amount": a_, "currency": "divine"}, f"s{a_}", "Gold Ring") for a_ in (3, 4, 5, 6, 9)]
a._market = lambda: (FakeIndex(), FakeClient())
a.cfp_tree.selection = lambda: ("ring-life-fire-light",)
a._cfp_check()
r = a.cfp_results.get("ring-life-fire-light")
check(r and r["conf"] == "solid" and abs(r["sell"] - 4.0) < 1e-9 and r["sellers"] == 5, r)
check(r["cost"] and ((r["bad"] and r["bad"] >= r["cost"]) or r["bad_inf"]) and r["route"], ("cost and unlucky cost", r))
check(r["verdict"] == PF.verdict(r["cost"], r["sell"], "solid"), r)
check(r["base"] == "Gold Ring" and r["any_base"] and r["base_price"] == "1.0 Ex",
      ("crafts on the cheapest listed base that rolls the stats", r))
check("type" not in asked[1]["query"] and asked[1]["query"]["filters"]["type_filters"]["filters"]["category"]
      == {"option": "accessory.ring"}, "rings priced across every ring base")
check(len(asked) == 2, ("one base search + one finished-item search", len(asked)))
check(not a._cfp_busy, "finished")
print(f"{ok} checks passed")
