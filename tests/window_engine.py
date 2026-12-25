"""The Build page, Item check and the popup in the real window, with the real engine. Started by smoke_engine.py on a screen of its own."""
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["POE2ROLLER_EDITION"] = "safe"
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
def check(ok, what):
    if not ok:
        print("FAILED:", what); os._exit(1)
OLD, NEW = (open(os.path.join(ROOT, "tests", "builds", n), encoding="utf-8").read() for n in ("spark_026.xml", "spark_027.xml"))
ring = lambda *mods, base="Topaz Ring": ("Item Class: Rings\nRarity: Rare\nDoom Loop\n" + base + "\n--------\nItem Level: 80\n--------\n{ Implicit Modifier }\n+30(20-30)% to Lightning Resistance (implicit)\n--------\n"
                                         + "\n".join('{ Prefix Modifier "X" (Tier: 1) — Life }\n' + m for m in mods) + "\n")
import tempfile
import poe2_roller as m
from own_screen import cut_off, shot
if m.INPUT_ERROR:
    print("no pynput"); sys.exit(0)
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
a = m.App(); a._save_config = lambda **k: None
def until(done, s=60):
    t = time.time()
    while time.time() - t < s and not done():
        a.update(); time.sleep(0.01)
    return done()
words = lambda w: " ".join([str(w.cget("text"))] if w.winfo_class() == "Label" else []) + " ".join(words(c) for c in w.winfo_children())
page = {p["text"]: i for i, p in enumerate(a.tabs._pages)}
a.vars["check_updates"].set(False) if "check_updates" in a.vars else None
a._bd_load(OLD); until(lambda: False, 0.5)
check(a.en is None, "a build is loaded, nobody looks at it: the engine isn't started")
a.tabs.select(page["Build"])
check(until(lambda: "is ready" in a.en_note.cget("text")) and "same numbers" in a.en_note.cget("text"), a.en_note.cget("text"))
check(until(lambda: a.en_skill.get().startswith("Spark")), a.en_skill.get())
check(until(lambda: "What each line gives you" in words(a.en_lines)), words(a.en_lines))
a.en_slot.current(1); a._en_slot_show()
check(until(lambda: "Lightning Damage" in words(a.en_lines) and "What to look for on a new Sapphire Ring" in words(a.en_look)), (words(a.en_lines), words(a.en_look)))
m.pyperclip.copy(ring("+110(100-119) to maximum Life")); a._en_clip()
check(until(lambda: "Survivability" in words(a.en_box)) and "Ring 2" in words(a.en_box) and "nothing there yet" in words(a.en_box) and "Life 1,166" in words(a.en_box), words(a.en_box))
# the arrow: which stats bring that
def arrows(box): return [w for w in every(box) if w.winfo_class() == "Label" and str(w.cget("text")) in ("▸", "▾")]
def every(w): return [w] + [x for c in w.winfo_children() for x in every(c)]
one = arrows(a.en_box); check([str(w.cget("text")) for w in one] == ["▸"] * 2 and "NEW" not in words(a.en_box), ("one for each ring, closed", words(a.en_box)))
one[0].event_generate("<Button-1>"); check(until(lambda: "NEW" in words(a.en_box)) and [str(w.cget("text")) for w in arrows(a.en_box)] == ["▾", "▸"], words(a.en_box))
said = words(a.en_box); check("to maximum Life" in said and "to Lightning Resistance" in said and "Each stat is counted on its own" in said and "Keep it" not in said and "YOUR NUMBERS" not in said, ("the numbers stand above it already, and there is nothing to keep here", said))
arrows(a.en_box)[0].event_generate("<Button-1>"); a.update(); check("NEW" not in words(a.en_box) and [str(w.cget("text")) for w in arrows(a.en_box)] == ["▸"] * 2, "closed again")
arrows(a.en_box)[1].event_generate("<Button-1>"); check(until(lambda: "GONE" in words(a.en_box)), ("the other ring has something to lose", words(a.en_box)))
shot(a, "build_arrow", a.en_box)
for wide in (1240, 1300): a.geometry(f"{wide}x940"); until(lambda: a.winfo_width() == wide, 5); until(lambda: False, .4); check("GONE" in words(a.en_box) and not cut_off(a.en_box), (f"cut off in a window {wide} wide", cut_off(a.en_box)))
m.pyperclip.copy("hello"); a._en_clip(); check("isn't an item" in words(a.en_box), words(a.en_box))
a.check_text(ring("+110(100-119) to maximum Life"), popup=True)
check(until(lambda: "Survivability" in words(a.vs_calc) and "Survivability" in words(a.chk_pop)), (words(a.vs_calc), words(a.chk_pop)))
check(until(lambda: "Mostly: " in words(a.chk_pop), 20) and "to maximum Life" in words(a.chk_pop).split("Mostly: ")[1] and not arrows(a.chk_pop) and len(arrows(a.vs_calc)) == 2, ("the popup says it in one line, Item check has the arrows", words(a.chk_pop)))
shot(a.chk_pop, "popup"); check(not cut_off(a.chk_pop), ("cut off in the popup", cut_off(a.chk_pop)))
a._bd_load(NEW); check(until(lambda: a.en_ready == a._en_key() and "is ready" in a.en_note.cget("text")), "another build")
a._bd_clear(); check(str(a.en_go.cget("state")) == "disabled" and words(a.en_box).strip() == "", "cleared")
until(lambda: False, 1.0)
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")
a._close(); time.sleep(0.5); check(a.en.p is None, "the engine ends with the app")
print("window ok"); os._exit(0)
