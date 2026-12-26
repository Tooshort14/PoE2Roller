# Crafting companion release (2026-12-20): GGG's notice, the live helper reading once per key press, honest Safe
# wording, removed pages and keys, What can still roll, Waystone check, the craft luck card, the new Home tiles.
# Stubbed tkinter (smoke_chaos's harness), no game, no network. Run: python tests/smoke_companion.py
import os, inspect, json
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
ok = 0


def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
a = m.App()
a.clog.enabled = False

# ---- 1. GGG's third-party notice: in the app (Home and Settings) and both readmes, word for word
NOTICE = "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."
check(getattr(m, "GGG_NOTICE", "") == NOTICE, "GGG_NOTICE constant")
check("GGG_NOTICE" in inspect.getsource(m.App._build_home_tab), "notice on Home")
check("GGG_NOTICE" in inspect.getsource(m.App._build_settings), "notice in Settings")
for f in ("README.md", "README_FIRST.txt"):
    check(NOTICE in open(os.path.join(ROOT, f), encoding="utf-8").read(), f"notice in {f}")

# ---- 2. live helper: never reads the clipboard by itself; one read per key press or button click
reads = []
a._clip_get = lambda: (reads.append(1), "")[1]
check(not hasattr(m.GuideHelper, "_poll") and not hasattr(m.GuideHelper, "POLL_MS"), "no clipboard polling")
check("_clip_get" not in inspect.getsource(m.GuideHelper.__init__), "opening the helper reads nothing")

# ---- 4-7. removed: Profit finder, Craft queue, Stash tools, Quick sell, the two-command Thanks & kick
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
for gone in ("Profit finder", "Craft queue", "Stash tools"):
    check(gone not in names and gone not in m.NAV_PAGES and gone not in dict(a.HOME_TILES)
          and gone not in dict(a.SAFE_TILES), f"{gone} removed")
check(not any(getattr(m.App, f, None) for f in ("_pf_start", "_qu_run", "st_dump", "_quick_sell")), "their code is gone")
check(not os.path.exists(os.path.join(ROOT, "poe2_automation.py")), "automation rules module gone")
check("quicksell" not in [x[0] for x in a.HK_ACTIONS], "quick sell key gone")
a.sales = [{"who": "Buyer_One", "item": "x", "price": "1 divine"}]
a._sale_pick = lambda: a.sales[0]
check(a._chat_lines("thanks") == ["@Buyer_One Thanks!"], "Thanks is one whisper (GGG: one action per key press)")
for key in ("queue_jobs", "st_from", "hk_quicksell", "hk_thanks"):
    check(key in m.DEFAULTS, f"saved setting {key} kept as it is")
check(set(m.SAFE_HIDDEN) == set(m.AUTO_PAGES) - {"Stash scanner"} | {"Custom route", "Net worth"}, "Safe hides Net worth and Custom route, and has the Stash sweep in place of the scanner")
# the loot filter moved from the Craft queue to the Craft planner (both editions) and uses the planner's base
import tempfile, poe2_filter as FL
d = tempfile.mkdtemp()
open(os.path.join(d, "Mine.filter"), "w").write("Show\n    Rarity Unique\n")
real_write = FL.write
wrote = {}
m.FL.write = lambda name, bases, ilvl, folder=None: (wrote.update(bases=bases, ilvl=ilvl), real_write(name, bases, ilvl, d))[1]
a.fl_var.set("Mine"); a.fl_note = mock.MagicMock()
a.vars["g_base"].set("Sapphire Ring"); a.vars["g_ilvl"].set(81)
a._pl_base_pool = lambda: ("Rings", "", None)
a._fl_write()
check(wrote.get("bases") == {"Sapphire Ring"} and wrote.get("ilvl") == 81, wrote)
check(os.path.exists(os.path.join(d, "Mine + RollsOfExile.filter")), "filter copy written")
m.FL.write = real_write
# craft odds window aims at the Craft planner's stats when the Chaos spam stats are for another item type
fams = {f.family: f for f in a.affixes.families("Boots")}
a.vars["item_class"].set("Bows")
a.guide_set("Boots", [(fams["MovementVelocity"], 1, "Must have"), (fams["IncreasedLife"], 2, "Any of"),
                      (fams["FireResistance"], 2, "Any of")], "Tasalian Greaves", "", 1)
