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
