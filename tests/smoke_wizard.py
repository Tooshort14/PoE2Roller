# Setup wizard: the steps for each tool and place, and capturing a position. Run: python tests/smoke_wizard.py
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
ok=[]
def check(c, what):
    assert c, what; ok.append(what)
w=m.SetupWizard(a,"chaos")
check([s[2] for s in w.plan()]==["orb_x","item_x"], "chaos: orb and item")
w.tool.set("ta"); w.where.set("single")
check([s[0] for s in w.plan()]==["Orb of Transmutation","Orb of Augmentation","Base"], "trans/aug one item")
w.where.set("quad")
check([s[2] for s in w.plan()][-2:]==["quad_x1","quad_x2"], "trans/aug quad: grid corners")
w.tool.set("wr"); w.where.set("single"); a.vars["wr_use_alch"].set(True); a.vars["wr_use_exalt"].set(False)
check([s[0] for s in w.plan()]==["Alchemy Orb","Chaos Orb","Item"], "waystones: alch, chaos, item")
w.tool.set("bn"); a.vars["bn_again"].set(False)
check([s[2] for s in w.plan()]==["bn_slot1_x","bn_slot3_x","bn_btn_x","bn_out_x","inventory_x1","inventory_x2"], "bench: slots, button, new item, grid")
a.vars["bn_again"].set(True)
check([s[0] for s in w.plan()][4]=="Scroll of Wisdom", "and the scrolls when new items are used again")
mode=a.vars["wr_mode"].get(); w.where.set("quad"); w._start()
check(a.vars["wr_mode"].get()==mode and w.steps[0][2]=="bn_slot1_x", "the Waystone roller's own choice stays")
# capture: the mouse position goes into the right keys, then the next step
w.tool.set("chaos"); w._start()
m.pyautogui.position=lambda: (1234, 567)
w._grab(); w._next()
check(a.vars["orb_x"].get()==1234 and a.vars["orb_y"].get()==567 and w.i==1, "captured into orb_x/orb_y")
w.tool.set("ta"); w.where.set("stash"); w._start()
check(a.vars["ta_mode"].get()=="stash", "where choice saved to the tab")
print(f"{len(ok)} checks passed")
