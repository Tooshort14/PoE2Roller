# Craft planner "Run in game" and the Stash scanner, against a fake game (no real clicks).
# Run: python tests/smoke_route.py
import sys, types, os, queue, threading, time as _time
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
actions=[]
pg=types.ModuleType("pyautogui"); pg.FAILSAFE=True; pg.PAUSE=0
class FailSafeException(Exception): pass
pg.FailSafeException=FailSafeException
mouse={"at":(0,0)}
pg.moveTo=lambda x,y,**k: (actions.append(("move",x,y)), mouse.__setitem__("at",(x,y)))
pg.click=lambda button="left": (actions.append(("click",button,mouse["at"])), GAME.click(button, mouse["at"]))
pg.hotkey=lambda *k: GAME.copy(mouse["at"])
pg.keyDown = lambda k: pg.hotkey("ctrl", "alt", "c") if k == "c" else None   # send_copy: keys down, a hold, keys up
pg.keyUp = lambda k: None
pg.position=lambda: (111,222)
clip={"t":""}
pc=types.ModuleType("pyperclip"); pc.copy=lambda t: clip.__setitem__("t",t); pc.paste=lambda: clip["t"]
pn=types.ModuleType("pynput"); kb=types.ModuleType("pynput.keyboard"); kb.Listener=W; pn.keyboard=kb
sys.modules.update({"pyautogui":pg,"pyperclip":pc,"pynput":pn,"pynput.keyboard":kb})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# mod blocks (Bows): P = prefix, S = suffix
HIT=("Prefix",'{ Prefix Modifier "Merciless" (Tier: 1) — Damage }\n175(170-179)% increased Physical Damage')
P1=("Prefix",'{ Prefix Modifier "Heavy" (Tier: 6) — Damage }\n80(75-89)% increased Physical Damage')
P2=("Prefix",'{ Prefix Modifier "Glinting" (Tier: 4) — Damage }\nAdds 10(8-12) to 20(18-22) Physical Damage')
P3=("Prefix",'{ Prefix Modifier "Frosted" (Tier: 4) — Damage }\nAdds 10(8-12) to 20(18-22) Cold Damage')
S1=("Suffix",'{ Suffix Modifier "of Renown" (Tier: 2) — Speed }\n15(14-16)% increased Attack Speed')
S2=("Suffix",'{ Suffix Modifier "of the Kiln" (Tier: 2) — Fire }\n+45(41-45)% to Fire Resistance')
S3=("Suffix",'{ Suffix Modifier "of Skill" (Tier: 3) — Speed }\n+3 to Level of all Projectile Skills')
POS={"Item":(500,500),"Orb of Transmutation":(10,10),"Orb of Augmentation":(20,10),"Regal Orb":(30,10),
     "Exalted Orb":(40,10),"Chaos Orb":(50,10),"Orb of Annulment":(60,10),"Omen of Sinistral Exaltation":(70,10),
     "Omen of Whittling":(80,10)}
NAME={v:k for k,v in POS.items()}