a.vars["g_any_need"].set(1)
tg, need = a.odds_targets("Boots")
check([t.family.family for t in tg] == ["MovementVelocity", "IncreasedLife", "FireResistance"] and need == 2,
      ([t.family.family for t in tg], need))
check(tg[0].tiers == ("T1",) and tg[1].tiers == ("T1", "T2"), [t.tiers for t in tg])
check(a.odds_targets("Gloves") == ([], 1), "no stats for another item type")
from types import SimpleNamespace as NS
got = []
h = NS(app=a, read=lambda t: got.append(t))       # a bare helper: only its reading is under test
a._clip_get = lambda: (reads.append(1), "Item Class: Boots\nRarity: Rare\nX\nY\n")[1]
m.GuideHelper.read_clipboard(h)
check(len(reads) == 1 and got and got[0].startswith("Item Class: Boots"), "Read my item: one read per click")
h2 = NS(app=a, status=mock.MagicMock(), last_text=None, how_to=m.GuideHelper.how_to)
m.GuideHelper.read(h2, "")
check("Nothing copied" in h2.status.config.call_args.kwargs.get("text", ""), "empty clipboard: says how to copy")
check("F6" in m.GuideHelper.how_to(), m.GuideHelper.how_to())
# the item check key feeds the open helper (one key press = one read), without jumping to the Item check page
fed = []
a.g_helper = mock.MagicMock()
a.g_helper.winfo_exists = lambda: True
a.g_helper.read = lambda t: fed.append(t)
a.check_text = lambda *x, **k: None
a.tabs.select = mock.MagicMock()
a.q.put(("check", "Item Class: Boots\nRarity: Rare\n"))
a._poll()
check(fed == ["Item Class: Boots\nRarity: Rare\n"] and not a.tabs.select.called, "F6 goes to the open helper")
a.g_helper.winfo_exists = lambda: False
a.q.put(("check", "Item Class: Boots\nRarity: Rare\n"))
a._poll()
check(len(fed) == 1 and a.tabs.select.called, "helper closed: F6 opens Item check as before")
a.g_helper = None
del a.check_text

# ---- 3. honest Safe wording, in the app and both readmes
check("lowest-risk" in m.SAFE_NOTE and "never confirms" in m.SAFE_NOTE, m.SAFE_NOTE)
for f in ("README.md", "README_FIRST.txt"):
    check("lowest-risk way to use it, not a promise" in open(os.path.join(ROOT, f), encoding="utf-8").read(), f)

# ---- 4-7. removed: Profit finder, Craft queue, Stash tools, Quick sell, the two-command Thanks & kick
names = [a.tabs.tab(i, "text") for i in range(a.tabs.index("end"))]
for gone in ("Profit finder", "Craft queue", "Stash tools"):
    check(gone not in names and gone not in m.NAV_PAGES and gone not in dict(a.HOME_TILES)
          and gone not in dict(a.SAFE_TILES), f"{gone} removed")
check(not any(getattr(m.App, f, None) for f in ("_pf_start", "_qu_run", "st_dump", "_quick_sell")), "their code is gone")
check(not os.path.exists(os.path.join(ROOT, "poe2_automation.py")), "automation rules module gone")
check("quicksell" not in [x[0] for x in a.HK_ACTIONS], "quick sell key gone")
a.sales = [{"who": "Buyer_One", "item": "x", "price": "1 divine"}]
a._sale_pick = lambda: a.sales[0]
check(a._chat_lines("thanks") == ["@Buyer_One Thanks!"], "Thanks is one whisper (GGG: one action per key press)")
for key in ("queue_jobs", "st_from", "hk_quicksell", "hk_thanks"):
    check(key in m.DEFAULTS, f"saved setting {key} kept as it is")
