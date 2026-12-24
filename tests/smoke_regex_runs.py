# "My regex" on the three rollers: the goal card, the saved list and the runs, with a stubbed window and fake games.
# The engine itself (reading, matching, odds) is tested in smoke_regex.py. Run: python tests/smoke_regex_runs.py
import json, os, queue, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "smoke_transaug.py")
exec(open(__file__, encoding="utf-8").read().split("def run(targets")[0])       # the stubs, the app and the Inv game
_tools = open(os.path.join(HERE, "smoke_tools.py"), encoding="utf-8").read()
import poe2_regex as RX
AX = m.AX
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


def drain():
    out = []
    while True:
        try:
            out.append(a.q.get_nowait())
        except queue.Empty:
            return out


def status(kind):
    c = a.views[kind]["status_lbl"].config.call_args_list, a.views[kind]["detail_lbl"].config.call_args_list
    return tuple(next((x[1]["text"] for x in reversed(l) if "text" in x[1]), "") for l in c)


import tempfile
m.CONFIG_FILE = os.path.join(tempfile.mkdtemp(), "config.json")           # nothing of this test stays in the settings
a = m.App()
a.clog.enabled = False
a._sleep = lambda ms: None                    # the fake games answer at once
m.send_copy = lambda *hold: pg.hotkey("ctrl", "alt", "c")
m.COST_ORBS = 400_000                         # the cost of the goals here needs far fewer

# ---------------------------------------------------------------- the switch and the card
check(set(a.rxg) == {"chaos", "ta", "wr"}, "a card on each roller")
check(all(m.DEFAULTS[f"{k}_goal"] == "stats" and m.DEFAULTS[f"{k}_rx"] == "" for k in a.rxg), "picking stats stays the default")
g, t, w = a.rxg["chaos"], a.rxg["ta"], a.rxg["wr"]
check(not g.on() and g.goal() is None, "off: the picked stats are the goal")
a.vars["chaos_goal"].set("regex")
g.mode_changed()
check(g.on(), "on")
for k, v in dict(orb_x=10, orb_y=20, item_x=300, item_y=400).items():
    a.vars[k].set(v)
g.set_text("")
check(not a._ready_check() and status("chaos")[0] == "NO REGEX", status("chaos"))
g.set_text('"(abc"')
check(not a._ready_check() and status("chaos")[0] == "BROKEN REGEX" and ")" in status("chaos")[1], status("chaos"))
g.refresh(now=True)
check(g.status == "broken" and "missing" in g.cost and not g.shown, (g.status, g.cost, g.shown))

# recognized stats, their odds and the cost
a.vars["est_chaos_tier"].set("Normal")
a.vars["orb_prices"].set("{}"); a.vars["chaos_per_div"].set("50"); a.vars["ex_per_chaos"].set("10")
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
g.set_text('"1(5[5-9]|[67]\\d)\\(.*ed physical damage$" "y: r"')
check(a._ready_check(), "a good regex can start")
g.refresh(now=True)
check(g.status == "exact" and len(g.shown) == 2, (g.status, g.shown))
check(g.shown[0]["mark"] == "ok" and "Physical Damage" in g.shown[0]["text"] and g.shown[0]["chance"].startswith("1 in "),
      g.shown[0])
bow, base = a.pool.data["Bows"]["Fanatic Bow"], "Fanatic Bow"
phys = AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1", "T2"))
per = AX.odds_per_orb(bow, phys.family, phys.tiers)
check(g.shown[0]["chance"] == f"1 in {1 / per:,.0f}", g.shown[0]["chance"])
check(abs(g.mean * per - 1) < 0.25, ("one stat: 1 / its chance per orb", g.mean, 1 / per))
check(g.cost.startswith("≈ ") and "Chaos (estimate)" in g.cost and "9 in 10 within" in g.cost and "Divine" in g.cost, g.cost)
check("2 of 2" in g.found, g.found)
# lines a base always has (real items, 22 Dec 2026), and one it has only at some of its numbers
for cls, name, text, state, words in (("Sceptres", "Rattling Sceptre", "minion", "done", "Always there: Grants Skill: Level # Skeletal Warrior"),
                                      ("Belts", "Heavy Belt", '"charm slot"', "done", "Always there: Has # Charm Slot"),
                                      ("Belts", "Heavy Belt", '"[23] charm"', "none", "only some of these items have it"),
                                      ("Rings", "Sapphire Ring", '"(3\\d|4\\d)% to cold"', "unknown", "to Cold Resistance")):
    a.vars["chaos_rx_cls"].set(cls); a.vars["chaos_rx_base"].set(name)
    g.set_text(text)
    g.refresh(now=True)
    check(g.status == state and words in g.shown[0]["text"], (text, g.status, g.cost, g.shown))
# no base chosen: every kind of base is tried before the card says that nothing fits
old_level = a.vars["est_ilvl"].get()
for cls, text, level in (("Body Armours", '"energy shield" "enveloped"', 60), ("Two Hand Swords", '"!str" "adds.*fire"', 82)):
    a.vars["chaos_rx_cls"].set(cls); a.vars["chaos_rx_base"].set(""); a.vars["est_ilvl"].set(level)
    g.set_text(text)
    t0 = time.perf_counter()
    g.refresh(now=True)
    check(g.status == "exact" and g.base_used, (cls, text, g.status, g.cost, g.base_used))
a.vars["est_ilvl"].set(old_level)
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
g.set_text('"of acclaim" "!dex"')
g.refresh(now=True)
check(g.status == "exact" and len(g.shown) == 3 and "2 of 2" in g.found and "reduced Attribute Requirements" in g.shown[2]["text"]
      and "163 Dex" in g.shown[2]["note"] and g.shown[2]["chance"], (g.found, g.shown))
