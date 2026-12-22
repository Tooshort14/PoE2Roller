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
for n in ("Frame","Label","Canvas","Text","Toplevel","Listbox","Button"): setattr(tk,n,W)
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
