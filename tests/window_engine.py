"""The Build page, Item check and the popup in the real window, with the real engine. Started by smoke_engine.py on a screen of its own."""
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["POE2ROLLER_EDITION"] = "safe"
sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
def check(ok, what):
    if not ok:
        print("FAILED:", what, flush=True); os._exit(1)
OLD, NEW = (open(os.path.join(ROOT, "tests", "builds", n), encoding="utf-8").read() for n in ("spark_026.xml", "spark_027.xml"))
ring = lambda *mods, base="Topaz Ring": ("Item Class: Rings\nRarity: Rare\nDoom Loop\n" + base + "\n--------\nItem Level: 80\n--------\n{ Implicit Modifier }\n+30(20-30)% to Lightning Resistance (implicit)\n--------\n"
                                         + "\n".join('{ Prefix Modifier "X" (Tier: 1) — Life }\n' + m for m in mods) + "\n")
import tempfile
import poe2_roller as m
import own_screen
from own_screen import cut_off, larger_text, shot, size
if m.INPUT_ERROR:
    print("no pynput"); sys.exit(0)
m.DATA_DIR = tempfile.mkdtemp(); m.CONFIG_FILE = os.path.join(m.DATA_DIR, "c.json"); m.ERROR_LOG = os.path.join(m.DATA_DIR, "errors.log")
larger_text(m.tk); a = m.App(); a._save_config = lambda **k: None
until = lambda done, s=60: own_screen.until(a, done, s)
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
own_screen.click(one[0]); check(until(lambda: "NEW" in words(a.en_box)) and [str(w.cget("text")) for w in arrows(a.en_box)] == ["▾", "▸"], words(a.en_box))
said = words(a.en_box); check("to maximum Life" in said and "to Lightning Resistance" in said and "Each stat is counted on its own" in said and "Keep it" not in said and "YOUR NUMBERS" not in said, ("the numbers stand above it already, and there is nothing to keep here", said))
own_screen.click(arrows(a.en_box)[0]); a.update(); check("NEW" not in words(a.en_box) and [str(w.cget("text")) for w in arrows(a.en_box)] == ["▸"] * 2, "closed again")
own_screen.click(arrows(a.en_box)[1]); check(until(lambda: "GONE" in words(a.en_box)), ("the other ring has something to lose", words(a.en_box)))
shot(a, "build_arrow", a.en_box)
for wide in (1240, 1300): size(a, wide, 940); check("GONE" in words(a.en_box) and not cut_off(a.en_box), (f"cut off in a window {wide} wide", cut_off(a.en_box)))
m.pyperclip.copy("hello"); a._en_clip(); check("isn't an item" in words(a.en_box), words(a.en_box))
a.check_text(ring("+110(100-119) to maximum Life"), popup=True)
check(until(lambda: "Survivability" in words(a.vs_calc) and "Survivability" in words(a.chk_pop)), (words(a.vs_calc), words(a.chk_pop)))
check(until(lambda: "Mostly: " in words(a.chk_pop), 20) and "to maximum Life" in words(a.chk_pop).split("Mostly: ")[1] and not arrows(a.chk_pop) and len(arrows(a.vs_calc)) == 2, ("the popup says it in one line, Item check has the arrows", words(a.chk_pop)))
shot(a.chk_pop, "popup"); check(not cut_off(a.chk_pop), ("cut off in the popup", cut_off(a.chk_pop)))
# the popup says everything a mod does, in full, and the game's own tier where the app has no list of them (a Korean player's waystone, 25 Dec 2026)
WAY = """Item Class: Waystones
Rarity: Rare
Pass Rush
Waystone (Tier 15)
--------
Waystone Tier: 15
--------
Item Level: 79
--------
{ Prefix Modifier "Frostbitten" (Tier: 1) }
Monsters deal 17(15-19)% of Damage as Extra Cold
{ Suffix Modifier "of Deadliness" (Tier: 2) }
Monsters have 203(200-240)% increased Critical Hit Chance
Monsters have +21(20-25)% Critical Damage Bonus
{ Suffix Modifier "of Overpowering" (Tier: 1) }
Monster have 112(100-119)% increased Elemental Ailment Application
"""
a.check_text(WAY, popup=True); a.update(); said = words(a.chk_pop); shot(a.chk_pop, "popup_waystone")
check(all(x in said for x in ("as Extra Cold", "Critical Hit Chance", "+21(20-25)% Critical Damage Bonus", "Elemental Ailment Application", "T1", "T2")) and "?" not in said and not cut_off(a.chk_pop), said)
rows = words(a.chk_box); check("3 of 3 mods are T1 or T2" in a.chk_sum.cget("text") and "?" not in rows and "T2" in rows, ("Item check says the same", a.chk_sum.cget("text"), rows))
# and it stays on the screen, beside the mouse and not under it, wherever the item is, also when it grows
W_, H_ = a.winfo_screenwidth(), a.winfo_screenheight(); real_ = a.winfo_pointerx, a.winfo_pointery
for x, y in ((W_ - 20, 20), (20, H_ - 20), (20, 20), (W_ // 2, H_ - 120), (W_ - 200, H_ // 2), (W_ - 20, H_ - 20)):
    a.winfo_pointerx, a.winfo_pointery = (lambda: x), (lambda: y); a.check_text(WAY, popup=True); a.update(); p = a.chk_pop; l, t, w, h = p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height()
    check(l >= 0 and t >= 0 and l + w <= W_ and t + h <= H_ and not (l <= x <= l + w and t <= y <= t + h), ("the popup on the screen", (x, y), (l, t, w, h), (W_, H_)))
a.check_text(ring("+110(100-119) to maximum Life"), popup=True); check(until(lambda: "Mostly: " in words(a.chk_pop), 20), words(a.chk_pop)); a.update(); p = a.chk_pop
check(p.winfo_rooty() + p.winfo_height() <= H_ and p.winfo_rootx() + p.winfo_width() <= W_, ("grown at the bottom edge", p.winfo_rooty(), p.winfo_height(), H_))
a.winfo_pointerx, a.winfo_pointery = real_
# a jewel: calculated for the sockets of the tree (this one has none), without a line by line against some other item. A waystone isn't for the build at all
a.check_text("Item Class: Jewels\nRarity: Rare\nDoom Eye\nSapphire\n--------\nItem Level: 80\n--------\n{ Prefix Modifier \"X\" (Tier: 1) }\n15% increased Lightning Damage\n")
check(a.vs_card.winfo_manager() == "grid" and until(lambda: "can't wear" in words(a.vs_calc)) and not a.vs_title.winfo_manager() and not words(a.vs_box).strip(), ("a jewel", words(a.vs_calc), a.vs_title.cget("text"), words(a.vs_box)))
a.check_text("Item Class: Waystones\nRarity: Normal\nWaystone (Tier 15)\n--------\nItem Level: 80\n"); a.update(); check(not a.vs_card.winfo_manager(), "a waystone")
a.check_text(ring("+110(100-119) to maximum Life"), popup=True); check(until(lambda: "Survivability" in words(a.vs_calc)) and a.vs_title.winfo_manager() == "grid" and "Against your Ring 1" in a.vs_title.cget("text"), (words(a.vs_calc), a.vs_title.cget("text")))
# the skill he picked: from the first item check after the start on, and the same one everywhere
i, j = NEW.index("<Skill enabled"), NEW.index("</Skill>") + 8; TWO = NEW[:j] + NEW[i:j].replace('level="18"', 'level="3"') + NEW[j:]
a.vars["build_skill"].set("Spark (2)"); a._bd_load(TWO); top = m.tk.Toplevel(a); seen = []
for _ in range(2):
    box = m.tk.Frame(top); box.pack(); a._en_compare(ring("40% increased Lightning Damage"), box, True); check(until(lambda: "Mostly: " in words(box), 40), words(box)); seen.append(words(box))
check(seen[0] == seen[1] and a.en_label == "Spark (2)" and "is ready. It gives the same numbers" in a.en_note.cget("text"), ("the first answer is for that skill, too", seen, a.en_label, a.en_note.cget("text"))); top.destroy()
check(until(lambda: a.en_skill.get().startswith("Spark (2)")), a.en_skill.get())
m.pyperclip.copy(ring("40% increased Lightning Damage")); a._en_clip(); check(until(lambda: "Survivability" in words(a.en_box)), ""); a.check_text(ring("40% increased Lightning Damage"), popup=False); check(until(lambda: "Survivability" in words(a.vs_calc)), "")
was = words(a.en_box); own_screen.click(arrows(a.en_box)[0]); check(until(lambda: "NEW" in words(a.en_box)), "")
a._en_use("Spark"); check(until(lambda: a.en_skill.get().startswith("Spark  ") and "NEW" in words(a.en_box)) and until(lambda: "Survivability" in words(a.vs_calc)), ("taken by the Upgrades page: the list goes along", a.en_skill.get(), words(a.en_box)))
now_, all_ = a.en_now, [x for k, x in a.why_got.items() if k[1] == "Spark" and x]; check(all_ and all(x["now"] == now_ for x in all_) and all(f"{m.EN.percent(x['damage'])}" in words(a.en_box) for x in all_), ("and the item that's shown: its total and what's behind the arrow", words(a.en_box)))
BARE = m.UG.wear(NEW, "Ring 1", "Rarity: RARE\nThin Loop\nSapphire Ring\nItem Level: 80\nImplicits: 0\n+5 to maximum Life"); before = words(a.vs_calc), words(a.en_box); check(a.vs_card.winfo_manager() == "grid" and "Thin Loop" not in a.vs_title.cget("text"), "")
a.tabs.select(page["Build"]); a._bd_load(BARE); check(until(lambda: a.en_ready == a._en_key() and "Survivability" in words(a.en_box) and "Survivability" in words(a.vs_calc)), ("the items that are shown are worked out again for another build", words(a.en_box), words(a.vs_calc)))
check("Thin Loop" in words(a.en_box) and "Thin Loop" in words(a.vs_calc) and "Thin Loop" in a.vs_title.cget("text") + words(a.vs_box) and (words(a.vs_calc), words(a.en_box)) != before, ("against what this one wears", words(a.en_box), a.vs_title.cget("text")))
a.tabs.select(page["Item check"]); a._bd_load(TWO); check(until(lambda: "Old Loop" in words(a.vs_calc) and "Survivability" in words(a.vs_calc), 40) and "Old Loop" in a.vs_title.cget("text") + words(a.vs_box), ("also while the Build page isn't open (his file was saved again)", a.vs_title.cget("text"), words(a.vs_calc)))
for w in (a.vs_calc, a.en_box): [x.destroy() for x in w.winfo_children()]
a.en_shown = {}; a._bd_load(BARE); until(lambda: False, .5); check(a.en_ready != a._en_key(), "nothing is shown and nobody looks: the engine waits"); a.tabs.select(page["Build"]); check(until(lambda: a.en_ready == a._en_key() and "is ready" in a.en_note.cget("text"), 40), "the page is opened")
a._bd_load(NEW); check(until(lambda: a.en_ready == a._en_key() and "is ready" in a.en_note.cget("text")), "another build")
a._bd_clear(); check(str(a.en_go.cget("state")) == "disabled" and words(a.en_box).strip() == "" and not a.vs_card.winfo_manager(), "cleared")
until(lambda: False, 1.0)
check(not os.path.exists(m.ERROR_LOG), open(m.ERROR_LOG).read()[-900:] if os.path.exists(m.ERROR_LOG) else "")
a._close(); time.sleep(0.5); check(a.en.p is None, "the engine ends with the app")
print("window ok", flush=True); os._exit(0)