class Game:
    """A rough PoE2: the item under POS['Item']; right-click a stack picks it up, left-click on the item uses it.
    Omens are toggled by right-click, the next Exalted uses one up and the rest of the stack stays on (tried in the
    game, 23 Dec 2026). adds: the mods new rolls bring, in order.
    broke: the game ignores every use (out of currency)."""
    def __init__(s, rarity="Normal", mods=(), adds=(), broke=False, frac=()):
        s.rarity=rarity; s.mods=list(mods); s.adds=list(adds); s.held=None; s.omen=None; s.uses=[]
        s.broke=broke; s.frac=set(frac)
    def text(s):
        # like the game: a rare has its own name over the base, a magic item one line, a normal one the base
        head={"Rare":"Doom Song\nWarmonger Bow","Magic":"Heavy Warmonger Bow of Renown"}.get(s.rarity,"Warmonger Bow")
        t="Item Class: Bows\nRarity: "+s.rarity+"\n"+head+"\n--------\nItem Level: 82\n--------\n"
        for k,b in s.mods:
            t+=(b.replace("{ ","{ Fractured ",1) if b in s.frac else b)+"\n"
        return t
    def roll(s, side=None):
        for i,m in enumerate(s.adds):
            if side is None or m[0]==side:
                return s.adds.pop(i)
    def click(s,b,at):
        name=NAME.get(at)
        if b=="right":
            if name and name.startswith("Omen"):
                if s.omens>0: s.omen=None if s.omen==name else name
            else: s.held=name
            return
        if name!="Item" or not s.held: return
        cur, s.held = s.held, None
        if s.broke: return
        s.uses.append(cur)
        free=[m for m in s.mods if m[1] not in s.frac]
        if cur=="Orb of Transmutation": s.rarity="Magic"; s.mods.append(s.roll())
        elif cur=="Orb of Augmentation": s.mods.append(s.roll())
        elif cur=="Regal Orb": s.rarity="Rare"; s.mods.append(s.roll())
        elif cur=="Exalted Orb":
            side="Prefix" if s.omen=="Omen of Sinistral Exaltation" else None
            s.omens-=bool(s.omen); s.omen=s.omen if s.omens>0 else None; s.mods.append(s.roll(side))
        elif cur=="Chaos Orb":
            s.mods.remove(free[-1]); s.mods.append(s.roll())
        elif cur=="Orb of Annulment": s.mods.remove(free[-1])
    omens=99
    orbs=99   # 0: the orb stacks are empty (an empty cell copies nothing)
    def copy(s, at):
        n=NAME.get(at)
        if n=="Item": clip["t"]=s.text()
        elif n and n.startswith("Omen") and s.omens>0:
            clip["t"]="Item Class: Omen\nRarity: Currency\n"+n+"\n--------\nStack Size: %d/99\n"%s.omens
        elif n and not n.startswith("Omen") and s.orbs>0:
            clip["t"]="Item Class: Stackable Currency\nRarity: Currency\n"+n+"\n--------\nStack Size: 20/20\n"
GAME=Game()
import poe2_roller as m
import tempfile; m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")   # its own settings: tests run side by side
TL=m.TL
m.time.sleep=lambda s: None
m.game_at=lambda x,y: True; m.screen_part=lambda x,y,half: None; m.VO.game_in_front=lambda: True     # on Windows these look at the real screen
m.KY.copy_taken, m.KY.settings_file = lambda: False, lambda: ""          # not what this PC really has: another program with Ctrl+Alt+C, the player's own keys
a=m.App(); a._sleep=lambda ms: None
import tempfile, poe2_craftlog as CL
LOGDIR=tempfile.mkdtemp(prefix="p2r-log-")
a.clog=CL.CraftLog(LOGDIR)
fam=a.affixes.family("Bows","Prefix","LocalPhysicalDamagePercent")
T=[m.AX.Target(fam,("T1",))]
ok=[]
def check(c, what):
    assert c, what; ok.append(what)
def drain():
    out=[]
    while True:
        try: out.append(a.q.get_nowait())
        except queue.Empty: return out
def run(game, steps, resume=False, **over):
    global GAME; GAME=game; clip["t"]=""; actions.clear(); drain()
    cfg=dict(action_ms=1,copy_ms=1,verify_ms=200,max_total=50,need=1,dry_run=False,pos=dict(POS)); cfg.update(over)
    a.stop_event.clear(); a.pause_event.clear()
    th=threading.Thread(target=a._pl_run,args=(cfg,steps,T)); th.start()
    msgs=[]; t0=_time.time()
    while th.is_alive() and _time.time()-t0<20:
        for x in drain():
            msgs.append(x)
            if x[0]=="pl_hand" and resume:
                _time.sleep(0.02); a.pause_event.clear()
        _time.sleep(0.005)
    th.join(5); msgs+=drain()
    return [x for x in msgs if x[0]=="pl_done"][0], msgs
S=lambda k,**kw: dict({"kind":k,"tier":"Orb","omen":"None","repeat":"Once","max":1},**kw)