check(set(m.SAFE_HIDDEN) == set(m.AUTO_PAGES) - {"Stash scanner"} | {"Custom route", "Net worth"}, "Safe hides Net worth and Custom route, and has the Stash sweep in place of the scanner")
# the loot filter moved from the Craft queue to the Craft planner (both editions) and uses the planner's base
import tempfile, poe2_filter as FL
d = tempfile.mkdtemp()
open(os.path.join(d, "Mine.filter"), "w").write("Show\n    Rarity Unique\n")
real_write = FL.write
wrote = {}
m.FL.write = lambda name, bases, ilvl, folder=None: (wrote.update(bases=bases, ilvl=ilvl), real_write(name, bases, ilvl, d))[1]
a.fl_var.set("Mine"); a.fl_note = mock.MagicMock()
a.vars["g_base"].set("Sapphire Ring"); a.vars["g_ilvl"].set(81)
a._pl_base_pool = lambda: ("Rings", "", None)
a._fl_write()
check(wrote.get("bases") == {"Sapphire Ring"} and wrote.get("ilvl") == 81, wrote)
check(os.path.exists(os.path.join(d, "Mine + RollsOfExile.filter")), "filter copy written")
m.FL.write = real_write
# craft odds window aims at the Craft planner's stats when the Chaos spam stats are for another item type
fams = {f.family: f for f in a.affixes.families("Boots")}
a.vars["item_class"].set("Bows")
a.guide_set("Boots", [(fams["MovementVelocity"], 1, "Must have"), (fams["IncreasedLife"], 2, "Any of"),
                      (fams["FireResistance"], 2, "Any of")], "Tasalian Greaves", "", 1)
a.vars["g_any_need"].set(1)
tg, need = a.odds_targets("Boots")
check([t.family.family for t in tg] == ["MovementVelocity", "IncreasedLife", "FireResistance"] and need == 2,
      ([t.family.family for t in tg], need))
check(tg[0].tiers == ("T1",) and tg[1].tiers == ("T1", "T2"), [t.tiers for t in tg])
check(a.odds_targets("Gloves") == ([], 1), "no stats for another item type")
print(f"ok part 1 ({ok} checks)")

# ---- 8. What can still roll: every orb that fits the item, its hit chance toward the planner's stats, cost per
# hit (estimate), the best next orb, and what can land in each open slot
import poe2_overlay as OV
BOOTS = ("Item Class: Boots\nRarity: Rare\nDoom Tread\nTasalian Greaves\n--------\nItem Level: 82\n--------\n"
         "{ Prefix Modifier \"Hellion's\" (Tier: 1) — Speed }\n35% increased Movement Speed\n")
res = m.AX.analyze_item(BOOTS, a.affixes, a.pool, a.extra)
pool_one = a.pool.with_rune("Boots", "Tasalian Greaves", "")
item = OV.item_from(res, pool_one)
tg, need = a.odds_targets("Boots")                    # MS (must) + life or fire res (any 1) from part 1
ids = [m.AX.target_ids(t) for t in tg]
PRICES = {("Exalted", "Orb"): 0.003, ("Exalted", "Greater"): 0.02, ("Exalted", "Perfect"): 0.5,
          ("Chaos", "Orb"): 0.01, ("Chaos", "Greater"): 0.05, ("Chaos", "Perfect"): None}
sr = OV.still_roll(item, pool_one, 82, a.extra.names, ids, need,
                  lambda o: None if (o["omen"] or o["essence"]) else PRICES.get((o["kind"], o["tier"])))
check(sr["open"] == {"prefix": 2, "suffix": 3}, sr["open"])
kinds = {(o["kind"], o["tier"]) for o in sr["options"]}
check(("Exalted", "Orb") in kinds and ("Chaos", "Orb") in kinds and ("Regal", "Orb") not in kinds, kinds)
check(not any(o["omen"] for o in sr["options"]), "an omen without a price is left out")
ex = next(o for o in sr["options"] if (o["kind"], o["tier"]) == ("Exalted", "Orb"))
check(0 < ex["hit"] < 1 and abs(ex["cost_per_hit"] - 0.003 / ex["hit"]) < 1e-12, ex)
nopr = next(o for o in sr["options"] if (o["kind"], o["tier"]) == ("Chaos", "Perfect"))
check(nopr["cost_per_hit"] is None, "no price: cost unknown, never free")
best = sr["best"]
check(best is not None and best["cost_per_hit"] == min(o["cost_per_hit"] for o in sr["options"]
                                                       if o["cost_per_hit"] is not None and o["hit"]), best)