g.set_text('"1(5[5-9]|[67]\\d)\\(.*ed physical damage$" "y: r" "zzz"')
g.refresh(now=True)
check(g.status == "atleast" and g.cost.startswith("At least ≈ ") and "2 of 3" in g.found, (g.cost, g.found))
check(g.shown[2]["mark"] == "unknown" and "zzz" in g.shown[2]["text"] and "isn't recognized" in g.shown[2]["text"], g.shown[2])
g.set_text('"merciless|zzz"')
g.refresh(now=True)
check(g.status == "unknown" and g.cost.lower().startswith("cost unknown") and g.mean is None, g.cost)
check("zzz" in g.shown[0]["unknown"], g.shown[0])
g.set_text('"merciless" "to maximum energy shield"')
g.refresh(now=True)
check(g.status == "never" and g.mean is None and g.shown[1]["mark"] == "never" and "can't roll" in g.shown[1]["text"], g.shown)
check(g.cost == "This regex can never match this item.", ("the reason is in the list, so it isn't said twice", g.cost))
g.set_text('"merciless" "of the sharpshooter|adds.*cold" "adds.*fire" "adds.*light" "adds.*phys"')
g.refresh(now=True)
check(g.status == "never" and "can't all be on one item" in g.cost and all(x["mark"] == "ok" for x in g.shown),
      ("no single part is to blame: the line under the list says why", g.cost))
# a new player has no item type yet: the app finds the types the regex fits instead of saying it can never match
last = lambda w_: next((c[1]["text"] for c in reversed(w_.config.call_args_list) if "text" in c[1]), "")
a.vars["chaos_rx_cls"].set(""); a.vars["chaos_rx_base"].set("")
g.set_text('"s: (am|ri)" "\\+[23] to level of all proj"'); g.refresh(now=True)
check(g.status == "exact" and g.rec.cls == "Amulets" and "Amulets" in g.found and "item level 82" in g.found, (g.status, g.found))
check(a.vars["chaos_rx_cls"].get() == "" and g.cls_var.get() == "Auto", "still on Auto for the next regex")
g.set_text('"m life" "fire res"'); g.refresh(now=True)
check(g.status == "types" and g.mean is None and not g.shown and g.cost.startswith("This fits 12 item types (Amulets, ")
      and "choose one" in g.cost.lower(), (g.status, g.cost))
g.set_text('"zzz" "yyy"'); g.refresh(now=True)
check(g.status == "types" and "never" not in g.cost and "zzz" in g.cost, ("nothing in it is known", g.cost))
g.set_text('"merciless" "to maximum life"'); g.refresh(now=True)
check(g.status == "types" and "No item type" in g.cost, ("no type can have both", g.cost))
# the odds' own settings: item level and the kind of Chaos Orb, shared with the stats window
g._cls_picked("Bows")
check(a.vars["chaos_rx_cls"].get() == "Bows", "picked by hand")
g.set_text('"merciless"'); g.refresh(now=True)
normal = g.mean
a.vars["est_chaos_tier"].set("Perfect"); g.refresh(now=True)
check("Perfect Chaos" in g.cost and g.mean < normal / 2, (g.cost, normal))
a.vars["est_chaos_tier"].set("Orb"); a.vars["est_ilvl"].set(70); g.refresh(now=True)
check(g.status == "never" and "item level 70" in g.cost, ("Merciless needs item level 82", g.cost))
a.vars["est_ilvl"].set(82)
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
# a part to keep out that isn't known is marked, and the cost can only be higher
g.set_text('"merciless" "!zzz"'); g.refresh(now=True)
check(g.cost.startswith("At least ") and g.shown[1]["mark"] == "unknown" and "1 of 2" in g.found, (g.cost, g.shown[1], g.found))
# a type nobody has roll weights for: a best case, never an average to be lucky against
a.vars["chaos_rx_cls"].set("Traps"); a.vars["chaos_rx_base"].set("")
check(not a.pool.is_weighted("Traps", next(iter(a.pool.data["Traps"]))), "still no weights for traps")
g.set_text('"increased critical hit chance"'); g.refresh(now=True)
check(g.status == "exact" and g.cost.startswith("Best case ") and g.mean is None, (g.status, g.cost, g.mean))
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
# nearly every rare has it already
g.set_text('"adds|increased|accuracy|life|mana|level of|to dex|attribute|bonus|chance to"'); g.refresh(now=True)
check(g.status == "exact" and "almost any" in g.cost.lower() and "can't" not in g.cost.lower(), g.cost)
# the tags the game puts above mods are part of the odds; a tag nobody has seen on an item is said once, under the list
a.vars["chaos_rx_cls"].set("Rings"); a.vars["chaos_rx_base"].set("Sapphire Ring")
g.set_text('"fi.+res" "life" "!cold"'); g.refresh(now=True)
check(g.tag_note == "" and g.status == "never" and "Cold Resistance" in g.shown[2]["text"], ("a Sapphire Ring keeps its cold", g.shown[2]))
a.vars["chaos_rx_base"].set("Ruby Ring")
g.set_text('"\\d.*life" "!cold"'); g.refresh(now=True)
check(g.tag_note == "" and g.status == "exact" and "Cold" in g.shown[1]["text"], (g.tag_note, g.status, g.shown[1]))
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
g.set_text('"merciless" "!attack"'); g.refresh(now=True)
check(g.status == "never", ("T1 physical is an Attack mod", g.status, g.cost))
g.set_text('"to dexterity" "!^\\{.*attack"'); g.refresh(now=True)
check(g.status == "atleast" and '"!^\\{.*attack"' in g.tag_note and "stop sooner" not in g.tag_note, (g.status, g.tag_note))
g.set_text('"^\\{.*attack"'); g.refresh(now=True)
check(g.status == "unknown" and "stop sooner" in g.tag_note, (g.status, g.tag_note))

