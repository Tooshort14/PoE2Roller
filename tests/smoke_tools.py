# Search regex, waystone roller (fake game) and craft planner. Run: python tests/smoke_tools.py
import os, re
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
src = open(__file__).read()
exec(src.split("BASE=")[0])
import poe2_roller as m
m.VO.game_in_front = lambda: True                    # not another window on this PC
TL = m.TL

# ---- the game ends its lines with \r\n: until 0.23.0 no corrupted waystone was known as one, so the roller tried its orbs on it and stopped there (found in the real game, 25 Dec 2026) ----
REAL = ("Item Class: Waystones\r\nRarity: Rare\r\nAgony Order\r\nWaystone (Tier 15)\r\n--------\r\nMonster Level: 79\r\nItem Rarity: +25% (augmented)\r\n--------\r\nItem Level: 81\r\n--------\r\n"
        "{ Prefix Modifier \"Infernal\" (Tier: 1) }\nMonsters deal 16(15-19)% of Damage as Extra Fire\r\n{ Suffix Modifier \"of Enduring\" (Tier: 1) }\nMonsters are Armoured\r\n--------\r\n"
        "Can be used in a Map Device, allowing you to enter a Map. Waystones can only be used once.\r\n--------\r\nEND\r\n")
for end, want in (("Corrupted", True), ("Twice Corrupted", True), ("Mirrored", False)):
    for text in (REAL.replace("END", end), REAL.replace("END", end).replace("\r\n", "\n")): assert TL.MapMods([]).read(text)["corrupted"] is want, (end, "\r" in text)
print("waystone: corrupted is read with the game's own line ends")

# ---- fake game: waystones in stash cells, orbs at fixed spots ----
FIRE = "Monsters deal 22(20-24)% of Damage as Extra Fire"
COLD = "Monsters deal 12(10-14)% of Damage as Extra Cold"
RES = "-9(-10--8)% maximum Player Resistances"
LIFE = "28(26-30)% more Monster Life"
ROLLS = [[RES, LIFE], [FIRE, RES], [LIFE, FIRE], [COLD, FIRE], [COLD, LIFE]]
ORBS = {(10, 20): "alch", (30, 40): "chaos", (50, 60): "exalt"}
class WGame:
    def __init__(s, items): s.items = items; s.pos = None; s.held = None; s.n = 0
    def move(s, x, y): s.pos = (x, y)
    def click(s, b):
        if b == "right":
            s.held = ORBS.get(s.pos)
            return
        it = s.items.get(s.pos)
        if not it or not s.held:
            return
        if s.held == "alch" and it["rarity"] == "Normal":
            it["rarity"] = "Rare"; it["mods"] = list(ROLLS[0]); it["k"] = 1
        elif s.held == "chaos" and it["rarity"] == "Rare":
            it["mods"] = list(ROLLS[it.get("k", 0) % len(ROLLS)]); it["k"] = it.get("k", 0) + 1
        s.held = None; s.n += 1
    def copy(s):
        if s.pos in ORBS:   # an orb stack
            name = {"alch": "Orb of Alchemy", "chaos": "Chaos Orb", "exalt": "Exalted Orb"}[ORBS[s.pos]]
            clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\n{name}\n--------\nStack Size: 40/40\n"; return
        it = s.items.get(s.pos)
        if not it:
            clip["t"] = ""; return
        rar = 30 if COLD in it.get("mods", []) else 0
        clip["t"] = (f"Item Class: {it.get('cls', 'Waystones')}\nRarity: {it['rarity']}\nWaystone (Tier 15)\n--------\n"
                     f"Waystone Tier: 15\nItem Rarity: +{rar}%\n--------\nItem Level: 79\n--------\n"
                     + "".join(f'{{ Prefix Modifier "X" }}\n{l}\n' for l in it.get("mods", []))
                     + ("--------\nCorrupted\n" if it.get("corrupt") else ""))
G = None
pg.moveTo = lambda x, y, **k: (actions.append(("move", x, y)), G and G.move(x, y))
pg.click = lambda button="left": (actions.append(("click", button)), G and G.click(button))
pg.hotkey = lambda *k: (actions.append(("hotkey",) + k), G and G.copy())
pg.keyDown = lambda k: pg.hotkey("ctrl", "alt", "c") if k == "c" else None   # send_copy: keys down, a hold, keys up
pg.keyUp = lambda k: None

