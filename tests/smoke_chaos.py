# Simulated chaos runs with stubbed tkinter and a fake game. Run: python tests/smoke_chaos.py
import sys, types, os, queue
from unittest import mock
class W(mock.MagicMock):
    def __init__(self,*a,**k): super().__init__()
    def _get_child_mock(self, **kw): return mock.MagicMock(**kw)
    def winfo_screenwidth(self): return 1920
    def winfo_screenheight(self): return 1080
class Var:
    def __init__(self, value=None, **k): self.v=value
    def get(self): return self.v
    def set(self,x): self.v=x
    def trace_add(self,*a): pass
tk=types.ModuleType("tkinter"); ttk=types.ModuleType("tkinter.ttk")
for n in ("Frame","Label","Canvas","Text","Toplevel","Listbox","Button","Entry"): setattr(tk,n,W)
tk.Toplevel=type("Top",(W,),{})
tk.Tk=W
for n in ("BooleanVar","IntVar","DoubleVar","StringVar"): setattr(tk,n,Var)
for n in ("Style","Frame","Label","Button","Entry","Spinbox","Combobox","Checkbutton","Radiobutton","Notebook","Scrollbar","Progressbar","Treeview"): setattr(ttk,n,W)
tk.ttk=ttk; sys.modules["tkinter"]=tk; sys.modules["tkinter.ttk"]=ttk
# fake game input
actions=[]
pg=types.ModuleType("pyautogui"); pg.FAILSAFE=True; pg.PAUSE=0
class FailSafeException(Exception): pass
pg.FailSafeException=FailSafeException
pg.moveTo=lambda x,y,**k: actions.append(("move",x,y))
pg.click=lambda button="left": (actions.append(("click",button)), GAME.click(button))
pg.hotkey=lambda *k: (actions.append(("hotkey",)+k), GAME.copy())
pg.keyDown = lambda k: pg.hotkey("ctrl", "alt", "c") if k == "c" else None   # send_copy: keys down, a hold, keys up
pg.keyUp = lambda k: None
pg.position=lambda: (111,222)
clip={"t":""}
pc=types.ModuleType("pyperclip"); pc.copy=lambda t: clip.__setitem__("t",t); pc.paste=lambda: clip["t"]
pn=types.ModuleType("pynput"); kb=types.ModuleType("pynput.keyboard"); kb.Listener=W; pn.keyboard=kb
sys.modules.update({"pyautogui":pg,"pyperclip":pc,"pynput":pn,"pynput.keyboard":kb})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BASE="Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n"
ROLLS=['{ Prefix Modifier "Heavy" (Tier: 6) — Damage }\n80(75-89)% increased Physical Damage\n',
       '{ Prefix Modifier "Tyrannical" (Tier: 2) — Damage }\n160(155-169)% increased Physical Damage\n',
       '{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage\n']
class Game:
    def __init__(s): s.i=0; s.held=None; s.n=0
    def click(s,b):
        if b=="right": s.held="chaos"
        elif s.held: s.i=min(s.i+1,len(ROLLS)-1); s.held=None; s.n+=1
    def copy(s):
        mv=[x for x in actions if x[0]=="move"]
        if mv and mv[-1][1:]==(10,20):   # the orb position: a full stack
            clip["t"]="Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 20/20\n"; return
        clip["t"]=BASE+'{ Suffix Modifier "of Renown" (Tier: 2) — Speed }\n15(14-16)% increased Attack Speed (fractured)\n'+ROLLS[s.i]
GAME=Game()
import poe2_roller as m
m.VO.game_in_front = lambda: True                    # not another window on this PC
import tempfile; m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")   # its own settings: tests run side by side
a=m.App()
a.clog.enabled = False   # tests never write a craft log
print("input error:", m.INPUT_ERROR, "| data error:", a.affixes.error, "| classes:", len(a.affixes.class_names()))
f={(x.affix,x.family):x for x in a.affixes.families("Bows")}
phys=m.AX.Target(f[("Prefix","LocalPhysicalDamagePercent")],("T1",))
crit=m.AX.Target(a.affixes.family("Bows","Suffix","LocalBaseCriticalStrikeChance"),("T1","T2"))
def run(targets, need, **over):
    global GAME; GAME=Game(); actions.clear()
    cfg=dict(orb_x=10,orb_y=20,item_x=300,item_y=400,max_chaos=50,stall_limit=3,action_ms=1,copy_ms=1,need=need,dry_run=False); cfg.update(over)
    a.stop_event.clear(); a.pause_event.clear()
    a._run(cfg,targets)
    msgs=[]; 
    while True:
        try: msgs.append(a.q.get_nowait())
        except queue.Empty: break
    done=[x for x in msgs if x[0]=="done"][0]
    return done, GAME.n