check(sr["adds_with"] == ("Exalted", "Orb") and sr["adds"]["prefix"] and sr["adds"]["suffix"], sr["adds_with"])
check(abs(sum(r["p"] for s in ("prefix", "suffix") for r in sr["adds"][s]) - 1) < 1e-6, "slot chances add up to 1")
check(any(r["target"] for r in sr["adds"]["suffix"]), "fire res is marked as one of your stats")
check(not any("Movement Speed" in r["text"] for r in sr["adds"]["prefix"]), "a stat already on the item can't land")
# no planner stats for this item type: what can land still shows, but no hit chances and no best orb
sr2 = OV.still_roll(item, pool_one, 82, a.extra.names, [], 1, lambda o: 0.01)
check(sr2["best"] is None and all(o["hit"] is None for o in sr2["options"]) and sr2["adds"]["prefix"], sr2["best"])
check(not any(o["omen"] or o["essence"] for o in sr2["options"]), "no stats chosen: plain orbs only")
# omens with a price: Exalted + Sinistral Exaltation (prefix only) can land life but never fire res
sr4 = OV.still_roll(item, pool_one, 82, a.extra.names, ids, need, lambda o: 0.01)
sin = [o for o in sr4["options"] if o["kind"] == "Exalted" and o["tier"] == "Orb" and o["omen"]
       and o["omen"].startswith("Sinistral")]
plain = next(o for o in sr4["options"] if (o["kind"], o["tier"], o["omen"]) == ("Exalted", "Orb", None))
check(sin and sin[0]["hit"] > plain["hit"] and "Omen of Sinistral Exaltation" in sin[0]["name"],
      (sin[0] if sin else None, plain["hit"]))
check(sr4["options"][0] is sr4["best"], "the table lists the best option first")
# essences: magic -> rare with the guaranteed mod; Perfect on a rare removes a random mod (Crystallisation omens pick
# the side); never when the item already has a mod of that group
ESS = {"Essence of Insulation": {"tier": "Normal", "on": "magic", "classes": {"Boots": [
           ["suffix", "FireResist4", "FireResistance", 36, ["FireResistance"], "+(21-25)% to Fire Resistance", True]]}},
       "Essence of the Body": {"tier": "Normal", "on": "magic", "classes": {"Boots": [
           ["prefix", "IncreasedLife6", "IncreasedLife", 38, ["IncreasedLife"], "+(60-69) to maximum Life", True]]}},
       "Perfect Essence of Testing": {"tier": "Perfect", "on": "rare", "classes": {"Boots": [
           ["suffix", "FireResist6", "FireResistance", 60, ["FireResistance"], "+(31-35)% to Fire Resistance", True]]}}}
any_ms = {mm[1] for mm in pool_one["prefix"] if mm[0] == "MovementVelocity"}
any_fire = {mm[1] for mm in pool_one["suffix"] if mm[0] == "FireResistance"}
MAGIC = BOOTS.replace("Rarity: Rare\nDoom Tread\n", "Rarity: Magic\n")
mres = m.AX.analyze_item(MAGIC, a.affixes, a.pool, a.extra)
mitem = OV.item_from(mres, pool_one)
srm = OV.still_roll(mitem, pool_one, 82, a.extra.names, [any_ms, any_fire], 2, lambda o: 0.01, ESS, "Boots")
ess = {o["essence"]: o for o in srm["options"] if o["essence"]}
check(set(ess) == {"Essence of Insulation"}, ("an essence that can't finish is left out", set(ess)))
check(ess["Essence of Insulation"]["hit"] == 1.0, ess)
check(srm["best"]["essence"] == "Essence of Insulation", srm["best"])
RARE2 = BOOTS + '{ Suffix Modifier "of Renewal" (Tier: 5) — Life }\n6.1(5-7) Life Regeneration per second\n'
r2 = OV.item_from(m.AX.analyze_item(RARE2, a.affixes, a.pool, a.extra), pool_one)
pe = {(o["essence"], o["omen"]): o["hit"] for o in OV.still_roll(r2, pool_one, 82, a.extra.names, [any_ms, any_fire], 2,
                                                                 lambda o: 0.01, ESS, "Boots")["options"] if o["essence"]}