# the item's own lines ("Physical Damage: 45-75") are searched too: a ! part that hits one can never match, and a part that
# is there anyway asks for nothing
g.set_text('"attack speed" "!phys"'); g.refresh(now=True)
check(g.status == "never" and g.shown[1]["mark"] == "never" and "Physical Damage: 45-75" in g.shown[1]["text"] and g.mean is None,
      (g.status, g.shown))
g.set_text('"merciless"'); g.refresh(now=True)
alone = g.mean
g.set_text('"merciless" "crit"'); g.refresh(now=True)
check(g.status == "exact" and 0.6 < g.mean / alone < 1.6, ("no crit mod is rolled for: that would be 1.8 times", g.mean, alone))
check("Critical Hit Chance: 6.50%" in g.shown[1]["text"] and "Every Fanatic Bow" in g.shown[1]["note"] and g.shown[1]["chance"] == "",
      ("and the card says why", g.shown[1]))
g.set_text('"crit"'); g.refresh(now=True)
check(g.status == "done" and g.mean is None, (g.status, g.cost))
# on Auto that isn't an answer: other types have to roll it
a.vars["chaos_rx_cls"].set(""); a.vars["chaos_rx_base"].set("")
g.set_text('"crit"'); g.refresh(now=True)
check(g.status == "types" and "Amulets" in g.cost and "Choose one" in g.cost, (g.status, g.cost))
g.set_text('"s: bow" "crit"'); g.refresh(now=True)
check(g.status == "done" and g.rec.cls == "Bows", ("only bows fit, and all of them match", g.status, g.cost))
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
# the regex asks for another item level than the box says
g.set_text('"merciless" "ilvl: 75"'); g.refresh(now=True)
check(g.status == "never" and "75" in g.shown[1]["text"] and "82" in g.shown[1]["text"], (g.status, g.shown[1]))
g.set_text('"m life"'); g.refresh(now=True)
# which base the odds are for
check(g._base_label() == "Fanatic Bow", g._base_label())
a.vars["chaos_rx_base"].set(""); g.base_changed(); g.refresh(now=True)
check(g._base_label() in ("Any base", f"Like {g.base_used}") and g.base_used, g._base_label())
a.vars["chaos_rx_cls"].set("Body Armours"); g.set_text('"m life"'); g.refresh(now=True)
check(g._base_label() == f"Like {g.base_used}" and g.base_used, ("bases with different mods: it says which one", g._base_label()))
a.vars["chaos_rx_cls"].set("Amulets"); g.refresh(now=True)
check(g._base_label() == "Any base", ("the usual amulets roll the same mods", g._base_label()))
g.set_text('"m life" "m mana" "to maximum energy shield" "increased maximum energy shield"')
g.refresh(now=True)
check(g.status == "exact" and g._base_label() == "Like Enriched Bloodstone Amulet", ("its own life leaves 3 prefixes to roll", g.base_used))
g.set_text('"increased maximum life" "increased maximum mana" "to accuracy" "increased maximum energy shield"')
g.refresh(now=True)
check(g.status == "exact" and g._base_label() == "Like Enriched Bloodstone Amulet", ("1.0.1's new amulet has the life itself", g.base_used))
g.set_text('"increased spell damage" "increased maximum mana" "to accuracy" "increased maximum energy shield"')
g.refresh(now=True)
check(g.status == "exact" and a.pool.slots("Amulets", g.base_used)[0] > 3 and g._base_label() == f"Like {g.base_used}",
      ("4 prefixes need one of the bases with room for them", g.base_used, g.status, g.cost))
a.vars["chaos_rx_cls"].set("Bows"); a.vars["chaos_rx_base"].set("Fanatic Bow")
# a tip with nothing to say stays closed
from unittest import mock
with mock.patch.object(m.tk, "Toplevel") as top:
    tip = m.Tooltip(mock.MagicMock(), "")
    tip.show(event=1)
    check(not top.called and tip.tip is None, "no empty tooltip box")
    tip.text = "now it has something to say"
    tip.show(event=1)
    check(top.called, "a tooltip with text opens")
g.set_text('"y: r"')
g.refresh(now=True)
check(g.status == "done" and "already" in g.cost, g.cost)

# ---------------------------------------------------------------- Chaos spam
HEAD = "Item Class: Bows\nRarity: Rare\nDoom Song\nFanatic Bow\n--------\nItem Level: 82\n--------\n"
LOW = '{ Prefix Modifier "Heavy" (Tier: 8) — Damage }\n45(40-49)% increased Physical Damage\n'
MID = '{ Prefix Modifier "Tyrannical" (Tier: 2) — Damage }\n160(155-169)% increased Physical Damage\n'
TOP = '{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage\n'
FAST = '{ Suffix Modifier "of Renown" (Tier: 2) — Speed }\n15(14-16)% increased Attack Speed\n'
DEXT = '{ Suffix Modifier "of the Mongoose" (Tier: 8) — Attribute }\n+7(5-8) to Dexterity\n'
ORB, ITEM = (10, 20), (300, 400)


class Bench:
    """One stack of Chaos Orbs and one item; each orb brings the next roll."""

    def __init__(s, rolls, stack=20, head=HEAD):
        s.rolls, s.stack, s.head, s.i, s.n, s.held, s.at, s.mouse = rolls, stack, head, 0, 0, False, (0, 0), (0, 0)

    def click(s, b):
        if s.at == ORB and b == "right":
            s.held = s.stack > 0
        elif s.at == ITEM and b == "left" and s.held:
            s.stack -= 1; s.n += 1; s.i = min(s.i + 1, len(s.rolls) - 1); s.held = False

    def copy(s):
        if s.at == ORB and s.stack > 0:
            clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: {s.stack}/20\n"
        elif s.at == ITEM:
            clip["t"] = s.head + s.rolls[s.i]