print("T1 phys:", run([phys],1))
print("T1 phys or crit, need 1:", run([phys,crit],1))
print("need 2 of phys+crit (crit never rolls):", run([phys,crit],2,max_chaos=8))
ROLLS[:]=[ROLLS[0]]
print("item never changes (stall):", run([phys],1))
print("dry run:", run([phys],1,dry_run=True))
clicks=[x for x in actions if x[0]=="click"]; print("clicks in dry run:", len(clicks))
BASE=BASE.replace("Bows","Body Armours")
print("wrong item type:", run([phys],1))
BASE=BASE.replace("Body Armours","Bows").replace("Rarity: Rare","Rarity: Magic")
print("magic item:", run([phys],1))
# picker + config roundtrip
a.set_targets("Bows",[phys,crit]); a._save_config(quiet=True)
import json; print("saved targets:", json.load(open(m.CONFIG_FILE))["targets"])
b=m.App(); print("reloaded:", [t.describe() for t in b.targets], b.vars["item_class"].get())
b.clog.enabled = False   # tests never write a craft log
p=m.StatPicker(b); print("picker rows for Bows:", len(p.rows), "| chosen:", len(p.chosen))
p.search_var.set("attack speed"); p._fill(); print("search ok")
# new picker: side menu, odds, cost
p._select_class("Body Armours"); print("side menu sections:", [s["title"] for s in p.sections])
print("body armour bases:", p.variant_box.config.call_args)
fam=b.affixes.family("Body Armours","Prefix","IncreasedLife"); p.chosen=[(fam, m.tk.StringVar(value="T1 or T2"))]
p.variant_var.set("Armour (Str)")
res=m.AX.summarize(m.AX.simulate(p._pool(), p._targets(), 1, 82, "Prefix", trials=500, seed=2))
p._show_calc(p._calc_seq, res, p._targets(), 1)
print("cost big:", p.cost_big.config.call_args_list[-1]); print("cost text:", p.cost_text.config.call_args_list[-1][1]["text"]); print("money:", p.cost_money.config.call_args_list[-1][1]["text"])
row=fam; print("first row odds:", p._odds_text(m.AX.odds_per_orb(p._pool(), row, ("T1",))))
b.set_targets("Body Armours", p._targets(), "Armour (Str)", res); print("main tab estimate:", b.est_lbl.config.call_args_list[-1][1]["text"])

# click toggle
p2=m.StatPicker(b); p2._select_class("Bows"); fam2=b.affixes.family("Bows","Prefix","LocalPhysicalDamagePercent")
p2._toggle(fam2); print("after 1 click:", [f.label() for f,_ in p2.chosen]); p2._toggle(fam2); print("after 2 clicks:", [f.label() for f,_ in p2.chosen])
print("range_text:", m.range_text("Adds (26-39) to (44-66) Physical Damage"), "|", m.range_text("+(120-149) to maximum Life"))

# 2026-12-21, a player's video: the game missed Alt going up after the item copy, so the orb click became an
# Alt-click, the orb wasn't used and the next click picked the item up. Every orb click now lets go of Ctrl, Alt and
# Shift first, and the copy holds its keys before letting go (send_copy).
ups = []
_old_up = pg.keyUp
pg.keyUp = lambda k: (ups.append(k), actions.append(("keyup", k)))
actions.clear()
cfg = {"orb_x": 10, "orb_y": 20, "item_x": 30, "item_y": 40, "dry_run": False, "action_ms": 0}
_old_sleep = a._sleep
a._sleep = lambda ms: None
a._orb_left = {(10, 20): 9, (1, 2): 9}   # stacks already read: this check is about the keys only
a._use_chaos(cfg)
kinds = [x[0] for x in actions]
assert "keyup" in kinds and kinds.index("keyup") < kinds.index("click"), ("modifiers up before the orb click", actions)
assert set(ups) >= {"ctrl", "alt", "shift"}, ups
actions.clear(); ups.clear()
a._apply_orb(1, 2, 3, 4, cfg)
kinds = [x[0] for x in actions]
assert kinds.index("keyup") < kinds.index("click") and set(ups) >= {"alt"}, actions
actions.clear(); ups.clear()
a._use_chaos(dict(cfg, dry_run=True))
assert not ups and not any(x[0] == "click" for x in actions), ("a dry run presses nothing", actions)
a._sleep, pg.keyUp = _old_sleep, _old_up
print("modifiers released before orb clicks OK")

# 2026-12-21, in the game: with no Chaos Orb under the orb position (the stack ran out, or the position is off) the
# right-click does nothing and the left-click on the item picks it up. This fake game works like that: where the mouse
# is matters, and a left-click on the item with no orb held lifts the item.
ORB, ITEM = (10, 20), (300, 400)
RARE = BASE.replace("Rarity: Magic", "Rarity: Rare")
R2 = [ROLLS[0], '{ Prefix Modifier "Tyrannical" (Tier: 2) — Damage }\n160(155-169)% increased Physical Damage\n']
class StackGame:
    def __init__(s, stack=2, name="Chaos Orb"):
        s.stack, s.name, s.held, s.i, s.n, s.lifted, s.at = stack, name, False, 0, 0, False, (0, 0)
    def click(s, b):
        if s.at == ORB and b == "right":
            s.held = s.stack > 0                      # an empty cell gives nothing to hold
        elif s.at == ITEM and b == "left":
            if s.held and s.name == "Chaos Orb":
                s.stack -= 1; s.n += 1; s.i = (s.i + 1) % len(R2)
            elif not s.held:
                s.lifted = True                       # nothing held: the click picks the item up
            s.held = False
    def copy(s):
        if s.at == ORB and s.stack > 0:
            clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\n{s.name}\n--------\nStack Size: {s.stack}/20\n"
        elif s.at == ITEM and not s.lifted:
            clip["t"] = RARE + R2[s.i]
        # an empty cell: the game copies nothing, the clipboard keeps the app's marker
pg.moveTo = lambda x, y, **k: (actions.append(("move", x, y)), setattr(GAME, "at", (x, y)))
def run2(stack, name="Chaos Orb", **over):
    global GAME; GAME = StackGame(stack, name); actions.clear()
    cfg = dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=10, stall_limit=3, action_ms=1,
               copy_ms=1, need=1, dry_run=False, orb_name="Perfect Chaos Orb"); cfg.update(over)
    a.stop_event.clear(); a.pause_event.clear()
    a._run(cfg, [phys])
    msgs = []
    while True:
        try: msgs.append(a.q.get_nowait())
        except queue.Empty: break
    return [x for x in msgs if x[0] == "done"][0], cfg, [x for x in actions if x[0] == "click"]