a = m.App()
a.clog.enabled = False   # tests never write a craft log
W = a.mapmods["Waystones"]
key = lambda txt: next(f["key"] for f in W.fams if txt in f["text"] and not f["desecrated"])
# ---- search regex tab ----
a.vars["rx_mode"].set("Waystones"); a._rx_mode_changed()
a.rx_sel["Waystones"] = {key("Extra Cold"): "want", key("Extra Fire"): "want", key("maximum Player Res"): "avoid"}
a.vars["rx_min_rarity"].set(20)
text, notes = a.rx_text(); print("waystone regex:", text, "|", len(text), "chars")
a.vars["rx_mode"].set("Gear"); a.vars["rx_gear_class"].set("Body Armours")
fams = {f.label(): f for f in a.affixes.families("Body Armours")}
a.rx_gear["Body Armours"] = {f"{fams['+# to maximum Life'].affix}|{fams['+# to maximum Life'].family}": "T1 only",
                             f"{fams['+#% to Fire Resistance'].affix}|{fams['+#% to Fire Resistance'].family}": "T1 or T2"}
print("gear regex:", a.rx_text()[0])
gr = [re.compile(re.findall(r'"([^"]+)"', a.rx_text()[0])[0], re.I)]
for l in ("+195 to maximum Life", "+150 to maximum Life", "+38% to Fire Resistance", "+30% to Fire Resistance"):
    print("   ", l, any(r.search(l) for r in gr))
a._rx_update()
# ---- waystone roller ----
a.vars["rx_any"].set("Any"); a.vars["rx_min_rarity"].set(20)   # goal: cold or fire, no player res, rarity >= 20
a.vars["wr_mode"].set("stash"); a.vars["stash_x1"].set(100); a.vars["stash_y1"].set(100)
a.vars["stash_x2"].set(210); a.vars["stash_y2"].set(210)
a.wr_cells["stash"] = {(0, 0), (0, 1), (0, 2), (0, 3), (0, 4)}
for k, (x, y) in (("alch", (10, 20)), ("chaos", (30, 40)), ("exalt", (50, 60))):
    a.vars[f"wr_{k}_x"].set(x); a.vars[f"wr_{k}_y"].set(y)
cells = a._wr_cells_xy(); print("cells:", [(c[2], c[3]) for c in cells])
items = {(c[2], c[3]): {"rarity": "Normal"} for c in cells}
items[(cells[1][2], cells[1][3])] = {"rarity": "Rare", "mods": [COLD, LIFE]}          # already good
items[(cells[2][2], cells[2][3])] = {"rarity": "Rare", "mods": [FIRE], "corrupt": True}
items[(cells[3][2], cells[3][3])] = {"rarity": "Normal", "cls": "Body Armours"}
del items[(cells[4][2], cells[4][3])]                                                  # empty cell
G = WGame(items)
print("ready:", a._wr_ready_check())
want, avoid, want_all, mins = a.rx_goal("Waystones")
cfg = {"wr_max_chaos": 10, "wr_max_total": 100, "action_ms": 1, "copy_ms": 1, "mode": "stash", "cells": cells,
       "table": "Waystones", "stacks": {"alch": [(10, 20)], "chaos": [(30, 40)]}, "use_alch": True,
       "use_exalt": False, "stop_on_hit": False, "dry_run": False, "goal": (want, avoid, want_all, mins)}
a.stop_event.clear(); a._wr_run(cfg)
msgs = []
while not a.q.empty(): msgs.append(a.q.get())
print("cells:", [mm[1:] for mm in msgs if mm[0] == "wcell" and mm[3] != "work"])
print("log:", [mm[1] for mm in msgs if mm[0] == "log"])
print("done:", [mm for mm in msgs if mm[0] == "wr_done"], "| orbs used in game:", G.n)
print("cell 1 now:", items[(cells[0][2], cells[0][3])])
# an empty first Alchemy stack (2026-12-21: in the game a click with no orb held picks the item up): it is found
# before any click and the second stack is used
items2 = {(c[2], c[3]): {"rarity": "Normal"} for c in cells[:1]}
G = WGame(items2); ORBS[(11, 20)] = "alch"
_copy = WGame.copy
WGame.copy = lambda s: None if s.pos == (10, 20) else _copy(s)     # the first stack's cell is empty
actions.clear(); a.stop_event.clear()
a._wr_run(dict(cfg, cells=cells[:1], stacks={"alch": [(10, 20), (11, 20)], "chaos": [(30, 40)]}))
msgs = []
while not a.q.empty(): msgs.append(a.q.get())
WGame.copy = _copy; del ORBS[(11, 20)]
right_at = [actions[i - 1][1:] for i, x in enumerate(actions) if x[:2] == ("click", "right")]
assert (10, 20) not in right_at and (11, 20) in right_at, right_at
assert "Alchemy stack 1 is empty, using stack 2." in [mm[1] for mm in msgs if mm[0] == "log"]
assert items2[(cells[0][2], cells[0][3])]["rarity"] == "Rare", items2
print("waystone: empty stack skipped before any click OK")
# 2026-12-22: a rare tablet is full with 4 mods (2 + 2). The run counted to 6, tried an Exalted Orb on a full one, which
# the game refuses, and stopped with "Out of Exalted Orbs"
TAB = ["Map has (15-20)% increased Monster Rarity", "(5-7)% increased Pack Size in Map", "Map contains an additional Shrine",
       "Map contains an additional Strongbox"]