check(abs(pe[("Perfect Essence of Testing", None)] - 0.5) < 1e-9, pe)
check(pe[("Perfect Essence of Testing", "Dextral Crystallisation (removes a suffix)")] == 1.0, pe)
check(not pe.get(("Perfect Essence of Testing", "Sinistral Crystallisation (removes a prefix)")), pe)
FIRE = BOOTS + '{ Suffix Modifier "of the Volcano" (Tier: 2) — Elemental, Fire, Resistance }\n+38(36-40)% to Fire Resistance\n'
r3 = OV.item_from(m.AX.analyze_item(FIRE, a.affixes, a.pool, a.extra), pool_one)
check(not any(o["essence"] for o in OV.still_roll(r3, pool_one, 82, a.extra.names, [any_ms, any_fire], 2,
                                                  lambda o: 0.01, ESS, "Boots")["options"]), "same group: no essence")
# a corrupted or full item: nothing adds
full = dict(item, corrupted=True)
sr3 = OV.still_roll(full, pool_one, 82, a.extra.names, ids, need, lambda o: 0.01)
check(sr3["options"] == [] and sr3["why"], sr3)
# the Item check page shows it (stubbed widgets: the card is filled without errors)
check(getattr(m.App, "_cr_show", None) is not None, "Item check has a What can still roll card")
a.vars["orb_prices"].set("{}")                   # a fresh install: no prices yet -> no best orb, and it says so
a.cr_box = mock.MagicMock()
a.check_text(BOOTS)
check(a.__dict__.get("cr_last") is not None and a.cr_last["best"] is None, "no prices: no best orb")
a.vars["orb_prices"].set(json.dumps({"exalted orb": 0.004, "greater exalted orb": 0.02, "perfect exalted orb": 0.4,
                                     "chaos orb": 0.03, "greater chaos orb": 0.1, "perfect chaos orb": 0.6}))
a.check_text(BOOTS)
cr = a.__dict__.get("cr_last")
check(isinstance(cr, dict) and cr["best"] is not None and cr["open"] == {"prefix": 2, "suffix": 3}, cr)
a.check_text("Item Class: Waystones\nRarity: Rare\nX\nWaystone (Tier 15)\n--------\n")
check(a.__dict__.get("cr_last") is None, "nothing to roll for a waystone in this card")
print(f"ok part 2 ({ok} checks)")

# ---- 9. Waystone check: a copied waystone against your Search regex choices (no-go mods, wanted mods, minimums)
import poe2_tools as TL
W = a.mapmods["Waystones"]
NOGO, WANT = "suffix|MapPlayerRecoveryRate|", "prefix|MapMonsterAdditionalProjectiles|"
WAY = ("Item Class: Waystones\nRarity: Rare\nDread Roads\nWaystone (Tier 15)\n--------\nWaystone Tier: 15\n"
       "Item Rarity: +52%\nPack Size: +9%\nWaystone Drop Chance: +40%\n--------\nItem Level: 79\n--------\n"
       "Monsters fire 3 additional Projectiles\nMonsters deal 20% of Damage as Extra Cold\n")
BAD = WAY + "Players have 30% less Recovery Rate of Life and Energy Shield\n"
r = TL.waystone_check(W, WAY, [WANT], [NOGO], False, {"rarity": 40, "pack": 0, "waystones": 0})
check(r["tier"] == 15 and r["verdict"] == "run" and not r["nogo"] and r["totals"]["rarity"] == 52, r)
check([x["status"] for x in r["lines"] if x["key"] == WANT] == ["want"], r["lines"])
r = TL.waystone_check(W, BAD, [WANT], [NOGO], False, {"rarity": 40})
check(r["verdict"] == "reroll" and [x["key"] for x in r["nogo"]] == [NOGO], r)
check(TL.waystone_check(W, BAD + "--------\nCorrupted\n", [WANT], [NOGO], False, {})["verdict"] == "skip", "corrupted + no-go")
r = TL.waystone_check(W, WAY, [WANT], [NOGO], False, {"rarity": 80})
check(r["verdict"] == "reroll" and r["short"] == {"rarity": 28}, r["short"])
check(TL.waystone_check(W, WAY + "--------\nCorrupted\n", [WANT], [NOGO], False, {"rarity": 80})["verdict"] == "as_is",
      "corrupted, only short: run it as it is")