done, cfg, clicks = run2(2)
assert not GAME.lifted, ("ran out of Chaos Orbs: the item must stay in place", done)
assert GAME.n == 2 and done[1] == 2 and done[2] == "OUT OF ORBS", done
assert "after 2" in done[4], done
assert cfg["orb_name"] == "Chaos Orb", ("the craft log gets the orb's real name", cfg["orb_name"])
done, cfg, clicks = run2(0)
assert not GAME.lifted and not clicks, ("no orb at the start: nothing is clicked", clicks)
assert done[1] == 0 and done[2] == "NO CHAOS ORB" and "Nothing was clicked" in done[4], done
done, cfg, clicks = run2(5, "Orb of Transmutation")
assert not GAME.lifted and not clicks, ("the wrong orb: nothing is clicked", clicks)
assert done[2] == "NO CHAOS ORB" and "Orb of Transmutation" in done[4], done
done, cfg, clicks = run2(2, dry_run=True)
assert not clicks and done[1] == 0 and done[2] == "DRY RUN DONE", ("a dry run uses no orbs", done)
done, cfg, clicks = run2(0, dry_run=True)
assert not clicks and done[2] == "NO CHAOS ORB", ("a dry run checks the orb position too", done)
done, cfg, clicks = run2(30, max_chaos=4)
assert GAME.n == 4 and done[2] == "STOPPED" and not GAME.lifted, done
# a dry run stopped by hand says nothing was used (it said "after 3 Chaos Orb(s)")
GAME = StackGame(5); actions.clear(); a.stop_event.set()
a._run(dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=10, stall_limit=3, action_ms=1,
            copy_ms=1, need=1, dry_run=True), [phys])
msgs = []
while True:
    try: msgs.append(a.q.get_nowait())
    except queue.Empty: break
d = [x for x in msgs if x[0] == "done"][0]
assert d[2] == "STOPPED" and "Chaos Orb" not in d[4] and "dry run" in d[4].lower(), d
a.stop_event.clear()
print("orb stack read before clicking OK:", done[4])
print("stack text:", m.orb_stack("Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\n"
                                 "Stack Size: 1,234/5,000\n"), m.orb_stack(RARE), m.orb_stack(""))
assert m.orb_stack("Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 1,234/5,000\n") \
    == (1234, "Chaos Orb")
assert m.orb_stack(RARE)[0] == 0 and m.orb_stack("") == (0, "")
assert m.orb_stack("Rarity: Currency\nOrbe du chaos\n--------\n") == (1, "Orbe du chaos")   # no size line: count 1
# nothing is used on an item no Chaos Orb can bring to the goal: a corrupted one, or one with too few mods (an orb swaps
# one mod for another, it never adds one)
def run3(mods, targets, need):
    global GAME; GAME = StackGame(9); actions.clear()
    old, R2[:] = list(R2), [mods, mods.replace("45(", "46(")]        # every orb changes it a little: nothing to wait for
    a.stop_event.clear()
    a._run(dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=4, stall_limit=9, action_ms=1,
                copy_ms=1, need=need, dry_run=False), targets)
    R2[:] = old
    msgs = []
    while True:
        try: msgs.append(a.q.get_nowait())
        except queue.Empty: break
    return [x for x in msgs if x[0] == "done"][0], GAME.n
LOW1 = '{ Prefix Modifier "Heavy" (Tier: 8) — Damage, Physical, Attack }\n45(40-49)% increased Physical Damage\n'
DEX1 = '{ Suffix Modifier "of the Mongoose" (Tier: 8) — Attribute }\n+7(5-8) to Dexterity\n'
speed = m.AX.Target(a.affixes.family("Bows", "Suffix", "LocalIncreasedAttackSpeed"), ("T1", "T2"))
done, n = run3(LOW1 + DEX1 + "--------\nCorrupted\n", [phys], 1)
assert n == 0 and done[2] == "CORRUPTED" and "corrupted" in done[4], (n, done)
done, n = run3(LOW1, [phys, speed], 2)
assert n == 0 and done[2] == "TOO FEW MODS" and "1 mod " in done[4], (n, done)
done, n = run3(LOW1 + DEX1, [phys, speed], 2)
assert n == 4 and done[2] == "STOPPED", ("two mods can become two stats", n, done)
FRAC1 = ('{ Fractured Suffix Modifier "of Acclaim" (Tier: 1) — Attack, Speed }\n18(17-19)% increased Attack Speed (fractured)\n')
done, n = run3(LOW1 + FRAC1, [phys, speed], 2)
assert n == 4, ("the fractured mod is one of the two stats already", n, done)
done, n = run3(LOW1 + FRAC1.replace("of Acclaim", "of Ire").replace("18(17-19)% increased Attack Speed", "+10(10-11)% to Critical Damage Bonus"),
               [phys, speed], 2)
assert n == 0 and done[2] == "TOO FEW MODS", (n, done)
print("goals no Chaos Orb can reach on this item: nothing used")
# the run's orb name: "Chaos Orb", never "Chao" (it used to strip the s off "Chaos")
cap = {}
class _T:
    def __init__(s, target=None, args=(), daemon=None): cap["args"] = args
    def start(s): pass
    def is_alive(s): return False
_old_thread = m.threading.Thread
m.threading.Thread = _T
try:
    for tier, want in (("Normal", "Chaos Orb"), ("Perfect", "Perfect Chaos Orb")):
        a.vars["est_chaos_tier"].set(tier); a.vars["dry_run"].set(True); a._launch()
        assert cap["args"][0]["orb_name"] == want, cap["args"][0]["orb_name"]
finally:
    m.threading.Thread = _old_thread
print("orb name OK")