class TabletGame(WGame):
    room, exalts, refused = 4, 0, 0
    def click(s, b):
        it, held = s.items.get(s.pos), s.held
        if b == "left" and it and held == "exalt":
            s.held = None
            if len(it["mods"]) < s.room:
                it["mods"].append(TAB[len(it["mods"])]); s.exalts += 1
            else:
                s.refused += 1
        elif b == "left" and it and held == "chaos":
            s.held = None; s.n += 1; it["mods"] = [x.replace("(", f"{s.n}(") for x in TAB[:len(it["mods"])]]
        else:
            super().click(b)
never = next(k for k, r in a.mapmods["Tablet"].by_key.items() if "Wombgift" in str(r))
for start_, want_ex in ((4, 0), (3, 1)):
    spot = (cells[0][2], cells[0][3])
    G = TabletGame({spot: {"rarity": "Rare", "cls": "Tablet", "mods": TAB[:start_]}})
    a.stop_event.clear()
    a._wr_run(dict(cfg, table="Tablet", cells=cells[:1], use_exalt=True, wr_max_chaos=3, goal=([never], [], False, {}),
                   stacks={"chaos": [(30, 40)], "exalt": [(50, 60)]}))
    done = None
    while not a.q.empty():
        x = a.q.get(); done = x if x[0] == "wr_done" else done
    assert (G.exalts, G.refused, G.n) == (want_ex, 0, 3) and done[1] == "DONE", (start_, G.exalts, G.refused, G.n, done)
# with only one of the two Atlas passives a tablet holds 3: the game refuses the Exalted Orb, and the message says why
G = TabletGame({spot: {"rarity": "Rare", "cls": "Tablet", "mods": TAB[:3]}}); G.room = 3
a._wr_run(dict(cfg, table="Tablet", cells=cells[:1], use_exalt=True, wr_max_chaos=3, goal=([never], [], False, {}),
               stacks={"chaos": [(30, 40)], "exalt": [(50, 60)]}))
while not a.q.empty():
    x = a.q.get(); done = x if x[0] == "wr_done" else done
assert done[1] == "STOPPED" and "3 or 4 mods" in done[3], done
print("tablets: no Exalted Orb on a full one OK")
# ---- craft planner ----
a.set_targets("Body Armours", [m.AX.Target(fams["+# to maximum Life"], ("T1", "T2")),
                               m.AX.Target(fams["+#% to Fire Resistance"], ("T1", "T2"))], a.pool.variants("Body Armours")[0])