r = TL.waystone_check(W, WAY, [], [], False, {})
check(r["verdict"] is None and r["lines"], "no choices yet: no verdict, mods still listed")
# the Item check page: a waystone shows the WAYSTONE CHECK card with your Search regex choices
a.rx_sel["Waystones"] = {NOGO: "avoid", WANT: "want"}
a.vars["rx_min_rarity"].set(40)
a.check_text(BAD)
wc = a.__dict__.get("wc_last")
summary = a.chk_sum.config.call_args.kwargs.get("text", "")
check("Advanced Mod Descriptions" not in summary and "No tier data" not in summary, ("waystone: no tier hints", summary))
check(isinstance(wc, dict) and wc["verdict"] == "reroll", wc)
geo = []
real_top = m.tk.Toplevel
class PopTop(real_top):
    def geometry(self, g=None):
        geo.append(g)
m.tk.Toplevel = PopTop
a.vars["check_popup"].set(True)
a.check_text(BAD, popup=True)                     # F6 on a waystone with a no-go mod: the popup must open
m.tk.Toplevel = real_top
check(geo and geo[-1].startswith("+"), ("popup placed at the mouse", geo))
a.check_text(BOOTS)
check(a.__dict__.get("wc_last") is None, "gear: no waystone card")
print(f"ok part 3 ({ok} checks)")

# ---- 10. Craft luck card: how lucky a finished craft was against the estimate, and a Discord-ready text
import poe2_luck as LK
check(LK.geometric_share(0.1, 5) == (0.9 ** 5, 1 - 0.9 ** 4), "share of crafters needing more than 5 uses, and fewer")
check(LK.geometric_share(0, 5) is None and LK.geometric_share(0.1, 0) is None, "no estimate: no share")
check(LK.sample_share([1, 2, 3, 4], 2, 3.5) == (3 / 6, 3 / 6) and LK.sample_share([1, 2, 3, 4], 2, 3) == (3 / 6, 2 / 6), "simulated crafts costing more (2 failed runs count as more), and less")
check(LK.sample_share([], 0, 1.0) is None, "no simulation: no share")
check(LK.share_text((0.823, 0.1)) == "luckier than 82% of crafts like it" and
      LK.share_text((0.05, 0.949)) == "unluckier than 95% of crafts like it", (LK.share_text((0.823, 0.1)), LK.share_text((0.05, 0.949))))
# those who needed exactly as many are no luckier ones: a hit with the first orb read "unluckier than 90%" (until 0.23.0), and nobody can be luckier than that
for p in (.9, .67, .5, .3, .01):
    n = 40000; many = [k for k in range(1, 2000) for _ in range(round(n * p * (1 - p) ** (k - 1)))]; res = {"mean": sum(many) / len(many), "runs": many, "cut": []}
    for share in (LK.run_share(res, 1), LK.geometric_share(p, 1)):
        check(share[1] == 0 and LK.share_text(share) == f"luckier than {min(99, round((1 - p) * 100))}% of crafts like it", (p, share, LK.share_text(share)))
    used = max(1, round(1 / p)); more, fewer = LK.run_share(res, used); check(abs(more - (1 - p) ** used) < 0.01 and abs(fewer - 1 + (1 - p) ** (used - 1)) < 0.01, (p, used, more, fewer))
check(LK.share_text((0.45, 0.4)).startswith("luckier than 45%") and LK.share_text((0.4, 0.45)).startswith("unluckier than 45%") and LK.share_text((0.001, 0.0)) == "" and LK.share_text(None) == "", "it nearly always works at once: no luck in that")
card = LK.card("Doom Tread  ·  Tasalian Greaves", "Hit in 14 Chaos Orbs", "Average: 27 (estimate)", (0.823, 0.16))
txt = LK.discord_text(card)
check("Hit in 14 Chaos Orbs" in txt and "82%" in txt and "(estimate)" in txt and "Rolls of Exile" in txt
      and "github.com/Tooshort14/RollsOfExile" in txt, txt)