# 2026-12-22, a player (Tromboli): a fractured Spirit amulet, roll until ANY of the five "+3 to Level of all ... Skills"
# suffixes. Chaos spam and Transmute & Augment took only 3 stats: now up to 10, "Stop at" up to what the item holds.
am = [f for f in b.affixes.families("Amulets") if "Level of all" in f.label()]
assert len(am) == 5, [f.label() for f in am]
pa = m.StatPicker(b, "chaos"); pa._select_class("Amulets")
pa.search_var.set("level of all"); pa._fill()
assert {f.label() for f in pa.shown} >= {f.label() for f in am}, [f.label() for f in pa.shown]
pa.chosen = []
pa._add_shown()
assert len(pa.chosen) == len(pa.shown) and len(pa.chosen) >= 5, len(pa.chosen)
vals = pa.need_box.config.call_args_list[-1][1]["values"]
assert vals == ["1"], ("the five +3 skills share one mod group: an item can only have one of them", vals)
pa.search_var.set(""); pa._fill(); pa.chosen = []
pa.search_var.set("level of all"); pa._fill(); pa._add_shown()
pa.need_var.set("1"); pa._ok()
assert len(b.targets) == len(pa.shown) >= 5, ("Use these stats keeps them all", len(b.targets))
b._save_config(quiet=True)
b2 = m.App(); b2.clog.enabled = False
assert len(b2.targets) == len(b.targets), ("saved and loaded", len(b2.targets))
# up to 10, then no more
pa2 = m.StatPicker(b, "chaos"); pa2._select_class("Amulets"); pa2.chosen = []
pa2.search_var.set(""); pa2._fill()
pa2._add_shown()
assert pa2.chosen == [] and "search" in pa2.detail.config.call_args_list[-1][1]["text"].lower(), \
    "with no search, Add all shown adds nothing"
for f in pa2.shown[:12]:
    pa2._toggle(f)
assert len(pa2.chosen) == m.MAX_TARGETS == 10, len(pa2.chosen)
# the run stops on any one of them
five = [m.AX.Target(f, ("T1",)) for f in am]
assert m.max_need(five, 3, b.pool) == 1 and m.max_need(five, 1, b.pool) == 1
_r = lambda cls, *names: [m.AX.Target(b.affixes.family(cls, k, n), ("T1",)) for k, n in names]
res3 = _r("Body Armours", ("Suffix", "FireResistance"), ("Suffix", "ColdResistance"), ("Suffix", "LightningResistance"),
          ("Suffix", "ChaosResistance"), ("Prefix", "IncreasedLife"))
assert m.max_need(res3, 3, b.pool) == 4 and m.max_need(res3, 1, b.pool) == 2, "4 different suffixes: 3 fit, plus 1 prefix"
b.set_targets("Amulets", five)
b._refresh_targets()
assert b.need_box.config.call_args_list[-1][1]["values"] == ["1"], b.need_box.config.call_args_list[-1]
# Transmute & Augment: 5 kept, Stop at 1 (a magic item has one suffix)
b.set_ta_targets("Amulets", five)
assert len(b.ta_targets) == 5 and b.ta_need_box.config.call_args_list[-1][1]["values"] == ["1"], len(b.ta_targets)
print("up to 10 stats OK")
# a run with 5 stats, Stop at 1: the roll that brings any one of them ends it
physf = b.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent")
others = [f for f in b.affixes.families("Bows") if f is not physf and not f.essence][:4]
five_b = [m.AX.Target(f, ("T1",)) for f in others] + [m.AX.Target(physf, ("T1", "T2"))]
GAME = StackGame(9); actions.clear(); a.stop_event.clear(); a.pause_event.clear()
a._run(dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=5, stall_limit=3, action_ms=1,
            copy_ms=1, need=1, dry_run=False), five_b)
msgs = []
while True:
    try: msgs.append(a.q.get_nowait())
    except queue.Empty: break
done = [x for x in msgs if x[0] == "done"][0]
assert done[2] == "MATCH FOUND" and GAME.n == 1 and not GAME.lifted, done
print("5 stats, stop at any one OK:", done[4])

# 2026-12-22: the cost simulation cuts a try off after so many orbs, and those tries counted as hits. Two T1 mods on a
# bow showed about 22,000 Chaos; it is about 49,000. The average is now all orbs used / real hits.
bow = m.AX.ModPool().data["Bows"]["Fanatic Bow"]
pair = [m.AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1", "T2")),
        m.AX.Target(a.affixes.family("Bows", "Suffix", "LocalIncreasedAttackSpeed"), ("T1", "T2"))]
full = m.AX.simulate(bow, pair, 2, 82, "None", trials=600, max_rolls=10**7, seed=11)
real = sum(full["rolls"]) / len(full["rolls"])
assert not full["capped"]
cut = m.AX.summarize(m.AX.simulate(bow, pair, 2, 82, "None", trials=1500, max_rolls=int(real * 0.7), seed=12))
assert cut["capped"] > 500 and abs(cut["mean"] / real - 1) < 0.12, ("cut off tries aren't hits", cut, real)
assert abs(cut["p90"] / (real * 2.303) - 1) < 0.15 and cut["median"] < cut["mean"] < cut["p90"], ("9 in 10", cut, real)
same = m.AX.summarize(full)
assert same["mean"] == real and same["p90"] == full["rolls"][540], "nothing cut off: as before"
# a budget of orbs over all tries keeps rare goals quick and gives the same average
few = m.AX.summarize(m.AX.simulate(bow, pair, 2, 82, "None", trials=10**6, max_rolls=10**7, seed=13, budget=int(real * 400)))
assert 330 < few["trials"] < 480 and abs(few["mean"] / real - 1) < 0.15, ("budget", few, real)
# hardly a hit: no average, only "more than"
rare = m.AX.summarize(m.AX.simulate(bow, pair, 2, 82, "None", trials=3, max_rolls=5, seed=1))
assert rare["mean"] is None and rare["p90"] is None and 0 < rare["floor"] < real, ("too few hits for an average", rare)
b.targets = list(pair)
b._show_estimate(rare)
txt = b.est_lbl.config.call_args_list[-1][1]["text"]
assert txt.startswith("More than ") and "≈" not in txt and b._est_mean is None, txt
b._est_weighted = True
b._show_estimate(cut)
txt = b.est_lbl.config.call_args_list[-1][1]["text"]
assert txt.startswith(f"≈ {cut['mean']:,.0f} "), txt
p3 = m.StatPicker(b)
p3._show_calc(p3._calc_seq, rare, pair, 2)
assert p3.cost_big.config.call_args_list[-1][1]["text"].startswith("More than "), p3.cost_big.config.call_args_list[-1]
p3._show_calc(p3._calc_seq, cut, pair, 2)
assert "9 in 10 within" in p3.cost_text.config.call_args_list[-1][1]["text"]
print("cost of rare goals: cut off tries aren't hits OK")