a.vars["need"].set(2)
a.pl_steps = [dict(s) for s in a.PL_PRESETS["...then Chaos until done (up to 50)"]]
a.vars["orb_prices"].set('{"orb of transmutation": 0.001, "orb of augmentation": 0.002, "regal orb": 0.01, "exalted orb": 0.003}')
cls = "Body Armours"; base = a.pool.variants(cls)[0]
res = TL.Planner(a.pool.data[cls][base], a.targets, 2, 82, a.extra.desecrated_pool(cls, base), seed=3).run(a.pl_steps, 2000)
a._pl_seq = 1; a._pl_show(1, a.pl_steps, res)
print("planner:", a.pl_sum.config.call_args_list[-1][1]["text"])
print("note:", a.pl_note.config.call_args_list[-1][1]["text"][-160:])
a._pl_draw(); print("tabs built ok; version", m.APP_VERSION)
# ---- saved searches ----
a.vars["rx_mode"].set("Waystones"); a._rx_mode_changed()
a.rx_sel["Waystones"] = {key("Extra Cold"): "want"}; a.vars["rx_min_pack"].set(10)
a.rx_save_name.set("Cold juice"); a._rx_save()
a.vars["rx_mode"].set("Gear"); a._rx_mode_changed(); a.rx_save_name.set("Armour life"); a._rx_save()
a.rx_sel["Waystones"] = {}; a.vars["rx_min_pack"].set(0)
print("saved:", list(a.rx_saved_labels))
a.rx_saved_var.set([l for l in a.rx_saved_labels if l.startswith("Cold")][0]); a._rx_load_saved()
print("loaded mode:", a.vars["rx_mode"].get(), "| sel:", list(a.rx_sel["Waystones"].values()), "| pack min:", a.vars["rx_min_pack"].get(), "| text:", a.rx_text()[0])
a._rx_delete_saved(); print("after delete:", list(a.rx_saved_labels))
# ---- planner: fractured ----
a._pl_frac_refresh()
opts = a.pl_frac_opts; life = [l for l in opts if l.endswith("+# to maximum Life")][0]
a.vars["pl_frac"].set(True); a.pl_frac_box.set(life); a._pl_frac_pick(); a.vars["pl_start"].set("Rare: fractured + 5 random (full)")
print("fractured options:", len(opts), "| picked:", life, "| tiers:", opts[life][2], "| start:", a._pl_start())
plain = [l for l in opts if l == "PREFIX  ·  +# to maximum Life"]
a.pl_frac_box.get = lambda: plain[0]; a.vars["pl_frac_tier"].set("T1")
st = a._pl_start(); print("start:", st)
cls, base, pool = a._pl_base_pool()
r1 = TL.Planner(pool, a.targets, 2, 82).run([{"kind": "Chaos", "repeat": "Until done", "max": 60}], 1500, start=st)
print("chaos x60 with fractured T1 life: %.2f" % r1["p"])

