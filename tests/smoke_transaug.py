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

import poe2_roller as m, random, json
AXm=m.AX
rng=random.Random(5)
d=AXm.AffixData(); pool=AXm.ModPool().data["Wands"]["All"]
names={}
for f in d.families("Wands"):
    for tier in ("T1","T2"):
        for r in f.tiers.get(tier,[]): names[r["Mod ID"]]=(r["Affix name"], r["Mod"])
def mod_text(mid, kind):
    nm, txt = names.get(mid, ("Junky", "+(1-2) to Junk"))
    import re
    line = re.sub(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", lambda mm: mm.group(1)+"("+mm.group(1)+"-"+mm.group(2)+")", txt.split(" / ")[0])
    return '{ %s Modifier "%s" (Tier: 1) — x }\n%s\n' % (kind.title(), nm, line)
class Inv:
    def __init__(s, n_items, x1=100,y1=500,x2=980,y2=800,cols=12,rows=5, cls="Wands"):
        s.x1,s.y1,s.px,s.py=x1,y1,(x2-x1)/(cols-1),(y2-y1)/(rows-1); s.cols,s.rows=cols,rows
        s.items={}
        for i in range(n_items): s.items[(i//cols, i%cols)]={"cls":cls,"rar":"Normal","mods":[]}
        s.held=None; s.mouse=(0,0); s.trans=0; s.aug=0
    def cell(s):
        x,y=s.mouse; c=round((x-s.x1)/s.px); r=round((y-s.y1)/s.py)
        return (r,c) if abs(x-(s.x1+c*s.px))<3 and abs(y-(s.y1+r*s.py))<3 else None
    def click(s,b):
        x,y=s.mouse
        if b=="right": s.held="trans" if (x,y)==(10,20) else "aug" if (x,y)==(30,40) else None; return
        it=s.items.get(s.cell())
        if not it or not s.held: s.held=None; return
        if s.held=="trans" and it["rar"]=="Normal":
            k=rng.choice(["prefix","suffix"]); mm=rng.choice(AXm.eligible(pool[k],82,0)); it["rar"]="Magic"; it["mods"].append((k,mm[1])); s.trans+=1
        elif s.held=="aug" and it["rar"]=="Magic" and len(it["mods"])==1:
            k="suffix" if it["mods"][0][0]=="prefix" else "prefix"; mm=rng.choice(AXm.eligible(pool[k],82,0)); it["mods"].append((k,mm[1])); s.aug+=1
        s.held=None
    def copy(s):
        it=s.items.get(s.cell())
        if not it: clip["t"]=""; return
        clip["t"]="Item Class: %s\nRarity: %s\nBase\n--------\nItem Level: 82\n--------\n" % (it["cls"],it["rar"]) + "".join(mod_text(mid,k) for k,mid in it["mods"])
pg.moveTo=lambda x,y,**k: setattr(GAME,"mouse",(x,y))
a=m.App()
sd=AXm.Target(d.family("Wands","Prefix",[f.family for f in d.families("Wands") if "SpellDamage" in f.family and f.affix=="Prefix"][0]),("T1","T2"))
cs=AXm.Target(d.family("Wands","Suffix",[f.family for f in d.families("Wands") if "CastSpeed" in f.family][0]),("T1","T2"))
def run(targets, need, n_items=60, cells=None, **over):
    global GAME; GAME=Inv(n_items)
    cfg=dict(ta_trans_x=10,ta_trans_y=20,ta_aug_x=30,ta_aug_y=40,ta_max_bases=60,action_ms=1,copy_ms=1,mode="inventory",
             use_aug=True,stop_on_hit=True,need=need,dry_run=False)
    cfg.update(over)
    cfg["cells"]=cells or [(r,c,int(round(GAME.x1+c*GAME.px)),int(round(GAME.y1+r*GAME.py))) for r in range(5) for c in range(12)]
    a.stop_event.clear(); a.pause_event.clear()
    a._ta_run(cfg,targets)
    msgs=[]
    while True:
        try: msgs.append(a.q.get_nowait())
        except queue.Empty: break
    done=[x for x in msgs if x[0]=="ta_done"][0]; st=[x for x in msgs if x[0]=="ta_stats"][-1][1]
    hits=[x for x in msgs if x[0]=="cell" and x[3]=="hit"]
    return done[1:3], st, (GAME.trans, GAME.aug), len(hits)
print("spell dmg, stop on hit:", run([sd],1))
print("spell dmg, keep going:", run([sd],1,stop_on_hit=False))
print("sd or cs, keep going:", run([sd,cs],1,stop_on_hit=False))
print("sd AND cs, keep going:", run([sd,cs],2,stop_on_hit=False))
print("no augment:", run([sd],1,stop_on_hit=False,use_aug=False))
print("dry run:", run([sd],1,dry_run=True))
print("only 5 bases filled (rest empty):", run([sd],1,n_items=5,stop_on_hit=False))
G=Inv(1); 
print("single item:", run([sd],1,n_items=1,mode="single",cells=[(0,0,100,500)]))
# odds vs measured over many bases
tot=0; hits=0
for i in range(8):
    r=run([sd],1,stop_on_hit=False); tot+=r[1]["bases"]; hits+=r[3]
o=a.ta_odds([sd],1,"All",82); print(f"measured 1 hit per {tot/max(hits,1):.1f} bases over {tot}; formula says {1/o['p']:.1f}")
