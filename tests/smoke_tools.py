# Search regex, waystone roller (fake game) and craft planner. Run: python tests/smoke_tools.py
import os, re
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
src = open(__file__).read()
exec(src.split("BASE=")[0])
import poe2_roller as m
TL = m.TL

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