def move(x, y, **k):
    GAME.mouse = GAME.at = (x, y)


pg.moveTo = move


def chaos(text, rolls, head=HEAD, **over):
    global GAME
    GAME = Bench(rolls, head=head)
    g.set_text(text)
    cfg = dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=10, stall_limit=3, action_ms=1,
               copy_ms=1, need=1, dry_run=False, orb_name="Chaos Orb")
    cfg.update(over)
    a.stop_event.clear(); a.pause_event.clear(); drain()
    a._run(cfg, [g.goal()])
    msgs = drain()
    return next(x for x in msgs if x[0] == "done"), msgs


a.vars["dry_run"].set(False)
done, msgs = chaos('"1[67]\\d\\(.*phys"', [LOW, LOW + FAST, MID + FAST, TOP])
check(done[2] == "MATCH FOUND" and done[1] == 2 and GAME.n == 2, done)
check("+160% increased Physical Damage" in done[4] or "160% increased Physical Damage" in done[4], done[4])
done, _ = chaos('"1[67]\\d\\(.*phys" "attack speed"', [LOW + DEXT, TOP + DEXT, MID + FAST])
check(done[2] == "MATCH FOUND" and GAME.n == 2, ("both parts at once", done))
done, _ = chaos('"tier: 1\\)" "!speed"', [LOW, TOP + FAST, TOP])
check(done[2] == "MATCH FOUND" and GAME.n == 2, ("a part to keep out", done))
done, _ = chaos('"phys"', [LOW, TOP])
check(done[2] == "MATCH FOUND" and GAME.n == 0 and "already matches" in done[4] and "Nothing was used" in done[4], done)
done, _ = chaos('"s: ri" "phys"', [LOW, TOP])
check(GAME.n == 0 and done[2] == "CAN'T MATCH" and "Item Class: Bows" in done[4], done)
done, _ = chaos('"m level: 8[5-9]" "merciless"', [LOW, TOP])
check(GAME.n == 0 and done[2] == "CAN'T MATCH" and "82" in done[4], done)
done, _ = chaos('"1[67]\\d\\(.*phys"', [LOW, LOW, LOW], max_chaos=4, stall_limit=9)
check(GAME.n == 4 and done[2] == "STOPPED", ("the most orbs still counts", done))
# a part the app doesn't know: the first Start uses nothing and says so, the second one rolls
done, _ = chaos('"merciless" "zzz"', [LOW, TOP, MID], max_chaos=2)
check(GAME.n == 0 and done[2] == "CHECK THE REGEX" and "zzz" in done[4] and "Start again" in done[4], done)
done, _ = chaos('"merciless" "zzz"', [LOW, TOP, MID], max_chaos=2)
check(GAME.n == 2 and done[2] == "STOPPED", ("started again: it rolls", done))
done, _ = chaos('"merciless" "yyy"', [LOW, TOP, MID], max_chaos=2)
check(GAME.n == 0, "another regex asks again")
done, _ = chaos('"1[67]\\d\\(.*phys"', [LOW, TOP], dry_run=True)
check(GAME.n == 0 and done[2] == "DRY RUN DONE", ("a dry run uses nothing", done))
done, _ = chaos('"1[67]\\d\\(.*phys"', [LOW, TOP], head=HEAD.replace("Rarity: Rare", "Rarity: Magic"))
check(GAME.n == 0 and done[2] == "NOT RARE", done)
# goals no orb can reach: the run stops before the first one
for text, rolls, label, words in (
        ('"attack speed" "!phys"', [LOW, FAST], "CAN'T MATCH", "Physical Damage"),
        ('"increased phys" "attack speed" "to dexterity"', [LOW + FAST, TOP + FAST], "CHECK THE REGEX", "2 mods"),
        ('"merciless"', [LOW + "--------\nCorrupted\n", TOP], "CORRUPTED", "corrupted")):
    done, _ = chaos(text, rolls, head=HEAD.replace("--------\nItem Level", "Physical Damage: 45-75\n--------\nItem Level", 1))
    check(GAME.n == 0 and done[2] == label and words in done[4], (text, done))
# an item the character can't use: the game puts a sentence where its name belongs
LOCKED = HEAD.replace("Rare\n", "Rare\nYou cannot use this item. Its stats will be ignored\n--------\n")
done, _ = chaos('"1[67]\\d\\(.*phys"', [LOW, LOW + FAST, TOP], head=LOCKED)
check(done[2] == "MATCH FOUND" and GAME.n == 2, ("rolled like any other", done))
done, _ = chaos('"cannot use|merciless"', [LOW, TOP], head=LOCKED)
check(GAME.n == 1, ("the sentence isn't a stat", done))
done, _ = chaos('"doom song"', [LOW, TOP], head=LOCKED)
check(done[2] == "MATCH FOUND" and GAME.n == 0, ("and the name is found", done))
# the item is matched as copied, not in the English translation of another client
old_tr = a._tr
def in_english(text):
    english = text.replace("Zustand", "increased Physical Damage"); a.__dict__.setdefault("_raws", {})[english] = text
    return english
a._tr = in_english
done, _ = chaos('"17\\d\\(.*zustand"', [LOW.replace("increased Physical Damage", "Zustand"),
                                       TOP.replace("increased Physical Damage", "Zustand")])
check(done[2] == "CHECK THE REGEX", ("a German stat isn't in the app's list", done))
done, _ = chaos('"17\\d\\(.*zustand"', [LOW.replace("increased Physical Damage", "Zustand"),
                                       TOP.replace("increased Physical Damage", "Zustand")])
check(done[2] == "MATCH FOUND" and GAME.n == 1, ("but the game's own text matches", done))
a._tr = old_tr

# Start: the run gets the regex, the log and the craft log say what it is, and the picked stats' estimate stays out
cap = {}


