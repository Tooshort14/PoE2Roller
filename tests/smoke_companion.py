# Crafting companion release (2026-12-20): GGG's notice, the live helper reading once per key press, honest Safe
# wording, removed pages and keys, What can still roll, Waystone check, the craft luck card, the new Home tiles.
# Stubbed tkinter (smoke_chaos's harness), no game, no network. Run: python tests/smoke_companion.py
import os, inspect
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
check(set(m.SAFE_HIDDEN) >= set(m.AUTO_PAGES) | {"Custom route", "Net worth"}, "Safe hides Net worth and Custom route")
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
check(os.path.exists(os.path.join(d, "Mine + PoE2Roller.filter")), "filter copy written")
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
check(set(m.SAFE_HIDDEN) >= set(m.AUTO_PAGES) | {"Custom route", "Net worth"}, "Safe hides Net worth and Custom route")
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
check(os.path.exists(os.path.join(d, "Mine + PoE2Roller.filter")), "filter copy written")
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