# rules (no game)
st=TL.item_state(Game("Rare",[P1,P2,P3,S1]).text())
check(st["prefix"]==3 and st["suffix"]==1 and st["rarity"]=="rare", "item_state counts prefixes/suffixes")
check(not TL.can_use(S("Exalted",omen="Sinistral Exaltation (prefix)"),st)[0], "no prefix Exalt on 3 prefixes")
check(TL.can_use(S("Exalted",omen="Dextral Exaltation (suffix)"),st)[0], "suffix Exalt fits")
check(not TL.can_use(S("Transmutation"),st)[0], "no Transmutation on a rare")
g=Game("Rare",[P1],frac=[P1[1]])
check(not TL.can_use(S("Chaos"),TL.item_state(g.text()))[0], "Chaos can't touch a fractured-only item")
check([n for n,_ in TL.run_slots([S("Chaos",tier="Perfect"),S("Exalted",omen="Sinistral Exaltation (prefix)"),S("Reforge")])]
      ==["Item","Perfect Chaos Orb","Omen of Sinistral Exaltation","Exalted Orb"], "positions a route needs")

# 1. a whole route from a normal base
d,_=run(Game(adds=[S1,P1,S2,HIT]),[S("Transmutation"),S("Augmentation"),S("Regal"),S("Exalted",repeat="Until done",max=3)])
check(d[1]=="MATCH FOUND" and GAME.uses==["Orb of Transmutation","Orb of Augmentation","Regal Orb","Exalted Orb"],
      "normal base: trans, aug, regal, exalt, stops on the hit")
# 2. steps that don't fit are skipped without a click
d,msgs=run(Game("Rare",[P1,S1],adds=[P2,HIT]),[S("Transmutation"),S("Chaos",repeat="Until done",max=5)])
check(d[1]=="MATCH FOUND" and "Orb of Transmutation" not in GAME.uses and GAME.uses==["Chaos Orb"]*2,
      "rare item: Transmutation skipped, Chaos until the hit")
check(any(x[0]=="log" and "skipped" in x[1] for x in msgs), "the skip is logged")
# 3. omen is activated right before the orb
d,_=run(Game("Rare",[P1,S1,S2],adds=[S3,HIT]),[S("Exalted",omen="Sinistral Exaltation (prefix)")])
clicks=[(x[1],NAME.get(x[2])) for x in actions if x[0]=="click"]
check(d[1]=="MATCH FOUND" and clicks==[("right","Omen of Sinistral Exaltation"),("right","Exalted Orb"),("left","Item"),
      ("right","Omen of Sinistral Exaltation")] and GAME.omen is None,
      "omen right-click, then orb, then item, and the rest of the omens off again")
# 3b. out of omens: stops before the orb
g=Game("Rare",[P1,S1,S2],adds=[S3,HIT]); g.omens=0
d,_=run(g,[S("Exalted",omen="Sinistral Exaltation (prefix)")])
check(d[1]=="STOPPED" and "no Omen of Sinistral Exaltation" in d[3] and not g.uses, "empty omen stack: no orb used")
# 4. out of currency: one try, then stop with a clear message
d,_=run(Game("Rare",[P1,S1],adds=[P2],broke=True),[S("Chaos",repeat="Until done",max=10)])
check(d[1]=="STOPPED" and "did not change" in d[3] and sum(1 for x in actions if x[0]=="click" and x[1]=="left")==1,
      "out of currency: stops after one unchanged use")
# 4b. the orb stack is empty: stop before any click, so the item is never picked up (in the game a left-click with no
# orb held lifts the item, 2026-12-21)
g=Game("Rare",[P1,S1],adds=[P2]); g.orbs=0; g.omens=0
d,_=run(g,[S("Chaos",repeat="Until done",max=10)])
check(d[1]=="STOPPED" and "no Chaos Orb at its position" in d[3] and not any(x[0]=="click" for x in actions),
      "empty orb stack: nothing clicked")