class NoThread:
    def __init__(s, target=None, args=(), daemon=None): cap["args"] = args; cap["target"] = target
    def start(s): pass
    def is_alive(s): return False


_thread = m.threading.Thread
a.clog.start_run = lambda *x: cap.__setitem__("clog", x)
a.set_targets("Bows", [phys], "Fanatic Bow", {"mean": 7.0, "median": 5, "p90": 16, "capped": 0, "hits": 600})
g.set_text('"1[67]\\d\\(.*phys"')
g.refresh(now=True)
m.threading.Thread = NoThread
try:
    a._launch()
finally:
    m.threading.Thread = _thread
check(isinstance(cap["args"][1][0], RX.Goal) and cap["args"][0]["need"] == 1, cap["args"])
check(cap["clog"][0] == "Chaos spam" and cap["clog"][1] == "Bows" and "1[67]" in cap["clog"][3] and cap["clog"][5] == g.mean,
      cap["clog"])
shown = []
a._luck_show = shown.append
a._luck_after_chaos(3, "MATCH FOUND")
check(shown and f"{AX.about(g.mean, g.res['hits']):,}" in shown[-1]["sub"], ("the luck card uses this regex's average", shown[-1:]))
check(shown[-1]["share"] == m.LK.run_share(g.res, 3) is not None, ("and the tries behind it", shown[-1]))
g.set_text('"1[67]\\d\\(.*phys" "zzz"')
g.refresh(now=True)
m.threading.Thread = NoThread
try:
    a._launch()
finally:
    m.threading.Thread = _thread
check(cap["clog"][5] == "", ("an unknown cost isn't logged as one", cap["clog"]))
a._luck_after_chaos(3, "MATCH FOUND")
check(shown[-1]["share"] is None and "Average" not in shown[-1]["sub"], shown[-1])
a.vars["chaos_goal"].set("stats")
m.threading.Thread = NoThread
try:
    a._launch()
finally:
    m.threading.Thread = _thread
check(cap["args"][1] == [phys] and cap["clog"][5] == 7.0, "back to picked stats: as before")
a.vars["chaos_goal"].set("regex")

# the card was set to rings but the item is a bow: the luck card and the craft log go by the bow, never by the rings
a.clog = m.CL.CraftLog(tempfile.mkdtemp())
a.vars["craft_log"].set(True)
a.vars["chaos_rx_cls"].set("Rings"); a.vars["chaos_rx_base"].set("")
g.item = None
g.set_text('"accuracy rating"')
g.refresh(now=True)
rings = g.mean
m.threading.Thread = NoThread
try:
    a._launch()
finally:
    m.threading.Thread = _thread
check(a.clog.run["item_class"] == "Rings" and a.clog.run["estimate"] == rings, a.clog.run)
drain(); a.q.put(("rx_item", "chaos", HEAD + LOW + FAST)); a._poll()
check((a.clog.run["item_class"], a.clog.run["base"], a.clog.run["estimate"]) == ("Bows", "Fanatic Bow", ""), a.clog.run)
a._luck_after_chaos(3, "MATCH FOUND")
check(shown[-1]["share"] is None and "Fanatic Bow" in shown[-1]["title"] and "Average" not in shown[-1]["sub"],
      ("no average until the bow's own is worked out", shown[-1]))
g.refresh(now=True)
check(g.mean and g.mean != rings and a.clog.run["estimate"] == g.mean, (a.clog.run, g.mean, rings))
a._luck_after_chaos(3, "MATCH FOUND")
check(f"{AX.about(g.mean, g.res['hits']):,}" in shown[-1]["sub"], shown[-1])
a.clog.run = None
a.clog = m.CL.CraftLog(tempfile.mkdtemp(), enabled=False)

# the stack turns out to be another kind of Chaos Orb than the cost was for: the cost changes with it
a.vars["est_chaos_tier"].set("Orb")
a._run_rx = {"kind": "chaos", "text": g.text(), "item": None, "mean": 500.0, "base": "", "cls": "Bows"}
drain(); a.q.put(("chaos_tier", "Perfect")); a._poll()
check(a.vars["est_chaos_tier"].get() == "Perfect" and a._run_rx["mean"] is None, a._run_rx)
a.vars["est_chaos_tier"].set("Orb")
names = {}
a._orb_ready = lambda x, y, cfg, want="": names["now"]
a._apply_orb = lambda *x, **k: None
for name, tier in (("Perfect Chaos Orb", "Perfect"), ("Greater Chaos Orb", "Greater"), ("Chaos Orb", None), ("Orbe du chaos", None)):
    names["now"] = name; drain()
    a._use_chaos({"orb_x": 1, "orb_y": 2, "item_x": 3, "item_y": 4, "action_ms": 1, "dry_run": True, "tier": "Orb"})
    check([x[1] for x in drain() if x[0] == "chaos_tier"] == ([tier] if tier else []), (name, tier))
del a._orb_ready, a._apply_orb

# Test on item: what matches and what is missing, nothing used; the odds then go by the real item
GAME = Bench([LOW.replace("Prefix", "Fractured Prefix") + FAST], head=HEAD)
g.set_text('"attack speed" "merciless|of acclaim"')
_cd, a._countdown = a._countdown, lambda n, then, msg: then()
a.test_read(); time.sleep(0.6)
msgs = drain()
st = [x for x in msgs if x[0] == "status"][-1]
check("1 of 2 parts match" in st[3] and "merciless|of acclaim" in st[3] and GAME.n == 0, st)
item = [x for x in msgs if x[0] == "rx_item"][-1]
check(item[1] == "chaos", item)
a.vars["chaos_rx_cls"].set("Rings"); a.vars["chaos_rx_base"].set("")
g.set_item(item[2]); g.refresh(now=True)
check(a.vars["chaos_rx_cls"].get() == "Bows" and a.vars["chaos_rx_base"].get() == "Fanatic Bow", "the item sets the base")
check([m[0] for m in g.rec.fracs] == ["prefix"] and "your item" in g.found, (g.rec.fracs, g.found))
# an essence mod that is fractured keeps out the mods of its group; one the app has never seen could do that too
SHELL = "Item Class: Body Armours\nRarity: Rare\nDoom Shell\nWarlord Cuirass\n--------\nItem Level: 82\n--------\n"
ESSENCE = ('{ Fractured Prefix Modifier "Essences" — Armour, Evasion, Energy Shield }\n'
           "70(68-79)% increased Armour, Evasion and Energy Shield (fractured)\n")