# 2026-12-22: since 0.5.0 the game searches an item's text with the roll ranges in it ("+230(225-250) to maximum
# Life") and with the mods' names ("{ Suffix Modifier "of Hoards" (Tier: 1) }"). "Adds # to #" searches never matched, some
# decimals matched too low, and three tablet searches also hit another mod's name.
import poe2_regex as RX
names, npool = m.AX.ModExtra().names, m.AX.ModPool()
# 2026-12-22 (numbers review): "16 or more" also found 15(15-18)%, by the 18 of its range. Now every mod of the item type
# is tried: a stat is found only when its own roll is high enough, and a search that finds other stats too says so.
tried, missed, wrong, silent, longest = 0, [], [], [], 0
NUM = r"[+-]?\d+(?:\.\d+)?"
gear = a.gear_types()
assert "Bows" in gear and "Jewels" in gear and not {"Waystones", "Tablet"} & set(gear), "waystones and tablets have their own list"
for cls in gear:
    fams_ = a.affixes.families(cls)
    every = {}                                     # line -> (side, stat) of every mod of the item type, all tiers
    for base in npool.variants(cls):
        for side in ("prefix", "suffix"):
            for row in npool.data[cls][base][side]:
                for l in names[row[1]][1].split(" / "):
                    every.setdefault(l, set()).add((side.title(), row[0]))
    for fam in fams_:
        for tiers in (("T1",), ("T1", "T2")):
            rx = m.TL.stat_regex(fam, tiers, fams_)
            if not rx:
                continue
            longest = max(longest, len(rx))
            find = re.compile(rx, re.I).search
            rows = fam.rows(tiers)
            for r in rows:                         # a wanted tier is found, at its lowest and highest roll
                lines = [RX._rolls(x)[1] for x in r["Mod"].split(" / ")]
                for pick in (0, -1):
                    tried += 1
                    if not any(find(x[pick][1]) for x in lines):
                        missed.append((cls, rx, " / ".join(x[pick][1] for x in lines)))
            # the number the search asks for, on the line of the stat it goes by
            own = [l for l in range(len(rows[0]["Mod"].split(" / "))) if find(RX._rolls(rows[0]["Mod"].split(" / ")[l])[1][-1][1])]
            temps = {RX._rolls(r["Mod"].split(" / ")[own[0]])[0] for r in rows}
            low = min(float(RX._rolls(r["Mod"].split(" / ")[own[0]])[1][0][0][-1 if "# to #" in next(iter(temps)) else 0]) for r in rows)
            also = m.TL.also_finds(rx, fam, fams_)
            for l, who in every.items():
                temp, rolls = RX._rolls(l)
                for vals, text, _s in (rolls[0], rolls[len(rolls) // 2], rolls[-1]):
                    tried += 1
                    if not find(text):
                        continue
                    if temp in temps:
                        if float(vals[-1 if "# to #" in temp else 0]) < low:
                            wrong.append((cls, rx, text, low))
                    elif not also:
                        silent.append((cls, rx, text))
print("gear searches tried:", tried, "missed:", len(missed), "too low:", len(wrong), "other stats without a word:", len(silent),
      "longest:", longest)
assert tried > 5000 and not missed and not wrong and not silent, (missed[:3], wrong[:3], silent[:3])
arm = next(f for f in a.affixes.families("Body Armours") if f.label() == "#% increased Armour")
txt, notes_ = a._rx_entry_text({"mode": "Gear", "cls": "Body Armours", "sel": {f"{arm.affix}|{arm.family}": "T1 only"}, "any": "Any"})
assert notes_ == ["Also finds #% increased Armour and Energy Shield, #% increased Armour and Evasion and 1 more: the words are "
                  "too alike."], (txt, notes_)
# where T2's range reaches into T1's, a number can't tell them apart: it says so
flat = next(f for f in a.affixes.families("Bows") if f.label() == "Adds # to # Physical Damage")
key_ = f"{flat.affix}|{flat.family}"
txt, notes_ = a._rx_entry_text({"mode": "Gear", "cls": "Bows", "sel": {key_: "T1 only"}, "any": "Any"})
assert any(n == "High T2 rolls are found too: Adds # to # Physical Damage." for n in notes_), notes_
assert not any("T2" in n for n in a._rx_entry_text({"mode": "Gear", "cls": "Bows", "sel": {key_: "T1 or T2"}, "any": "Any"})[1])
# the same one tier down: "T1 or T2" of this stat also finds about 45% of T3's rolls, and three relic stats lower tiers
assert "High T3 rolls are found too: Adds # to # Physical Damage." in a._rx_entry_text(
    {"mode": "Gear", "cls": "Bows", "sel": {key_: "T1 or T2"}, "any": "Any"})[1]
quiet, loud, told = [], [], 0
names = {**npool.rune_names, **names}
for cls in gear:
    level = {r[1]: (r[2], s_.title(), r[0]) for p_ in [*npool.data[cls].values(), *npool.rune_pools.get(cls, {}).values()]
             for s_ in ("prefix", "suffix") for r in p_[s_]}
    fams_ = a.affixes.families(cls)
    for fam in fams_:
        for pick, tiers in (("T1 only", ("T1",)), ("T1 or T2", ("T1", "T2"))):
            rx = m.TL.stat_regex(fam, tiers, fams_)
            if not rx:
                continue
            top = {r["Mod ID"] for r in fam.rows(tiers)}
            low = [i for i, (_l, side, name) in level.items() if (side, name) == (fam.affix, fam.family) and i not in top]
            hit = any(re.search(rx, RX._rolls(l)[1][-1][1], re.I) for i in low for l in names[i][1].split(" / "))
            notes_ = a._rx_entry_text({"mode": "Gear", "cls": cls, "sel": {f"{fam.affix}|{fam.family}": pick}, "any": "Any"})[1]
            said = any("are found too" in n for n in notes_)
            told += hit
            if hit != said:
                (quiet if hit else loud).append((cls, fam.label(), pick, notes_))
print("searches that reach a lower tier:", told, "without a word:", len(quiet))
assert told > 30 and not quiet and not loud, (quiet[:3], loud[:3])
txt, notes_ = a._rx_entry_text({"mode": "Gear", "cls": "Body Armours", "sel": {k_: "T1 only" for k_ in (
    f"{fams['+# to maximum Life'].affix}|{fams['+# to maximum Life'].family}",)}, "any": "Any"})
assert not any("Also finds" in n or "T2" in n for n in notes_), (txt, notes_)
heads = 0
for table, WT in a.mapmods.items():
    lines = {f["key"]: [f'{{ {f["kind"]} modifier "{t["name"]}" (tier: 1) }}'.lower() for t in f["tiers"]] for f in WT.fams}
    for f in WT.fams:
        sn = WT.snippet(f["key"])
        own = {t["name"] for t in f["tiers"]}
        bad = [l for k, ls in lines.items() if k != f["key"] for l in ls if sn in l and not any(n.lower() in l for n in own)]
        assert not bad, (table, f["text"], sn, bad[:2])
        heads += 1
print("waystone and tablet searches that stay off mod names:", heads)