g=Game("Rare",[P1,S1,S2],adds=[S3,HIT]); g.orbs=0
d,_=run(g,[S("Exalted",omen="Sinistral Exaltation (prefix)")])
check(d[1]=="STOPPED" and not any(x[0]=="click" for x in actions), "empty orb stack: the omen isn't switched on either")
# 5. a by-hand step pauses until Resume
d,msgs=run(Game("Rare",[P1,S1],adds=[HIT]),[S("Reforge"),S("Chaos")],resume=True)
check(any(x[0]=="pl_hand" for x in msgs) and d[1]=="MATCH FOUND", "Reforge pauses the run, Resume goes on")
# 6. dry run: no clicks at all
d,_=run(Game(adds=[S1]),[S("Transmutation"),S("Augmentation")],dry_run=True)
check(d[1]=="DRY RUN DONE" and not any(x[0]=="click" for x in actions), "dry run never clicks")
# 7. the use limit holds
d,_=run(Game("Rare",[P1,S1],adds=[P2,P3,P2,P3,P2,P3]),[S("Chaos",repeat="Until done",max=50)],max_total=3)
check(d[1]=="STOPPED" and len(GAME.uses)==3, "stops at the most uses allowed")
# 8. route that ends without the goal
d,_=run(Game("Rare",[P1,S1],adds=[P2]),[S("Chaos")])
check(d[1]=="ROUTE DONE" and "0 of 1" in d[3], "route end without the goal is reported")

# 9. a stash tab of bases: each cell gets the route; empty / other items skipped; stop at the first hit
class Multi:
    """Several fake items, one per cell position; the held currency applies to whichever cell is clicked."""
    def __init__(s, items): s.items=items; s.held=None; s.omen=None
    def click(s,b,at):
        name=NAME.get(at)
        if b=="right": s.held=name; return
        g=s.items.get(at)
        if g is None or not s.held: s.held=None; return
        g.held=s.held; s.held=None; g.click("left", POS["Item"])
    def copy(s,at):
        g=s.items.get(at)
        if g is not None: clip["t"]=g.text()
        elif NAME.get(at,"Item")!="Item":
            clip["t"]="Item Class: Stackable Currency\nRarity: Currency\n"+NAME[at]+"\n--------\nStack Size: 20/20\n"
        else: clip["t"]=""
CELL=lambda r,c: (900+c*10, 900+r*10)
def run_cells(game, steps, cells, stop_hit=True):
    global GAME; GAME=game; clip["t"]=""; actions.clear(); drain()
    cfg=dict(action_ms=1,copy_ms=1,verify_ms=200,max_total=50,need=1,dry_run=False,pos=dict(POS),stop_hit=stop_hit)
    a.stop_event.clear(); a.pause_event.clear()
    a._pl_run(cfg, steps, T, [(r,c)+CELL(r,c) for r,c in cells])
    msgs=drain()
    return [x for x in msgs if x[0]=="pl_done"][0], msgs
class Ring(Game):
    def text(s): return super().text().replace("Item Class: Bows","Item Class: Rings")
g1=Game(adds=[S1,P1,S2,P2]); g2=Game(adds=[S1,P1,S2,HIT]); ring=Ring()
m=Multi({CELL(0,0):g1, CELL(0,2):ring, CELL(0,3):g2})
route=[S("Transmutation"),S("Augmentation"),S("Regal"),S("Exalted")]
d,msgs=run_cells(m, route, [(0,0),(0,1),(0,2),(0,3)])
cells={(x[1],x[2]):x[3] for x in msgs if x[0]=="wcell_pl" and x[3]!="work"}
check(d[1]=="MATCH FOUND" and "Cell 4,1" in d[3], "stash tab: the hit is found in the 4th cell")
check(cells=={(0,0):"miss",(0,1):"skip",(0,2):"skip",(0,3):"hit"}, "cells: miss / empty / other item / hit")
check(len(g1.uses)==4 and len(g2.uses)==4 and not ring.uses, "each base got the whole route, the ring nothing")
g3=Game(adds=[S1,P1,S2,HIT]); g4=Game(adds=[S1,P1,S2,HIT])
d,msgs=run_cells(Multi({CELL(1,0):g3, CELL(1,1):g4}), route, [(1,0),(1,1)], stop_hit=False)
check(d[1]=="DONE" and "2 hit(s)" in d[3] and len(g4.uses)==4, "keep going: both bases crafted, 2 hits")
g5=Game(adds=[S1]); g5.broke=True
d,_=run_cells(Multi({CELL(0,0):g5, CELL(0,1):Game(adds=[S1])}), route, [(0,0),(0,1)])
check(d[1]=="STOPPED" and "Cell 1,1" in d[3], "out of currency stops the whole tab run")