# 2026-12-22: how many mods a rare holds. Jewels have 2 prefixes and 2 suffixes (poe2wiki, Crafting), and some bases say
# so themselves ("+1 Prefix Modifier allowed"). The cost, the odds per orb and Stop at counted 3 and 3 for all.
mp = b.pool
assert [mp.slots(*x) for x in (("Bows", "Fanatic Bow"), ("Jewels", "Ruby"), ("Rings", "Dusk Ring"),
        ("Rings", "Penumbra Ring"), ("Amulets", "Absent Amulet"), ("Amulets", "Twisted Amulet"), ("Rings", ""))] == [
        (3, 3), (2, 2), (4, 2), (5, 1), (2, 2), (2, 3), (3, 3)], "slots per base"
ring = {f.family: f for f in b.affixes.families("Rings")}
life = m.AX.Target(ring["IncreasedLife"], ("T1", "T2"))
dusk = mp.data["Rings"]["Dusk Ring"]
plain = m.AX.odds_per_orb(dusk, life.family, life.tiers)
assert abs(m.AX.odds_per_orb(dusk, life.family, life.tiers, room=(4, 2)) / plain - (4 / 6) / 0.5) < 1e-9
sim = m.AX.simulate(dusk, [life], 1, 82, "None", trials=3000, seed=4, room=(4, 2), max_rolls=10**6)
per = m.AX.odds_per_orb(dusk, life.family, life.tiers, room=(4, 2))
assert abs(sim["p_first"] / per - 1) < 0.01 and abs(sum(sim["rolls"]) / 3000 * per - 1) < 0.08, (sim["p_first"], per)
_ruby = {r[1] for r in mp.data["Jewels"]["Ruby"]["prefix"]}
jew = [t for t in (m.AX.Target(f, ("T1",)) for f in b.affixes.families("Jewels") if f.affix == "Prefix")
       if m.AX.target_ids(t) & _ruby][:3]
assert m.max_need(jew, 3, mp) == 3 and m.max_need(jew, mp.slots("Jewels", "Ruby"), mp) == 2, "a jewel holds 2 prefixes"
b.set_targets("Jewels", jew, "Ruby")
assert b.need_max() == 2, b.need_max()
seen = {}
_sim = m.AX.simulate
m.AX.simulate = lambda *a_, **k: (seen.update(k), _sim(*a_, **dict(k, trials=5, budget=2000)))[1]
b.update_estimate(); import time as _t; _t.sleep(1.0)
assert seen.get("room") == (2, 2), seen
seen.clear()
p4 = m.StatPicker(b); p4._start_calc(); _t.sleep(1.0)
assert seen.get("room") == (2, 2), seen
m.AX.simulate = _sim
print("prefix and suffix slots per base OK")

# 2026-12-22 (numbers review): a rare tablet holds 2 + 2 mods (poe2wiki "Precursor tablet", exiledbench.com tablet guide)
assert mp.slots("Tablet", "Breach Tablet") == (2, 2) and mp.slots("Waystones", "") == (3, 3), "tablet slots"

# the cost can start from the item itself: its own mods, open slots and every fractured mod
AS = m.AX.Target(a.affixes.family("Bows", "Suffix", "LocalIncreasedAttackSpeed"), ("T1", "T2"))
PH = m.AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1", "T2"))
rows = {k: {r[1]: r for r in bow[k]} for k in ("prefix", "suffix")}
def mod(kind, i, frac=False):
    r = [x for x in rows[kind].values() if x[1] not in m.AX.target_ids(AS) | m.AX.target_ids(PH)]
    seen, out = set(), []
    for x in r:                                   # i-th mod of its own group
        if not set(x[4]) & seen and not set(x[4]) & {"IncreasedAttackSpeed", "LocalPhysicalDamagePercent"}:
            seen |= set(x[4]); out.append(x)
    return (kind, out[i][1], out[i][4], frac)
def by_hand(start, targets, tries, seed, room=(3, 3)):
    """The same model written again the slow, plain way: remove one free mod, add one to any side with room."""
    import random
    rnd, total = random.Random(seed), 0
    want = [m.AX.target_ids(t) for t in targets]
    for _ in range(tries):
        item = [list(x) for x in start]
        while not all(any(x[1] in w for x in item) for w in want):
            total += 1
            item.remove(rnd.choice([x for x in item if not x[3]]))
            held = set().union(*(set(x[2]) for x in item)) if item else set()
            sides = [k for k, n in zip(("prefix", "suffix"), room) if sum(1 for x in item if x[0] == k) < n]
            can = [(k, r) for k in sides for r in m.AX.eligible(bow[k], 82, 0) if r[3] > 0 and not set(r[4]) & held]
            k, r = rnd.choices(can, weights=[r[3] for _k, r in can])[0]
            item.append([k, r[1], r[4], False])
    return total / tries
sim = lambda start, targets, seed=1, trials=1500, **k: m.AX.summarize(m.AX.simulate(
    bow, targets, len(targets), 82, trials=trials, max_rolls=10**7, seed=seed, start=start, **k))["mean"]