LIFE_ = '{ Prefix Modifier "Stout" (Tier: 5) — Life }\n+75(60-79) to maximum Life\n'
STR_ = '{ Suffix Modifier "of the Brute" (Tier: 9) — Attribute }\n+7(5-8) to Strength\n'
g.set_text('"impenetrable"'); g.set_item(SHELL + ESSENCE + LIFE_ + STR_); g.refresh(now=True)
check(g.status == "never" and "fractured mod stays" in g.cost, (g.status, g.cost))
g.set_text('"to strength"'); g.set_item(SHELL + ESSENCE.replace("Armour, Evasion and Energy Shield (", "Something New (") + LIFE_ + LIFE_)
g.refresh(now=True)
check(g.status == "atleast" and "Something New" in g.tip_text, (g.status, g.cost, g.tip_text))
g.set_text('"m life" "to strength" "fire res"'); g.set_item(SHELL + LIFE_ + STR_); g.refresh(now=True)
check(g.status == "never" and "2 mods" in g.cost and g.mean is None, ("2 mods can't become 3", g.status, g.cost))
g.set_text('"attack speed" "merciless|of acclaim"'); g.set_item(item[2]); g.refresh(now=True)
g.base_changed()
check(g.item is None, "choosing a base by hand goes back to a plain rare")
g.set_text('"attack speed"')
a.test_read(); time.sleep(0.6)
st = [x for x in drain() if x[0] == "status"][-1]
check("matches" in st[3] and "wouldn't start" in st[3], st)

# no position picked yet: the mouse went to the screen's corner, and pyautogui's own words about its emergency stop showed
# (seen in the game 2026-12-22)
said = []
_ss, a._set_status = a._set_status, lambda label, color, detail="", kind=None: said.append((label, detail))
moves = len(actions)
for keys, buttons in (({"item_x": 0, "item_y": 0}, (a.test_read, a.test_positions)),
                      ({"ta_mode": "single", "ta_item_x": 0, "ta_item_y": 0}, (a.ta_test_read, a.ta_test_positions)),
                      ({"ta_mode": "stash", "stash_x1": 0, "stash_y1": 0, "stash_x2": 0, "stash_y2": 0},
                       (a.ta_test_read, a.ta_test_positions)),
                      ({"wr_mode": "single", "wr_item_x": 0, "wr_item_y": 0}, (a.wr_test_read, a.wr_test_positions))):
    kept = {k: a.vars[k].get() for k in keys}
    for k, v in keys.items():
        a.vars[k].set(v)
    for button in buttons:
        said.clear(); button(); time.sleep(0.05)
        what = "Top-left cell and Bottom-right" if "stash_x1" in keys else "Base" if "ta_mode" in keys else "Item"
        check(said and said[-1][0] == "NO POSITIONS" and f"Set the {what} position" in said[-1][1] and len(actions) == moves,
              (button.__name__, keys, said, len(actions) - moves))
    for k, v in kept.items():
        a.vars[k].set(v)
a._set_status = _ss
drain()

# ---------------------------------------------------------------- Transmute & Augment
a.vars["ta_goal"].set("regex")
t.mode_changed()
for k, v in dict(ta_trans_x=10, ta_trans_y=20, ta_aug_x=30, ta_aug_y=40, ta_item_x=5, ta_item_y=6).items():
    a.vars[k].set(v)
a.vars["ta_mode"].set("single")
t.set_text("")
check(not a._ta_ready_check() and status("ta")[0] == "NO REGEX", status("ta"))
t.set_text('"spell damage"')
check(a._ta_ready_check(), "ready")


def ta(text, n_items=60, cells=None, **over):
    global GAME
    GAME = Inv(n_items)
    t.set_text(text)
    cfg = dict(trans_stacks=[(10, 20)], aug_stacks=[(30, 40)], ta_max_bases=60, action_ms=1, copy_ms=1,
               mode="inventory", use_aug=True, stop_on_hit=True, need=1, dry_run=False)
    cfg.update(over)
    cfg["cells"] = cells or [(r, c, int(round(GAME.x1 + c * GAME.px)), int(round(GAME.y1 + r * GAME.py)))
                             for r in range(5) for c in range(12)]
    a.stop_event.clear(); a.pause_event.clear(); drain()
    a._ta_run(cfg, [t.goal()])
    msgs = drain()
    done = next(x for x in msgs if x[0] == "ta_done")
    return done, [x for x in msgs if x[0] == "ta_stats"][-1][1], msgs


names_ = {r["Mod ID"]: r for f in a.affixes.families("Wands") for tier in ("T1", "T2") for r in f.tiers.get(tier, [])}
rng.seed(8)
want = '"\\d.*more spell damage$" "cast speed"'
done, stats, msgs = ta(want, stop_on_hit=False)
hits = [x for x in msgs if x[0] == "cell" and x[3] == "hit"]
good = [k for k, it in GAME.items.items() if any("Spell Damage" in names_.get(i, {}).get("Mod", "") and " / " not in names_[i]["Mod"]
        for _k, i in it["mods"]) and any("Cast Speed" in names_.get(i, {}).get("Mod", "") for _k, i in it["mods"])]
