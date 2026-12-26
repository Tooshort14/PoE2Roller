# The window where a player picks stats and the Forgemaster's Bench page, on small screens and where Windows shows text larger (Settings > Display >
# Scale 125% or 150%, common on laptops): its scroll bar, every column, the search box and the buttons are on it.
# Uses a real window: where there is no screen the test says so and stops. Run: python tests/smoke_window.py
import os
import sys
import tempfile
try:
    import tkinter as tk
    import tkinter.font as tkfont
    probe = tk.Tk()
    SCREEN = probe.winfo_screenwidth(), probe.winfo_screenheight()
    probe.destroy()
except Exception as e:
    print("skipped, no window here:", e)
    sys.exit(0)
SCALES = [x for x in (1.0, 1.25, 1.5) if SCREEN[0] >= 1280 * x and SCREEN[1] >= 720 * x]
if not SCALES:                                  # GitHub's computers have a screen of 1024 x 768
    print("skipped, this screen is too small:", SCREEN)
    sys.exit(0)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import urllib.request


def no_net(*a, **k):
    raise OSError("no network in the tests")


urllib.request.urlopen = no_net
import poe2_roller as m

SCALE = [1.0]
made = tk.Tk.__init__
# Windows draws some widgets with a wider edge than other systems: a label is 2 pixels higher and wider there (Tk 8.6, listed on both on 25 Dec 2026). Without this
# the menu fitted a low window here and not on Windows: the last four pages were out of sight on a laptop with 1366 x 768 and larger text.
AS_ON_WINDOWS = {"Label.borderWidth": 2, "Button.borderWidth": 2, "Button.padX": 1, "Button.padY": 1, "Checkbutton.borderWidth": 2, "Radiobutton.borderWidth": 2,
                 "Entry.highlightThickness": 0, "Text.highlightThickness": 0, "Spinbox.highlightThickness": 0, "Canvas.highlightThickness": 2}


def scaled(self, *a, **k):
    made(self, *a, **k)
    self.tk.call("tk", "scaling", 96 / 72 * SCALE[0])          # what Windows' display setting does
    if sys.platform != "win32":
        for name, edge in AS_ON_WINDOWS.items():
            self.option_add("*" + name, edge, "widgetDefault")


tk.Tk.__init__ = scaled
n, bad = 0, []


def ck(ok, what):
    global n
    n += 1
    if not ok:
        bad.append(what)                        # all of them are told at the end: this often runs on a machine far away


def wait(app, ms=500):
    app.after(ms, app.quit)
    app.mainloop()


def settle(app, w):
    """Waits until the window is drawn and nothing on it moves any more (8 seconds at most)."""
    def places(p):
        out = []
        for c in p.winfo_children():
            out.append((c.winfo_ismapped(), c.winfo_x(), c.winfo_y(), c.winfo_width(), c.winfo_height()))
            out += places(c)
        return out
    before, same = None, 0
    for _ in range(80):
        wait(app, 100)
        now = places(w) + [w.winfo_width()]
        same = same + 1 if now == before and w.winfo_ismapped() else 0
        if same == 4:
            return
        before = now


def on_it(win, w):
    """The whole widget is inside the window and inside every box it's in, at least as large as it asks for."""
    if not w.winfo_ismapped() or w.winfo_width() < w.winfo_reqwidth() - 2:
        return False
    p, x = w, 0
    while p is not win:
        x += p.winfo_x()
        p = p.master
        if x + w.winfo_width() > p.winfo_width() + 1:
            return False
    return True


