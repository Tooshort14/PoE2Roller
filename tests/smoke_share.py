# Share codes: copy a planner route and a search, change things, paste back. Run: python tests/smoke_share.py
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
GAME=None
import poe2_roller as m
import tempfile; m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")   # its own settings: tests run side by side
a=m.App()
a.clog.enabled = False   # tests never write a craft log
board={"t":""}
a._clip_put=lambda t: board.__setitem__("t",t); a._clip_get=lambda: board["t"]
ok=[]
def check(c, what):
    assert c, what; ok.append(what)
fam=a.affixes.family("Body Armours","Prefix","IncreasedLife")
fam2=a.affixes.family("Body Armours","Suffix","FireResistance")
a.set_targets("Body Armours",[m.AX.Target(fam,("T1",)),m.AX.Target(fam2,("T1","T2"))])
a.vars["need"].set(2); a.vars["est_ilvl"].set(81)
a.pl_steps=[dict(s) for s in a.PL_PRESETS["League: fill, then Perfect Reforge the rest"]]
a.pl_steps[-1]["price"]="40"
a._pl_copy_code(); code=board["t"]
check(code.startswith("P2R1-P-") and code.endswith("~") and len(code) < 400, f"plan code ({len(code)} chars)")
a.set_targets("Bows",[]); a.pl_steps=[]; a.vars["need"].set(1); a.vars["est_ilvl"].set(60)
board["t"]="Try my route: "+code+" good luck"
a._pl_paste_code()
check([t.to_json() for t in a.targets]==[{"cls":"Body Armours","affix":"Prefix","family":"IncreasedLife","tiers":["T1"]},
      {"cls":"Body Armours","affix":"Suffix","family":"FireResistance","tiers":["T1","T2"]}], "stats restored")
check(a.vars["need"].get()==2 and a.vars["est_ilvl"].get()==81, "need and item level restored")
check([s["kind"] for s in a.pl_steps]==["Transmutation","Augmentation","Regal","Exalted","Reforge"]
      and "price" not in a.pl_steps[-1], "steps restored without the sharer's prices")
# search code
a.vars["rx_mode"].set("Gear"); a.vars["rx_gear_class"].set("Gloves")
a.rx_gear["Gloves"]={"Prefix|IncreasedLife":"T1"}; a.rx_save_name.set("life gloves")
a._rx_copy_code(); scode=board["t"]
check(scode.startswith("P2R1-S-"), "search code")
a.rx_gear["Gloves"]={}; a.rx_save_name.set("")
a._rx_paste_code()
check(a.rx_gear.get("Gloves")=={"Prefix|IncreasedLife":"T1"} and a.rx_save_name.get()=="life gloves", "search restored")
board["t"]=code; a._rx_paste_code()
check("Custom route" in a.rx_saved_note.config.call_args.kwargs["text"], "plan code on search tab refused")
print(f"{len(ok)} checks passed")
