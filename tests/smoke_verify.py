# Roll verification: late copies, identical rolls, last-attempt hits, a clipboard that will not clear.
# Run: python tests/smoke_verify.py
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
MOUSE={"at":(0,0)}
pg.moveTo=lambda x,y,**k: (actions.append(("move",x,y)), MOUSE.__setitem__("at",(x,y)))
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
MISS='{ Prefix Modifier "Heavy" (Tier: 6) — Damage }\n80(75-89)% increased Physical Damage\n'
OTHER='{ Prefix Modifier "Serrated" (Tier: 5) — Damage }\n95(90-104)% increased Physical Damage\n'
HIT='{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage\n'
def item(r): return BASE+'{ Suffix Modifier "of Renown" (Tier: 2) — Speed }\n15(14-16)% increased Attack Speed\n'+r
class Game:
    """seq: the roll after each orb. lag: a copy shows the item as it was `lag` copies ago (late update).
    stuck: clipboard writes fail."""
    def __init__(s, seq, lag=0, stuck=False):
        s.seq=list(seq); s.state=MISS; s.held=None; s.n=0; s.hist=[MISS]*(lag+1); s.lag=lag; s.stuck=stuck
    def click(s,b):
        if b=="right": s.held=1
        elif s.held: s.held=None; s.n+=1; s.state=s.seq.pop(0) if s.seq else MISS
    def copy(s):
        if MOUSE["at"]==(10,20):   # the orb position: a full Chaos Orb stack
            clip["t"]="Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 20/20\n"; return
        s.hist.append(s.state); clip["t"]=item(s.hist[-1-s.lag])
def stuck_copy(t):
    if GAME.stuck: raise OSError("clipboard busy")
    clip["t"]=t
pc.copy=stuck_copy
GAME=Game([])
import poe2_roller as m
m.VO.game_in_front = lambda: True                    # not another window on this PC
import tempfile; m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")   # its own settings: tests run side by side
m.time.sleep=lambda s: None
a=m.App(); a._sleep=lambda ms: None
a.clog.enabled = False   # tests never write a craft log
fam=a.affixes.family("Bows","Prefix","LocalPhysicalDamagePercent")
T=[m.AX.Target(fam,("T1",))]
def run(game, **over):
    global GAME; GAME=game; clip["t"]=""
    cfg=dict(orb_x=10,orb_y=20,item_x=300,item_y=400,max_chaos=50,stall_limit=3,action_ms=1,copy_ms=1,
             verify_ms=600,need=1,dry_run=False); cfg.update(over)
    a.stop_event.clear(); a.pause_event.clear(); a._run(cfg,T)
    msgs=[]
    while True:
        try: msgs.append(a.q.get_nowait())
        except queue.Empty: break
    return [x for x in msgs if x[0]=="done"][0], game
ok=[]
def check(c, what):
    assert c, what; ok.append(what)
d,g=run(Game([MISS,HIT,OTHER,MISS]))
check(d[2]=="MATCH FOUND" and g.n==2 and g.state==HIT, "normal: hit on orb 2")
d,g=run(Game([MISS,HIT,OTHER,MISS],lag=1))
check(d[2]=="MATCH FOUND" and g.n==2 and g.state==HIT, "late copy: waits, no orb over the hit")
d,g=run(Game([MISS,HIT,OTHER],lag=2))
check(d[2]=="MATCH FOUND" and g.n==2 and g.state==HIT, "two copies late: still waits")
d,g=run(Game([MISS,HIT],lag=1),max_chaos=2)
check(d[2]=="MATCH FOUND" and g.state==HIT, "late copy on the last allowed orb is reported as a hit")
d,g=run(Game([MISS,MISS,HIT]))
check(d[2]=="MATCH FOUND" and g.n==3, "identical roll counts as a stall and goes on")
d,g=run(Game([MISS]*10,lag=0),max_chaos=50)
check(d[2]=="STOPPED" and "did not change" in d[4] and g.n==3, "out of orbs: stops after the stall limit")
d,g=run(Game([HIT],stuck=True))
check(d[2]=="ERROR" and g.n==0, "clipboard that won't clear: stops before any orb")
print(f"{len(ok)} checks passed")