four = [mod("prefix", 0), mod("prefix", 1), mod("suffix", 0), mod("suffix", 1)]
six = four + [mod("prefix", 2), mod("suffix", 2)]
plain = m.AX.summarize(m.AX.simulate(bow, [AS], 1, 82, "None", trials=1500, max_rolls=10**7, seed=2))["mean"]
assert abs(sim(six, [AS]) / plain - 1) < 0.1, ("a full rare without anything wanted: as a random one", sim(six, [AS]), plain)
got, hand = sim(four, [AS]), by_hand(four, [AS], 120, 3)
assert abs(got / hand - 1) < 0.3, ("4 mods: the new one can land on either side", got, hand)
frac2 = [mod("prefix", 0, True), mod("prefix", 1, True), mod("prefix", 2), mod("suffix", 0), mod("suffix", 1), mod("suffix", 2)]
got, hand = sim(frac2, [AS]), by_hand(frac2, [AS], 120, 4)
assert abs(got / hand - 1) < 0.3 and got < plain * 0.85, ("two fractured prefixes: suffixes are rolled more often", got, hand, plain)
# the item already has one of the two: cheaper than from scratch
class Ids:
    """A target made of any mod ids: here every tier of one stat, so the start of a try really matters."""
    def __init__(s, kind, i): s.family, s.tiers, s.ids = s, (), {r[1] for r in bow[kind] if set(r[4]) == set(mod(kind, i)[2])}
    def rows(s, _t): return [{"Mod ID": x} for x in s.ids]