check(sorted((x[1], x[2]) for x in hits) == sorted(good), ("the marked cells are the bases that match", hits, good))
check(stats["trans"] == 60 and GAME.lifted == 0, stats)
wasted = [it for it in GAME.items.values() if len(it["mods"]) == 2 and not (
    "Spell Damage" in names_.get(it["mods"][0][1], {}).get("Mod", "") or
    "Cast Speed" in names_.get(it["mods"][0][1], {}).get("Mod", ""))]
check(stats["augs"] < 60 and all(mid for it in wasted for _k, mid in it["mods"]), stats)
# only prefixes wanted: after a Transmute that brought a prefix, an Augment (a suffix) can't help and isn't used
rng.seed(3)
done, stats, msgs = ta('"more spell damage$"', stop_on_hit=False)
first = [it["mods"][0][0] for it in GAME.items.values()]
check(all(len(it["mods"]) == 1 for it in GAME.items.values() if it["mods"][0][0] == "prefix"),
      "no Augment after a prefix when only a prefix counts")
check(stats["augs"] == sum(1 for k in first if k == "suffix") > 0, (stats, first))
done, stats, msgs = ta('"s: wand"')
check(stats["trans"] == 0 and done[1] == "STOPPED" and "plain base" in done[3], ("a plain base matches already", done))
done, stats, msgs = ta('"s: bow" "spell damage"')
check(stats["trans"] == 0 and done[1] == "CAN'T MATCH", done)
done, stats, msgs = ta('"more spell damage$" "zzz"')
check(stats["trans"] == 0 and done[1] == "CHECK THE REGEX" and "Start again" in done[3], done)
done, stats, msgs = ta('"more spell damage$" "zzz"', ta_max_bases=5)
check(stats["trans"] == 5 and stats["bases"] == 5, ("started again", done, stats))
# the estimate: the same as for picked stats
wand = a.pool.best_variant("Wands", [])
a.vars["ta_rx_cls"].set("Wands"); a.vars["ta_rx_base"].set(wand)
a.vars["orb_prices"].set('{"orb of transmutation": 0.001, "orb of augmentation": 0.002}')
t.set_text('"cast speed"')
t.refresh(now=True)
fam = next(f for f in a.affixes.families("Wands") if "Cast Speed" in f.text("T1") and f.affix == "Suffix")
check(t.status == "exact" and t.cost.startswith("1 hit per ≈ ") and "(estimate)" in t.cost and "Transmute" in t.cost, t.cost)
check(t.shown[0]["chance"].startswith("1 in ") and t.shown[0]["chance"].endswith("bases"), t.shown[0])
check([m.one_in(x) for x in (1 / 3580, 0.05, 0.3, 0.71, 1.0)] == ["3,580", "20", "3.3", "1.4", "1"], "1 in 1 only when it is every time")
import math
p_ = t.rec.transaug(82, 0, 0, bool(a.vars["ta_use_aug"].get()))["p"]
check(f"9 in 10 within {math.ceil(math.log(0.1) / math.log(1 - p_)):,} bases" in t.cost, ("the unlucky side too", t.cost))
check("own price" in t.tip_text, "the bases' own price isn't in it, and it says so")
# the page's own orb settings and new prices reach the card at once
before = t.cost
a.vars["ta_trans_tier"].set("Perfect")
called = []
t.refresh = lambda now=False: called.append("ta")
g.refresh = lambda now=False: called.append("chaos")
a.ta_update_estimate()
check(called == ["ta"], ("orb settings", called))
pk = m.StatPicker(a)
called.clear(); pk._got_prices("L", [], 45, 8, None, {"orb of transmutation": 0.5})
check("ta" in called and "chaos" in called, ("live prices", called))
del t.refresh, g.refresh
t.refresh(now=True)
check(t.cost != before, t.cost)
a.vars["ta_trans_tier"].set("Orb")
a.vars["ta_rx_cls"].set("Life Flasks"); a.vars["ta_rx_base"].set("")
t.set_text('"recover" "zzz"'); t.refresh(now=True)
check("At best Best" not in t.cost, t.cost)
a.vars["ta_rx_cls"].set("Wands"); a.vars["ta_rx_base"].set(wand)

# ---------------------------------------------------------------- Waystone roller
exec(_tools[_tools.index("FIRE ="):_tools.index("G = None")])
a.vars["wr_goal"].set("regex")
w.mode_changed()
a.vars["wr_table"].set("Waystones"); a.vars["wr_mode"].set("single")
for k in ("wr_chaos", "wr_alch"):
    a.vars[f"{k}_x"].set(30 if k == "wr_chaos" else 10); a.vars[f"{k}_y"].set(40 if k == "wr_chaos" else 20)
a.vars["wr_item_x"].set(100); a.vars["wr_item_y"].set(100)
w.set_text("")
check(not a._wr_ready_check() and status("wr")[0] == "NO REGEX", status("wr"))
w.set_text('"extra cold"')
check(a._wr_ready_check(), "ready without any mods picked on the Search regex page")


def stones(text, items, **over):
    global G
    G = WGame(items)
    pg.moveTo = lambda x, y, **k: G.move(x, y)
    pg.click = lambda button="left": G.click(button)
    pg.hotkey = lambda *k: G.copy()
    w.set_text(text)
    cfg = {"wr_max_chaos": 10, "wr_max_total": 100, "action_ms": 1, "copy_ms": 1, "mode": "stash",
           "cells": [(0, i, x, y) for i, (x, y) in enumerate(items)], "table": "Waystones",
           "stacks": {"alch": [(10, 20)], "chaos": [(30, 40)]}, "use_alch": True, "use_exalt": False,
           "stop_on_hit": False, "dry_run": False, "goal": w.goal()}
    cfg.update(over)
    a.stop_event.clear(); drain()
    a._wr_run(cfg)
    msgs = drain()
    return next(x for x in msgs if x[0] == "wr_done"), [x[3] for x in msgs if x[0] == "wcell" and x[3] != "work"], msgs