check(LK.discord_text(LK.card("X", "Done", "", None)).count("luck") == 0, "no share: no luck line")
check([LK.share_text(x).split()[2] for x in ((0.998, 0), (0.002, 0.998), (1.0, 0))] == ["99%"] * 3, "nobody is luckier than 100%")
# Full edition: a Chaos spam hit opens the card with the run's orbs and the estimate
shown = []
a._luck_show = lambda c: shown.append(c)
a._est_res = {"mean": 27.0, "hits": 40, "capped": 1, "cut": [9], "runs": [27] * 40, "own": False}   # some tries cut off
a.vars["dry_run"].set(False)
a.run_started = None
a._luck_after_chaos(14, "MATCH FOUND")
check(shown and shown[-1]["headline"] == "Hit in 14 Chaos Orbs" and abs(shown[-1]["share"][0] - (1 - 1 / 27) ** 14) < 1e-9,
      shown[-1] if shown else None)
n0 = len(shown)
a._luck_after_chaos(30, "STOPPED")
check(len(shown) == n0, "no card when it didn't hit")
# the live helper counts each changed item as one use of the orb it told you to use; done = card from the route
from types import SimpleNamespace as NS
sess = m.LuckSession(price=lambda n: {"Exalted Orb": 0.004, "Chaos Orb": 0.02}.get(n), base_div=0.5)
sess.saw("item A", ["Exalted Orb"])
sess.saw("item A", ["Exalted Orb"])                # the same copy twice: not a use
sess.saw("item B", ["Chaos Orb"])                  # changed: one Exalted Orb was used
sess.saw("item C", [])                             # changed: one Chaos Orb
check(sess.uses == 2 and abs(sess.spent - (0.5 + 0.004 + 0.02)) < 1e-12 and not sess.unknown, vars(sess))
R = NS(costs=[0.3, 0.6, 1.0, 2.0], runs=5, done=4, mean_cost=lambda: 1.2)
c = sess.card("Doom Tread", R)
check(c["share"] == LK.sample_share([0.3, 0.6, 1.0, 2.0], 1, 0.524) and "2 uses" in c["headline"], c)
sess2 = m.LuckSession(price=lambda n: None, base_div=0.0)
sess2.saw("a", ["Mystery Orb"]); sess2.saw("b", [])
check(sess2.card("X", R)["share"] is None and sess2.unknown == {"Mystery Orb"}, "unknown price: no luck figure")
print(f"ok part 4 ({ok} checks)")

# ---- 11. Home: crafting first (tiles and the stat strip)
check([n for n, _d in a.HOME_TILES][:2] == ["Craft planner", "Item check"], a.HOME_TILES)
check([n for n, _d in a.SAFE_TILES][:2] == ["Craft planner", "Item check"], a.SAFE_TILES)
check(all(n in m.NAV_PAGES for n, _d in a.HOME_TILES + a.SAFE_TILES), "every tile opens a page")
check(not any(n in m.SAFE_HIDDEN for n, _d in a.SAFE_TILES), "Safe tiles only show Safe pages")
check("what can still roll" in dict(a.HOME_TILES)["Item check"].lower(), dict(a.HOME_TILES)["Item check"])
check(set(a.home_stats) == {"orb", "waystone", "maps", "last"}, set(a.home_stats))
for k in a.home_stats:
    a.home_stats[k] = mock.MagicMock()
a.cr_last = {"best": {"name": "Greater Exalted Orb", "hit": 0.07}}
a.wc_last = {"verdict": "reroll"}
a._home_tick()
check(a.home_stats["orb"].config.call_args.kwargs["text"] == "Greater Exalted Orb", "best next orb on Home")
check(a.home_stats["waystone"].config.call_args.kwargs["text"] == "Reroll it", "last waystone verdict on Home")
print(f"ok part 5 ({ok} checks)")