A1, B1 = Ids("suffix", 3), Ids("prefix", 3)
has = four + [mod("prefix", 2), mod("suffix", 3)]
got, hand, far = sim(has, [A1, B1], trials=4000), by_hand(has, [A1, B1], 500, 5), sim(six, [A1, B1], trials=4000)
assert abs(got / hand - 1) < 0.15 and got < far * 0.9, ("starts from what the item has", got, hand, far)
stuck = [mod("prefix", i, True) for i in range(3)] + [mod("suffix", 0)]
r = m.AX.simulate(bow, [PH], 1, 82, trials=5, max_rolls=300, seed=6, start=stuck)
assert r["capped"] == 5, ("three fractured prefixes leave no room for a prefix", r)
# a stand-in for an unknown fractured mod is never one to keep out: that try could not end
bad = {r[1] for r in bow["prefix"][: len(bow["prefix"]) * 3 // 4]}
r = m.AX.simulate(bow, [AS], 1, 82, "Prefix", trials=60, max_rolls=10**6, seed=7, avoid=bad)
assert not r["capped"], ("the fractured stand-in was a mod to keep out", r["capped"])
# "9 in 10" when the item has the rare part already: many tries are quick, the others start from nothing. With tries cut
# off by the budget the page must still say about what a run without a budget says (16,100 was shown for 18,100)
class Few:
    """A target of one single mod id."""
    def __init__(s, i): s.family, s.tiers, s.i = s, (), i
    def rows(s, _t): return [{"Mod ID": s.i}]
rare1 = mod("suffix", 3)
half = four + [mod("prefix", 2), rare1]
both = [Few(rare1[1]), Ids("prefix", 3)]               # one mod it has, and any tier of a stat it hasn't
truth = m.AX.simulate(bow, both, 2, 82, trials=4000, max_rolls=10**8, seed=11, start=half)["rolls"]
real90, real50 = truth[3600], truth[2000]
shown90, shown50 = [], []
for seed in range(20, 32):
    cut = m.AX.simulate(bow, both, 2, 82, trials=600, max_rolls=10**8, seed=seed, start=half, budget=sum(truth) // 25)
    assert cut["capped"] == 1, cut["capped"]
    r = m.AX.summarize(cut)
    shown90.append(r["p90"]); shown50.append(r["median"])
assert abs(sum(shown90) / 12 / real90 - 1) < 0.06, ("9 in 10 with cut off tries", sum(shown90) / 12, real90)
assert abs(sum(shown50) / 12 / real50 - 1) < 0.15, ("half of them", sum(shown50) / 12, real50)
# how lucky a run was goes by the same tries, not by a fixed chance per orb
full = m.AX.summarize(m.AX.simulate(bow, both, 2, 82, trials=2000, max_rolls=10**8, seed=12, start=half))
import poe2_luck as LK
n, real = truth[600], sum(1 for x in truth if x > truth[600]) / len(truth)
assert abs(LK.run_share(full, n)[0] - real) < 0.04, ("luck from the tries", LK.run_share(full, n), real)
assert LK.geometric_share(1 / full["mean"], n)[0] - real > 0.08, ("a fixed chance per orb says something else", n, real,
                                                               LK.geometric_share(1 / full["mean"], n))
assert LK.run_share(None, 5) is None and LK.run_share({"mean": None}, 5) is None
flat = m.AX.summarize({"rolls": sorted([100] * 9 + [900] * 10), "capped": 0, "p_first": 0})
assert LK.run_share(flat, 100) == (10 / 19, 0) and LK.run_share(flat, 1000) == (0, 1) and LK.run_share(flat, 900) == (0, 9 / 19), LK.run_share(flat, 100)
print("cost from the item's own mods OK")

# numbers are shown with no more digits than the simulation is good for
assert [m.AX.about(x, h) for x, h in ((44776, 57), (44776, 600), (1236.4, 600), (186.2, 600), (44776, 12), (7.4, 600), (63.9, 40), (0.6, 600))] == \
    [45000, 44800, 1240, 186, 40000, 7, 64, 1], [m.AX.about(x, h) for x, h in ((44776, 57), (44776, 600), (1236.4, 600))]
# fewer than 10 hits: only "more than"
r = m.AX.summarize({"rolls": [100] * 30, "capped": 21, "p_first": 0})
assert r["mean"] is None and 0 < r["floor"] < 3000 / 9, r
r = m.AX.summarize({"rolls": [100] * 30, "capped": 20, "p_first": 0})
assert r["mean"] == 300, r
# only mods to keep out: nearly every random rare is fine already, and the few that aren't give the average
poolr = b.pool.data["Rings"]["Sapphire Ring"]
chaosres = {r[1] for r in poolr["suffix"] if r[0] == "ChaosResistance"}
r = m.AX.simulate(poolr, [], 0, 82, "None", trials=300, max_rolls=10**6, seed=13, avoid=chaosres)
assert len(r["rolls"]) > 250 and not r["easy"], ("a few tries aren't an average", len(r["rolls"]))
print("rounding OK")

# 2026-12-22 (numbers review): a cost never stays on the page for a goal it wasn't worked out for
last = lambda w: next((c[1]["text"] for c in reversed(w.config.call_args_list) if "text" in c[1]), "")
_after, later = b.after, []
b.after = lambda ms, fn=None, *x: later.append(fn)
class Now:                                             # threads run at once
    def __init__(s, target=None, args=(), daemon=None): s.t, s.a = target, args
    def start(s): s.t(*s.a)
_Thread, m.threading.Thread = m.threading.Thread, Now
m.AX.simulate = lambda *a_, **k: {"rolls": [len(a_[1]) * 100] * 50, "capped": 0, "p_first": 0, "easy": False}
b._est_weighted = True
b.set_targets("Bows", [AS, PH], "Fanatic Bow")
b.set_targets("Bows", [AS], "Fanatic Bow")
two, one = later[-2:]
one(); two()                                           # the older one comes in last
assert "≈ 100 " in last(b.est_lbl) and b._est_mean == 100, last(b.est_lbl)
later.clear()
p5 = m.StatPicker(b); p5.last = {"mean": 189.0, "median": 1, "p90": 1, "floor": None, "hits": 600}
p5.after = b.after
p5._start_calc()
assert p5.last is None, "the stats window forgets the old cost when it starts a new one"
# the stats window changes the page's own settings (item level, fractured mod, kind of orb): closing it with the X left the
# old cost standing, and so did "Use these stats" in the quarter second before a change was worked out
for key, value in (("est_ilvl", 70), ("est_fractured", "Suffix"), ("est_chaos_tier", "Perfect")):
    b.vars["est_ilvl"].set(82); b.vars["est_fractured"].set("None"); b.vars["est_chaos_tier"].set("Orb")
    b.set_targets("Bows", [AS], "Fanatic Bow", {"mean": 189.0, "median": 131, "p90": 435, "floor": None, "hits": 600, "capped": 0})
    p9 = m.StatPicker(b); p9.after = b.after
    later.clear(); p9.close()
    assert not later, "nothing changed: nothing to work out again"
    p9 = m.StatPicker(b); p9.after = b.after
    b.vars[key].set(value); p9._recalc()
    later.clear(); p9.close()
    assert later and "189" not in last(b.est_lbl), (key, "closed with the X", last(b.est_lbl))
    b.set_targets("Bows", [AS], "Fanatic Bow", {"mean": 189.0, "median": 131, "p90": 435, "floor": None, "hits": 600, "capped": 0})
    p9 = m.StatPicker(b); p9.after = b.after; p9.last = {"mean": 77.0, "median": 53, "p90": 177, "floor": None, "hits": 600, "capped": 0}
    p9._recalc(); later.clear(); p9._ok()
    assert "77" not in last(b.est_lbl) and later, (key, "used before it was worked out again", last(b.est_lbl))
b.vars["est_ilvl"].set(82); b.vars["est_chaos_tier"].set("Orb")
# the page says what the cost is for, and what an unlucky run needs
b.vars["est_fractured"].set("Prefix")
b.set_targets("Bows", [AS], "Fanatic Bow", {"mean": 189.0, "median": 131, "p90": 435, "floor": None, "hits": 600, "capped": 0})
assert "item level 82" in last(b.class_lbl) and "a prefix is fractured" in last(b.class_lbl), last(b.class_lbl)
assert "189 Chaos (estimate)" in last(b.est_lbl) and "9 in 10 within 435" in last(b.est_lbl), last(b.est_lbl)
b.vars["est_fractured"].set("Prefix|LocalPhysicalDamagePercent"); b.refresh_cost()
assert "fractured: #% increased Physical Damage" in last(b.class_lbl), last(b.class_lbl)
b.vars["est_fractured"].set("None"); b.refresh_cost()
assert "fractured" not in last(b.class_lbl), last(b.class_lbl)
assert m.DEFAULTS["est_fractured"] == "None", "a new player's items aren't fractured"
# the luck card: from the tries behind the cost, with the cost card's digits, and no verdict when the item had a part already
cards = []; b._luck_show = cards.append; b.vars["dry_run"].set(False); b._run_rx = None; b._run_had = 0
b._est_weighted = True
b._show_estimate({"mean": 44776.0, "median": 9000, "p90": 90000, "floor": None, "hits": 57, "capped": 0, "runs": [100] * 9 + [900] * 10,
                  "cut": [], "own": False})
b._luck_after_chaos(100, "MATCH FOUND")
assert abs(cards[-1]["share"][0] - 10 / 19) < 1e-9 and "45,000 Chaos" in cards[-1]["sub"], cards[-1]
b._run_had = 1
b._luck_after_chaos(100, "MATCH FOUND")
assert cards[-1]["share"] is None and "had 1 of your stats" in cards[-1]["sub"], cards[-1]
b._run_had = 0
# too many of one side for the fractured mod: it can't happen, whatever the odds
ring3 = [m.AX.Target(ring[f], ("T1", "T2")) for f in ("IncreasedLife", "IncreasedMana")] + \
        [m.AX.Target(next(f for n, f in ring.items() if f.affix == "Prefix" and "Cold" in n and "Damage" in n), ("T1", "T2"))]
b.vars["est_fractured"].set("Prefix"); b.vars["need"].set(3)
later.clear()
b.set_targets("Rings", ring3, "Sapphire Ring")
txt = last(b.est_lbl)
assert "More than" not in txt and "≈" not in txt and "fractured prefix" in txt and not later, txt
b.vars["est_fractured"].set("None")
b.set_targets("Rings", ring3, "Sapphire Ring")
assert later, "without a fractured mod it is worked out"
later.pop()()
assert "≈ 300 " in last(b.est_lbl), last(b.est_lbl)
# the stat that is set as fractured is picked too: it is on the item, so it counts as one of them, and the page says so
b.vars["est_fractured"].set("Prefix|IncreasedLife"); b.vars["need"].set(2)
later.clear()
b.set_targets("Rings", ring3[:2], "Sapphire Ring")
assert later, last(b.est_lbl)
later.pop()()
assert "your fractured +# to maximum Life counts as one" in last(b.est_lbl), last(b.est_lbl)
p6 = m.StatPicker(b); p6.after = b.after; p6.need_var.set("2"); later.clear(); p6._start_calc()
assert later, last(p6.cost_text)
later.pop()()
assert "Your fractured +# to maximum Life counts as one" in last(p6.cost_text), last(p6.cost_text)
p6.need_var.set("1"); later.clear(); p6._start_calc()
assert not later and "already" in last(p6.cost_text), last(p6.cost_text)
# a fractured mod that only shares the group blocks the stat (attack speed of a Bloodforged mod and so on)
top_life = m.AX.Target(ring["IncreasedLife"], ("T1",))
level = {x[1]: x[2] for x in b.pool.data["Rings"]["Sapphire Ring"]["prefix"]}
b.vars["est_ilvl"].set(min(level[i] for i in m.AX.target_ids(top_life)) - 1)
b.set_targets("Rings", [top_life], "Sapphire Ring")
b.vars["need"].set(1); b.update_estimate()
assert "already" not in last(b.est_lbl) and "Life" in last(b.est_lbl), ("the fractured one can't be the T1 there", last(b.est_lbl))
b.vars["est_ilvl"].set(82)
b.vars["est_fractured"].set("Prefix")
# an item level too low for the tier, or no place left at all: it said "More than 810,000 Chaos" for what can't happen
def says(cls, targets, base, need=1, ilvl=82, frac="None", orb="Orb"):
    """[(what it says, is a cost worked out?)] on the page and in the stats window."""
    for k, v in dict(est_ilvl=ilvl, est_fractured=frac, need=need, est_chaos_tier=orb).items():
        b.vars[k].set(v)
    later.clear(); b.set_targets(cls, targets, base)
    out = [(last(b.est_lbl), bool(later))]
    w = m.StatPicker(b); w.after = b.after; w.need_var.set(str(need)); later.clear(); w._start_calc()
    return out + [(last(w.cost_text), bool(later))]
bfam = lambda name, side="Prefix": b.affixes.family("Bows", side, name)
merciless = m.AX.Target(bfam("LocalPhysicalDamagePercent"), ("T1",))
for txt, works in says("Bows", [merciless], "Fanatic Bow", ilvl=75):
    assert not works and "item level 75" in txt and "82" in txt and "Physical Damage" in txt, txt
for need, want in ((1, True), (2, False)):
    for txt, works in says("Bows", [merciless, m.AX.Target(AS.family, ("T1", "T2"))], "Fanatic Bow", need=need, ilvl=75):
        assert works == want and (want or "item level 75" in txt), ("one of the two can still roll", need, txt)
for txt, works in says("Bows", [m.AX.Target(bfam("LocalPhysicalDamagePercent"), ("T1", "T2"))], "Fanatic Bow", ilvl=75):
    assert works, ("T2 is fine at 75", txt)
life2 = m.AX.Target(ring["IncreasedLife"], ("T1", "T2"))
assert b.pool.slots("Rings", "Tenebrous Ring")[0] == 1, b.pool.slots("Rings", "Tenebrous Ring")
for txt, works in says("Rings", [life2], "Tenebrous Ring", frac="Prefix"):
    assert not works and "no prefix" in txt and "Fractured" in txt, ("its one prefix is the fractured one", txt)
for txt, works in says("Rings", [life2], "Tenebrous Ring"):
    assert works, txt
es = next(f for f in b.affixes.families("Body Armours") if f.label() == "+# to maximum Energy Shield" and not f.essence)
for txt, works in says("Body Armours", [m.AX.Target(es, ("T1", "T2"))], "Warlord Cuirass"):
    assert not works and "can't roll on" in txt.lower() and "Energy Shield" in txt, ("an armour base has no energy shield", txt)
for k, v in dict(est_ilvl=82, est_fractured="Prefix", need=1, est_chaos_tier="Orb").items():
    b.vars[k].set(v)
# no more digits than the simulation is good for, and no average to be lucky against when the weights aren't known
m.AX.simulate = lambda *a_, **k: {"rolls": [44776] * 40, "capped": 0, "p_first": 0, "easy": False}
b.vars["chaos_per_div"].set("120"); b.vars["ex_per_chaos"].set("30"); b.vars["est_chaos_tier"].set("Orb")
later.clear(); b.set_targets("Bows", [AS], "Fanatic Bow"); later.pop()()
assert "≈ 45,000 " in last(b.est_lbl) and "370 Divine" in last(b.est_lbl).split("·")[2], last(b.est_lbl)
b._est_weighted = False
b._show_estimate({"mean": 50.0, "median": 30, "p90": 100, "floor": None, "hits": 600, "capped": 0, "trials": 600, "p_first": 0})
assert last(b.est_lbl).startswith("Best case") and b._est_mean is None, (last(b.est_lbl), b._est_mean)
m.AX.simulate, m.threading.Thread = _sim, _Thread
b.after = _after
print("costs on the page belong to the goal OK")

# the odds beside each stat go by the fractured mod too, like the cost: with a fractured prefix 3 of the 5 mods that can
# leave are suffixes
p7 = m.StatPicker(b); p7._select_class("Bows")
b.vars["est_fractured"].set("None"); free = p7._row_odds(bow, AS.family, ("T1",), 82)
b.vars["est_fractured"].set("Prefix"); fr = p7._row_odds(bow, AS.family, ("T1",), 82)
assert abs(fr / free - 0.6 / 0.5) < 1e-9, (free, fr)
print("odds beside each stat OK")