for SCALE[0] in SCALES:
    tmp = tempfile.mkdtemp()
    m.DATA_DIR, m.CONFIG_FILE = tmp, os.path.join(tmp, "config.json")
    app = m.App()
    app._save_config = lambda *a, **k: None
    app.clog.enabled = False
    sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
    wait(app)
    s = m.ui_scale(app)
    ck(abs(s - SCALE[0]) < 0.02, ("the scale it sees", s, SCALE[0]))
    # larger text gets a larger window, never larger than the screen
    ck(abs(app.winfo_width() - min(1300 * SCALE[0], sw - 40)) < 3, ("main window", app.winfo_width(), SCALE[0], sw))
    # texts get wider with the letters, as far as the window did: on Settings nothing beside them is pushed out of sight
    ck(abs(m._grow[0] - max(1.0, min(SCALE[0], (sw - 40) / 1300))) < 0.01, ("how much wider the texts are", m._grow[0], SCALE[0], sw))
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Settings"))
    wait(app)
    right = app.winfo_rootx() + app.winfo_width()
    todo = [app.tabs._cur["widget"]]
    while todo:
        w = todo.pop()
        todo += w.winfo_children()
        if w.winfo_class() in ("TSpinbox", "TEntry", "TButton", "TCombobox", "TCheckbutton") and w.winfo_ismapped():
            ck(w.winfo_rootx() + w.winfo_width() <= right, ("pushed out of sight on Settings", SCALE[0], w.winfo_class(), w))
    # every page's name in the menu, whole, also in a low window: none under the line above the last ones
    low, heads = {1.0: (620, 940), 1.25: (668, 775, 940), 1.5: (760, 930, 1080)}[SCALE[0]], lambda: [g["head"].winfo_ismapped() for g in app.tabs.groups.values() if "head" in g]
    for high in low:                                      # 668: a laptop with 1366 x 768
        app.geometry(f"{app.winfo_width()}x{high}")
        wait(app)
        line, end = app.tabs.groups["bottom"]["frame"].winfo_rooty(), app.winfo_rooty() + app.winfo_height()
        for page in app.tabs._pages:
            lbl = page["label"]
            ck(page["hidden"] or on_it(app, lbl) and lbl.winfo_height() >= lbl.winfo_reqheight() - 1, ("in the menu", SCALE[0], high, page["text"]))
            ck(page["hidden"] or lbl.winfo_rooty() + lbl.winfo_height() <= (end if m.NAV_PAGES.get(page["text"]) == "bottom" else line),
               ("cut off at the bottom of the menu", SCALE[0], high, page["text"]))
        groups = [k for k, _t, _c in m.NAV_SECTIONS]
        tops = [p["row"].winfo_rooty() for k in groups for p in app.tabs._pages if not p["hidden"] and m.NAV_PAGES.get(p["text"]) == k]
        ck(tops == sorted(tops) and len(set(tops)) == len(tops), ("the pages in their order", SCALE[0], high, tops))
        ck(high != low[-1] or all(heads()), ("the names of the sections", SCALE[0], high, heads()))
    for bar in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):       # a list that fits had a white one
        for state in ((), ("disabled",), ("active",)):
            ck(m.ttk.Style(app).lookup(bar, "background", state) in (m.FIELD, m.CARD, m.BORDER), (bar, state))
    # Fast mode's speed: the slider is there while Fast mode is ticked, and does what the mouse and the keys say
    app.geometry(f"{min(round(1300 * SCALE[0]), sw - 40)}x{min(round(940 * SCALE[0]), sh - 80)}")
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Chaos spam"))
    # at the window's own size there's also room for the line that says how long the trade site has to wait
    wait(app)
    app.tabs.say(f"Trade site: waits {m.TR.how_long(599)}")
    app.update_idletasks()                                        # looked at at once: the app's clock takes it away again when nothing waits
    ck(on_it(app, app.tabs.note) and app.tabs.note.winfo_height() >= app.tabs.note.winfo_reqheight() - 1 and app.tabs.note.winfo_rooty() + app.tabs.note.winfo_height() <= app.tabs.groups["bottom"]["frame"].winfo_rooty(),
       ("room for the waiting line in the menu", SCALE[0], app.winfo_height(), app.tabs.note.winfo_height()))
    ck(all(p["hidden"] or on_it(app, p["label"]) and p["label"].winfo_height() >= p["label"].winfo_reqheight() - 1 for p in app.tabs._pages), ("every page beside it", SCALE[0]))
    app.tabs.say("")
    speed, box = app.vars["fast_speed"], app.speed_slider
    app.vars["fast"].set(False)
    wait(app)
    ck(not box.winfo_ismapped() and speed.get() == 3, ("no slider without Fast mode", SCALE[0], speed.get()))
    app.vars["max_chaos"].set(500)
    app.vars["fast"].set(True)
    settle(app, app.speed_row)
    ck(on_it(app, app.speed_row) and on_it(app, box) and on_it(app, app.speed_note) and on_it(app, app.speed_word), ("the whole slider is on the page", SCALE[0]))
    ck((app.speed_word["text"], app.speed_note["text"]) == ("3 orbs a second", "500 orbs in about 3 minutes (estimate)"), app.speed_note["text"])
    wide, mid = box.winfo_width(), box.winfo_height() // 2
    ck([box.at(x) for x in (0, wide // 2, wide)] == [1, 4, 7], ("the places", [box.at(x) for x in (0, wide // 2, wide)]))
    seen = []
    box.event_generate("<Button-1>", x=2, y=mid)
    for x in range(0, wide + 30, 3):                              # dragged to the right, and past the end
        box.event_generate("<B1-Motion>", x=x, y=mid)
        app.update()
        seen.append(speed.get())
    ck(sorted(set(seen)) == list(range(1, 8)) and seen == sorted(seen), ("dragged through all places", seen))
    ck(app.speed_word["text"] == "No limit" and "80 seconds" in app.speed_note["text"] and on_it(app, app.speed_note), app.speed_note["text"])
    box.focus_force()
    app.update()
    for key, want in (("<Left>", 6), ("<Home>", 1), ("<Left>", 1), ("<Right>", 2), ("<End>", 7), ("<Right>", 7)):
        box.event_generate(key)
        app.update()
        ck(speed.get() == want, ("the arrow keys", key, speed.get(), want))
    for ev in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
        box.event_generate(ev, x=5, y=mid)
        app.update()
        ck(speed.get() == 7, ("the wheel scrolls the page, it doesn't change the speed", ev, speed.get()))
    app.vars["max_chaos"].set(100000)                             # the longest line still fits
    speed.set(1)
    settle(app, app.speed_row)
    ck("28 hours" in app.speed_note["text"] and on_it(app, app.speed_note), app.speed_note["text"])
    speed.set(3)
    app.vars["fast"].set(False)
    fam = app.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent")
    for mode in ("chaos", "ta", "guide"):
        app.set_targets("Bows", [m.AX.Target(fam, ("T1", "T2"))], "Fanatic Bow")
        app.vars["ta_item_class"].set("Bows")
        app.vars["g_class"].set("Bows")
        w = m.StatPicker(app, mode)
        sizes = [None]                                  # its own size, and on a 1366 x 768 screen at 100%
        if SCALE[0] == 1.0:
            sizes += [x for x in (1326, 1240) if x <= SCREEN[0]]
        for wide in sizes:
            if wide:
                w.geometry(f"{wide}x728+0+0")
            w.search_var.set("damage")                  # "Add all shown" is there while searching
            settle(app, w)
            at = (SCALE[0], mode, wide or w.winfo_width())
            ck(on_it(w, w.tree_bar), ("the list's scroll bar", at))
            cols = sum(w.tree.column(c, "width") for c in w.tree["columns"])
            ck(cols <= w.tree.winfo_width() + 1, ("columns wider than the list", at, cols, w.tree.winfo_width()))
            ck(w.tree.column("stat", "width") >= 150, ("room for the stat's name", at, w.tree.column("stat", "width")))
            for name in ("ok_btn", "search_box", "paste_btn", "add_all_btn"):
                ck(on_it(w, getattr(w, name)), (name, at))
            if mode == "chaos" and wide:                # the longest type of item leaves the least room for the search box under it
                font, sel = w.cls_lbl.cget("font"), w.cls
                w._select_class(max(w.data.class_names(), key=lambda c: int(w.tk.call("font", "measure", font, c))))
                w.search_var.set("damage")
                settle(app, w)
                ck(all(on_it(w, getattr(w, name)) for name in ("search_box", "paste_btn", "add_all_btn", "rune_box")), ("the longest item type", at, w.cls))
                w._select_class(sel)
        w.destroy()
    # Home: the lines of the banner don't lie over each other, and its price fits its box (they did at 150% and more)
    app.vars["chaos_per_div"].set("25"); app.vars["ex_per_chaos"].set("10")
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Home"))
    settle(app, app)
    app._home_hero()
    hero = app.home_hero
    words = {hero.itemcget(i, "text"): hero.bbox(i) for i in hero.find_all() if hero.type(i) == "text"}
    ck(len(words) >= 5, words)
    for a, box in words.items():
        ck(box[0] >= 0 and box[1] >= 0 and box[2] <= hero.winfo_width() and box[3] <= hero.winfo_height(), ("off the banner", SCALE[0], a, box))
        for b, other in words.items():
            across = min(box[2], other[2]) - max(box[0], other[0]) > 1
            ck(a == b or not across or min(box[3], other[3]) - max(box[1], other[1]) <= 1, ("two lines over each other", SCALE[0], a, b))
    # Stash scanner: nothing lies over the buttons under the list (the scroll bar did)
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Stash scanner"))
    settle(app, app)
    box = app.sc_tree.master
    spots = [(w, w.winfo_y(), w.winfo_y() + w.winfo_height()) for w in box.winfo_children() if w.winfo_ismapped() and w.winfo_x() < 40 * s]
    for w, top, end in spots:
        for w2, top2, end2 in spots:
            ck(w is w2 or end <= top2 + 1 or end2 <= top + 1, ("over each other on the Stash scanner", SCALE[0], w, w2))
    # the Forgemaster's Bench page at the window's own size: nothing in its list, legend and buttons is cut off
    app.geometry(f"{min(round(1300 * SCALE[0]), sw - 40)}x{min(round(940 * SCALE[0]), sh - 80)}+0+0")
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Forgemaster's Bench"))
    app.vars["bn_again"].set(True)
    app._bn_again_changed()
    stack = "Item Class: Stackable Currency\nRarity: Currency\n{}\n--------\nStack Size: {}/20\n--------\nx"
    tablet = ("Item Class: Tablet\nRarity: Rare\nEldritch Rite\nIrradiated Tablet\n--------\nItem Level: 80\n--------\n{ Implicit "
              "Modifier }\nAdds Irradiated to a Map\n10 uses remaining")
    texts = [stack.format("Greater Essence of the Infinite", 4), stack.format("Lesser Essence of Enhancement", 20)] + [tablet] * 3
    app._bn_show([m.BN.look(t, (i, 0)) for i, t in enumerate(texts)])
    settle(app, app)
    tree, font = app.bn_tree, tkfont.nametofont("TkDefaultFont").copy()
    font.configure(family="Segoe UI", size=10)
    ck(len(tree.get_children()) == 3, "three rows")
    ck(sum(tree.column(c, "width") for c in tree["columns"]) <= tree.winfo_width() + 1, ("the bench's list", SCALE[0]))
    for iid in tree.get_children():
        for c, text in zip(tree["columns"], tree.item(iid, "values")):
            ck(font.measure(text) + 8 <= tree.column(c, "width"), ("cut off in the bench's list", SCALE[0], text,
                                                                 font.measure(text), tree.column(c, "width")))
    page = app.tabs._cur["widget"]
    todo = [page]
    while todo:
        w = todo.pop()
        todo += w.winfo_children()
        if w.winfo_class() in ("TButton", "TLabel", "Label", "TCheckbutton", "TRadiobutton") and w.winfo_ismapped():
            ck(on_it(app, w), ("cut off on the bench page", SCALE[0], w.winfo_class(), str(w.cget("text"))[:60]))
    # at the smallest size the usual rows still fit, and resting on one that doesn't shows all of it
    app.geometry("1240x800+0+0")
    way = "Item Class: Waystones\nRarity: Normal\nWaystone (Tier 12)\n--------\nItem Level: 80"
    texts = [stack.format("Greater Essence of the Body", 4), stack.format("Lesser Iron Rune", 20),
             stack.format("Essence of Enhancement", 10)] + [tablet] * 3 + [way] * 3
    app._bn_show([m.BN.look(t, (i % 5, i // 5)) for i, t in enumerate(texts)])
    settle(app, app)
    for iid in tree.get_children():
        app.bn_tip.row = iid
        row = tree.item(iid, "values")
        cut = any(font.measure(text) + 8 > tree.column(c, "width") for c, text in zip(tree["columns"], row))
        ck(app.bn_tip.text() == ("  →  ".join(row[1:]) if cut else ""), ("the whole row", SCALE[0], row, app.bn_tip.text()))
        ck(SCALE[0] > 1 or not cut or "Enhancement" in row[1], ("cut off in the bench's list at 1240", row))
    # the luck card stands over the app's own window, one at a time: where Windows put it, it could lie over the stash and its orbs (the PoE1 app, 25 Dec 2026)
    app.geometry("+300+60"); settle(app, app); share = (0.8, 0.1)
    for k in range(2):
        m.LuckCard(app, m.LK.card("Fanatic Bow  ·  Bows", "Hit in 14 Chaos Orbs", "Average: 27 Chaos Orbs (estimate)", share)); wait(app, 300)
        cards = [w for w in app.winfo_children() if isinstance(w, m.LuckCard)]
        ck(len(cards) == 1, ("one card", SCALE[0], len(cards)))
        middle = cards[-1].winfo_rootx() + cards[-1].winfo_width() / 2 - app.winfo_rootx() - app.winfo_width() / 2
        ck(abs(middle) < 12 and app.winfo_rooty() < cards[-1].winfo_rooty() < app.winfo_rooty() + 200 * SCALE[0], ("over the app's window", SCALE[0], middle, cards[-1].winfo_rooty(), app.winfo_rooty()))
        share = (0.1, 0.8)
    cards[-1].destroy()
    # why a run stopped, on every page that runs something: the whole text is on its card (23 Dec 2026: cut off on a 1366 screen at 125%)
    why = "Your item can't be read any more since the app pressed Shift. Most likely you have a skill on Shift: using it closes your stash. "
    for kind, v in app.views.items():
        app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if str(v["detail_lbl"]).startswith(str(p["widget"]) + ".")))
        v["detail_lbl"].config(text=why * 2)
        settle(app, app)
        lbl, card = v["detail_lbl"], v["detail_lbl"].master
        ck(lbl.winfo_width() >= lbl.winfo_reqwidth() - 2 and lbl.winfo_x() + lbl.winfo_width() <= card.winfo_width(),
           ("the status text", SCALE[0], kind, lbl.winfo_width(), lbl.winfo_reqwidth(), card.winfo_width()))
    # the loot filter's card: what it says after "Save filter..." is long, and has to be whole (25 Dec 2026: cut off at 150%)
    app.tabs.select(next(i for i, p in enumerate(app.tabs._pages) if p["text"] == "Craft planner"))
    app.fl_note.config(text="Wrote \"NeverSink + RollsOfExile\": Sapphire Ring, item level 81 or more. The game looks for filters in Documents, My Games, Path of Exile 2: "
                            "put the file there, then pick it in the game's options under Item Filter.")
    settle(app, app)
    card = app.fl_note.master
    for lbl in [w for w in card.winfo_children() if w.winfo_class() == "TLabel"]:
        ck(lbl.winfo_width() >= lbl.winfo_reqwidth() - 2 and lbl.winfo_x() + lbl.winfo_width() <= card.winfo_width(),
           ("cut off on the loot filter's card", SCALE[0], str(lbl.cget("text"))[:40], lbl.winfo_width(), lbl.winfo_reqwidth(), card.winfo_width()))
    app.destroy()
assert not bad, "\n".join(str(x) for x in bad)
print("stats window ok:", n, "checks at", ", ".join(f"{x:.0%}" for x in SCALES))