P1, P2 = (100, 100), (110, 100)
cold = "extra cold"
done, cells, msgs = stones(f'"{cold}"', {P1: {"rarity": "Normal"}, P2: {"rarity": "Rare", "mods": [COLD, LIFE]}})
check(cells == ["hit", "hit"] and COLD in G.items[P1]["mods"], (cells, G.items[P1]))
used = G.n
done, cells, msgs = stones(f'"{cold}" "!life"', {P2: {"rarity": "Rare", "mods": [COLD, LIFE]}}, wr_max_chaos=6)
check((cells == ["hit"]) == (not any("life" in x.lower() for x in G.items[P2]["mods"]) and COLD in G.items[P2]["mods"]),
      (cells, G.items[P2]))
done, cells, msgs = stones('"m rar.*30%"', {P2: {"rarity": "Rare", "mods": [COLD, LIFE]}})
check(cells == ["hit"] and G.n == 0, ("the header's totals count too", cells))
done, cells, msgs = stones('"er 1[0-4]\\)" "extra cold"', {P2: {"rarity": "Rare", "mods": [LIFE]}})
check(G.n == 0 and done[1] == "CAN'T MATCH", ("a tier 15 waystone stays tier 15", done))
done, cells, msgs = stones('"extra cold" "zzz"', {P2: {"rarity": "Rare", "mods": [LIFE]}})
check(G.n == 0 and done[1] == "CHECK THE REGEX", done)
w.set_text('"extra cold" "!extra fire"')
w.refresh(now=True)
check(w.status == "noodds" and "No odds" in w.cost and [x["mark"] for x in w.shown] == ["ok", "ok"], (w.status, w.cost, w.shown))
check("Cold" in w.shown[0]["text"] and w.shown[1]["text"].startswith("Keeps out: "), w.shown)

# ---------------------------------------------------------------- saved searches: one list, both ways
g.set_text('"1[67]\\d\\(.*phys"')
check(g.save_as("") == "Type a name first.", "no name")
check("Saved" in g.save_as("My bow"), "saved")
entry = json.loads(a.vars["rx_saved"].get())["My bow"]
check(entry["mode"] == "Own" and entry["text"] == g.text(), entry)
g.set_text('"attack speed"')
check("again" in g.save_as("My bow") and json.loads(a.vars["rx_saved"].get())["My bow"] == entry, "asks before replacing one")
check("Saved" in g.save_as("My bow") and json.loads(a.vars["rx_saved"].get())["My bow"]["text"] == '"attack speed"', "replaced")
check(any(x.startswith("My bow") for x in w.saved_labels()) and any(x.startswith("My bow") for x in t.saved_labels()),
      "the other rollers have it too")
label = next(l for l in a.rx_saved_labels if l.startswith("My bow"))
check("own regex" in label, label)
before = json.dumps(a.rx_sel) + json.dumps(a.rx_gear) + a.vars["rx_mode"].get()
a.rx_save_name.set("another search")            # left over from the last one loaded
a.rx_saved_var.set(label); a._rx_load_saved()
check(a.rx_out.insert.call_args[0][1] == '"attack speed"', "shown on the Search regex page")
check(json.dumps(a.rx_sel) + json.dumps(a.rx_gear) + a.vars["rx_mode"].get() == before, "without touching the choices there")
check(a.rx_save_name.get() == "My bow", "Save now updates this one, not the search loaded before it")
# sharing or saving again while an own regex is shown takes that regex, not the mods ticked in the list
board = {}
a._clip_put = lambda x: board.__setitem__("t", x)
a._rx_copy_code()
check(board.get("t") == '"attack speed"', ("a regex is its own share code", board))
a.rx_save_name.set("My bow 2"); a._rx_save()
check(json.loads(a.vars["rx_saved"].get())["My bow 2"] == {"mode": "Own", "text": '"attack speed"'}, "saved under a second name")
board.clear()
a._rx_update()                                  # a mod ticked in the list: that search shows again
a._rx_copy_code()
check('"attack speed"' not in board.get("t", "") , ("back to the ticked mods", board))
# a search made on that page can be picked here
a.vars["rx_mode"].set("Gear"); a.vars["rx_gear_class"].set("Bows"); a._rx_mode_changed()
key = f"Prefix|{phys.family.family}"
a.rx_gear["Bows"] = {key: "T1 only"}; a.vars["rx_any"].set("All")
a.rx_save_name.set("T1 phys bow"); a._rx_save()
label = next(l for l in g.saved_labels() if l.startswith("T1 phys bow"))
check(not any(l.startswith("T1 phys bow") for l in w.saved_labels()), "gear searches stay off the waystone page")
a.vars["chaos_rx_cls"].set("Rings")
g.pick_saved(label)
check(g.text() == a.rx_text()[0] and a.vars["chaos_rx_cls"].get() == "Bows", (g.text(), a.vars["chaos_rx_cls"].get()))
g.refresh(now=True)
check(g.status == "exact" and "T1" in g.shown[0]["tiers"], g.shown)
# a search saved before 2026-12-22 can hold text that never matches ("Adds # to #"): it is made again from its choices
old = json.loads(a.vars["rx_saved"].get())
old["T1 phys bow"]["text"] = '"(170|[2-9]\\d\\d)% increased p"'
a.vars["rx_saved"].set(json.dumps(old))
check(a.rx_saved_text("T1 phys bow") == g.text() and "\\(.*" in g.text(), a.rx_saved_text("T1 phys bow"))
check(json.loads(a.vars["rx_saved"].get()) == old, "without changing what the player saved")
check(a.rx_saved_text("My bow") == '"attack speed"' and a.rx_saved_text("nope") == "", "own regex as it is")

print(count, "checks passed")