# craft log: every use above was written, with the mods it added
rolls=a.clog.rolls()
check(len(rolls)>10 and all(r["tool"]=="Run route" for r in rolls), "craft log: route uses written")
check(any("Merciless" in r["added"] for r in rolls) and any(r["currency"]=="Exalted Orb + Omen of Sinistral Exaltation"
      for r in rolls), "craft log: added mods and omen recorded")
check(all(r["item_class"]=="Bows" and "Warmonger Bow" in r["base"] and r["ilvl"]=="82" for r in rolls),
      "craft log: item type, base and item level per roll")

# ---- stash scanner ----
GRID={}
def at_cell(r,c): return (1000+c*10, 1000+r*10)
class Stash:
    def click(s,*a): raise AssertionError("the scanner must never click")
    def copy(s,at):
        clip["t"]=GRID.get(at,"")
def scan(cells, min_t1=1, cls=""):
    global GAME; GAME=Stash(); actions.clear(); drain(); a.sc_rows=[]
    a.stop_event.clear(); a.pause_event.clear()
    a._sc_run(dict(copy_ms=1,dry_run=False,min_t1=min_t1,cls=cls),[(r,c)+at_cell(r,c) for r,c in cells])
    return drain()
good=Game("Rare",[HIT,P2,S1]).text(); meh=Game("Rare",[P1,S2]).text(); norm=Game("Normal").text()
GRID.update({at_cell(0,0):good, at_cell(0,1):good, at_cell(1,0):good, at_cell(1,1):good,   # one 2x2 item
             at_cell(0,2):meh, at_cell(0,3):norm})
msgs=scan([(0,0),(0,1),(1,0),(1,1),(0,2),(0,3),(1,3)])
rows=[x[1] for x in msgs if x[0]=="sc_row"]
done=[x for x in msgs if x[0]=="sc_done"][0]
check(len(rows)==3, "a 2x2 item is listed once (3 items in 7 cells)")
check([r["keep"] for r in rows]==[True,False,False] and rows[0]["t1"]>=1, "keeper: rare with a T1 mod")
check(sum(1 for x in msgs if x[0]=="wcell_sc" and x[3]=="skip")==1, "empty cell marked empty")
check(not any(x[0]=="click" for x in actions), "scanner never clicks")
check("3 item(s)" in done[3] and "1 keeper" in done[3], "scan summary")
msgs=scan([(0,0)],cls="Rings")
check(not [x[1] for x in msgs if x[0]=="sc_row"][0]["keep"], "item type filter")
# full cells must not look empty because something else has Ctrl+Alt+C (a player's report, 25 Dec 2026; the slow games are in smoke_bench_runs.py)
APP=sys.modules["poe2_roller"]; real=APP.send_copy; a._plain_copy=None; APP.KY.copy_taken=lambda: False; APP.VO.game_in_front=lambda: True
APP.send_copy=lambda hold=0, plain=False: GAME.copy(mouse["at"]) if plain else None
msgs=scan([(1,3),(0,0),(0,1),(0,2),(0,3)])
check(len([x for x in msgs if x[0]=="sc_row"])==3 and any(x[0]=="log" and "Ctrl+C" in x[1] for x in msgs), "found out by trying the other keys")
APP.send_copy=real; a._plain_copy=None
msgs=scan([(4,4),(4,5)]); done=[x for x in msgs if x[0]=="sc_done"][0]
check(done[1]=="NO ITEMS" and all(w in done[3] for w in ("2 cell(s)","right tab","in front","top-left")), "nothing at all: it says what it can be")
check(any(x[0]=="log" and "administrator" in x[1] for x in msgs), "and what else, in the log")
print(f"{len(ok)} checks passed")
