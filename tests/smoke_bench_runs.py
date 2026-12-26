# The Forgemaster's Bench page and its runs, with a stubbed window and a fake bench that behaves like the one in the game
# (docs/crafting_mechanics.md, "Forgemaster's Bench: 3-to-1"). The rules of what goes in are tested in smoke_bench.py.
# Run: python tests/smoke_bench_runs.py
import json, os, queue, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "smoke_chaos.py")
exec(open(__file__, encoding="utf-8").read().split("a=m.App()")[0])            # the stubs and poe2_roller as m
import poe2_bench as BN
m.VO.game_in_front = lambda: True                    # not another window on this PC
count = 0


def check(cond, msg):
    global count
    if not cond:
        print("FAIL", msg)
        raise SystemExit(1)
    count += 1


SLOTS, OUT, BTN = ((600, 400), (680, 400), (760, 400)), (680, 220), (680, 500)
X1, Y1, X2, Y2 = 1000, 500, 1550, 700                       # the inventory: 12 x 5 cells, 50 px apart
XY = {(r, c): (X1 + 50 * c, Y1 + 50 * r) for r in range(5) for c in range(12)}
DOWN = sorted(XY, key=lambda rc: (rc[1], rc[0]))            # down the first column, then the next


def tablet(uses=10, kind="Breach", mod="Challenger's", n=0, seen=True):
    name = f"{mod} {kind} Tablet" if seen else f"{kind} Tablet"
    rest = f'{{ Prefix Modifier "{mod}" (Tier: 1) }}\n{12 + n}(10-15)% increased Things' if seen else "Unidentified"
    return (f"Item Class: Tablet\nRarity: Magic\n{name}\n--------\nItem Level: {60 + n}\n--------\n{{ Implicit Modifier }}\n"
            f"Adds {kind} to a Map\n{uses} use{'s' if uses != 1 else ''} remaining\n--------\n{rest}\n--------\nCan be used")


def way(tier, rarity="Normal", n=0):
    return f"Item Class: Waystones\nRarity: {rarity}\nWaystone (Tier {tier})\n--------\nItem Level: {65 + n}\n--------\nCan be used"


def stack(name, n=1, most=10):
    return f"Item Class: Stackable Currency\nRarity: Currency\n{name}\n--------\nStack Size: {n}/{most}\n--------\nSome text"


def ring(n=0, seen=True):
    name = "Rarity: Unique\nVentor's Gamble\nGold Ring" if seen else "Rarity: Unique\nGold Ring"
    return f"Item Class: Rings\n{name}\n--------\nItem Level: {60 + n}\n--------\n" + ("Greedy" if seen else "Unidentified")


class Bench:
    """The game: an inventory, the bench's three slots, its Reforge button and the new item. lag: how many looks at a slot
    still show the old state after something moved there. dead: base types whose button stays dark. taken: another program has
    Ctrl+Alt+C for itself. slow: ms until a copy is on the clipboard. aim: ms until the game sees what's under the mouse."""
    now = 0

    def __init__(s, inv, is_open=True, lag=0, dead=(), make=None, slots=(None, None, None), out=None, deaf=(), drop=None,
                 blink=False, tail=False, hide=0, taken=False, slow=0, aim=0):
        s.taken, s.slow, s.aim, s.due, s.moved_at, s.alts = taken, slow, aim, [], 0, 0
        s.inv, s.slots, s.out, s.open, s.lag, s.dead = dict(inv), list(slots), out, is_open, lag, dead
        s.make, s.deaf = make or [], deaf                    # deaf: which clicks the game misses (0 = the first)
        s.looks, s.hide = 0, hide                            # hide: how many looks miss what a Reforge left in the slots
        s.tail = tail                                        # which slot Reforge takes a stackable from first: nobody knows
        s.found, s.blink, s.clicked = False, blink, False    # blink: the first look after a click shows nothing
        s.drop = drop                                        # something else that lands in the inventory during the run
        s.stash, s.lifted, s.mouse, s.keys, s.held, s.late = [], [], (0, 0), set(), None, {}
        s.log, s.forged, s.seen = [], 0, set()               # seen: every cell that was read
        s.gone = [None] * 3                                  # what lay in the slots before the last Reforge

    def what(s):
        for i, p in enumerate(SLOTS):
            if s.mouse == p:
                return "slot", i
        if s.mouse == OUT:
            return "out", 0
        if s.mouse == BTN:
            return "button", 0
        for cell, p in XY.items():
            if s.mouse == p:
                return "cell", cell
        return "", None

    def text(s):
        kind, i = s.what()
        return {"slot": lambda: s.slots[i], "out": lambda: s.out, "cell": lambda: s.inv.get(i)}.get(kind, lambda: None)()

    def free(s, text):
        new = BN.look(text)
        if new.stack:
            for cell in DOWN:
                old = s.inv.get(cell) and BN.look(s.inv[cell])
                if old and old.name == new.name and old.stack + new.stack <= 10:
                    s.inv[cell] = stack(new.name, old.stack + new.stack)
                    return cell
        cell = next(c for c in DOWN if c not in s.inv)
        s.inv[cell] = text
        return cell

    def put(s, text):
        """Ctrl+click from the inventory. A stack joins one of its kind in the slots, the rest goes to the first empty slot
        (tried in the game, 22 Dec 2026). Returns what doesn't fit."""
        new = BN.look(text)
        n = new.stack or 0
        for i, there in enumerate(s.slots):
            old = BN.look(there) if there and n else None
            if old and old.name == new.name and old.stack < old.most:
                add = min(n, old.most - old.stack)
                s.slots[i] = stack(new.name, old.stack + add, old.most)
                n -= add
                s.moved(SLOTS[i], there)
        if new.stack:
            text = stack(new.name, n, new.most) if n else None
        if text and None in s.slots:
            i = s.slots.index(None)
            s.slots[i], text = text, None
            s.moved(SLOTS[i], s.gone[i])
        return text

    def moved(s, spot, before=None):
        s.late[spot] = [s.lag, before]

    def click(s, button):
        kind, i = s.what()
        s.log.append((button, kind, i, "ctrl" in s.keys))
        s.clicked = True
        if len(s.log) - 1 in s.deaf:
            return
        if button == "right":
            s.held = i if kind == "cell" and "Scroll of Wisdom" in (s.inv.get(i) or "") else None
            return
        if "ctrl" in s.keys:
            if kind == "cell" and i in s.inv:
                if not s.open:
                    s.stash.append(s.inv.pop(i))
                else:
                    rest = s.put(s.inv.pop(i))
                    if rest:
                        s.inv[i] = rest
            elif kind == "slot" and s.slots[i]:
                s.free(s.slots[i])
                s.slots[i] = None
            elif kind == "out" and s.out:
                s.free(s.out)
                s.out = None
            return
        if kind == "button":
            s.forge()
        elif kind == "cell" and s.held is not None and "Unidentified" in (s.inv.get(i) or ""):
            left = BN.look(s.inv[s.held]).stack - 1
            s.inv[s.held] = stack("Scroll of Wisdom", left, 40)
            if not left:
                del s.inv[s.held]
            s.inv[i], s.held = s.make.pop(0), None
        elif s.text():                                       # a plain click picks the item up: this must never happen
            s.lifted.append(s.text())

    def forge(s):
        if not s.open or s.out:
            return
        inside = [BN.look(t) for t in s.slots if t]
        if not inside or any(t.why or t.base in s.dead for t in inside) or len({t.key for t in inside}) > 1:
            return
        t, s.gone = inside[0], list(s.slots)
        if t.stack:
            if sum(x.stack for x in inside) < 3:
                return
            need, out = 3, stack({"Lesser Iron Rune": "Iron Rune", "Iron Rune": "Greater Iron Rune"}[t.name])
            for i, x in sorted(enumerate(s.slots), reverse=s.tail):
                if x and need:
                    n = BN.look(x).stack
                    s.slots[i] = stack(t.name, n - min(n, need)) if n > need else None
                    need -= min(n, need)
        else:
            if len(inside) < 3:
                return
            s.slots = [None] * 3
            if t.cls == "Wombgifts":
                out = min((x.text for x in inside), key=lambda x: BN.look(x).ilvl).replace("Signet", "Banded")
            else:
                out = way(t.tier + 1) if t.tier else ring(n=s.forged, seen=False) if t.cls == "Rings" else \
                    tablet(min(10, sum(x.uses for x in inside)), t.base.split()[0], seen=False, n=s.forged % 9)
        s.out, s.forged = out, s.forged + 1
        s.moved(OUT)
        if s.drop:
            s.free(s.drop)
            s.drop = None

    def wait(s, ms):
        s.now += ms
        while s.due and s.due[0][0] <= s.now:
            clip["t"] = s.due.pop(0)[1]

    def copy(s, plain=False):
        s.seen.add(s.what()[1])
        s.looks += 1
        s.alts += not plain
        if s.taken and not plain or s.now - s.moved_at < s.aim:
            return
        if s.hide and s.forged and s.what()[0] == "slot" and s.text():
            s.hide -= 1
            return
        blind, s.clicked = s.blink and s.clicked, False
        if blind:
            return
        late = s.late.get(s.mouse, [0, None])
        if late[0] > 0:
            late[0] -= 1
            if late[1]:
                clip["t"] = late[1]
        elif s.text():
            s.due.append((s.now + s.slow, s.text()))
            s.wait(0)
            s.found = s.found or s.mouse == OUT              # the new item was seen


pg.moveTo = lambda x, y, **k: (setattr(GAME, "mouse", (x, y)), setattr(GAME, "moved_at", GAME.now))
pg.click = lambda button="left": GAME.click(button)
pg.keyDown = lambda k: GAME.keys.add(k)
pg.keyUp = lambda k: GAME.keys.discard(k)
m.DATA_DIR = tempfile.mkdtemp()
m.CONFIG_FILE = os.path.join(m.DATA_DIR, "config.json")
m.send_copy = lambda hold=0, plain=False: GAME.copy(plain)
a = m.App()
a.clog.enabled = False
a._sleep = lambda ms: GAME.wait(ms)                          # its clock: nobody really waits
a._clock = lambda: GAME.now
m.time.sleep = lambda s: None                                # ... and Ctrl+click needs no real time either


def status():
    c = a.views["bn"]["status_lbl"].config.call_args_list, a.views["bn"]["detail_lbl"].config.call_args_list
    return tuple(next((x[1]["text"] for x in reversed(l) if "text" in x[1]), "") for l in c)


def positions(**over):
    for k, (x, y) in dict(dict(bn_slot1=SLOTS[0], bn_slot3=SLOTS[2], bn_btn=BTN, bn_out=OUT, bn_scroll=(0, 0)), **over).items():
        a.vars[k + "_x"].set(x); a.vars[k + "_y"].set(y)
    for k, v in dict(inventory_x1=X1, inventory_y1=Y1, inventory_x2=X2, inventory_y2=Y2, copy_ms=1, action_ms=1).items():
        a.vars[k].set(v)


def pump():
    """What the window does with the messages of a run. Returns the log lines."""
    n = len(a.log_lines)
    a._poll()
    return [l[10:] for l in a.log_lines[n:]]


def read(inv, cells=None, **game):
    """Marks the cells and reads them, like the Read items button."""
    global GAME
    GAME = Bench(inv, **game)
    a.bn_cells["inventory"] = set(cells if cells is not None else inv)
    a.stop_event.clear(); a.pause_event.clear()
    a._bn_reset()
    a._bn_read_run(a._bn_cfg())
    return pump()


def run():
    """Works the list off, like Start."""
    a.stop_event.clear(); a.pause_event.clear()
    a._bn_run(a._bn_cfg(), a._bn_todo())
    return pump()


col = lambda *texts, first=0: dict(zip(DOWN[first:], texts))
positions()
a.vars["bn_rx"].set("")
check(not any(m.DEFAULTS[k] for k in ("bn_again", "bn_rx", "bn_slot1_x", "bn_scroll_x")), "new players start with nothing set")

# ---------------------------------------------------------------- reading: a list, and nothing clicked
THREE = col(tablet(2), tablet(3), tablet(4))
log = read({**THREE, (0, 5): stack("Chaos Orb", 5)}, cells=list(THREE) + [(0, 5), (4, 11)])
check(not GAME.log and GAME.inv[(0, 0)] == tablet(2), ("reading never clicks", GAME.log))
check(len(a.bn_swaps) == 1 and a.bn_swaps[0].goes_in == "3 × Breach Tablet, magic", a.bn_swaps)
check([(t.cell, w) for t, w in a.bn_left] == [((0, 5), "no recipe the app knows")], a.bn_left)
check(status()[0] == "LIST READY" and "1 three" in status()[1] and "Start" in status()[1], status())
said = a.bn_left_lbl.config.call_args[1]["text"]
check(said.replace("\u00a0", " ") == "Left alone:  1 × no recipe the app knows" and "no recipe the app knows" not in said,
      ("one reason stays on one line", said))
# nothing to do: says so, and Start reads again instead of running
read({(0, 0): tablet(2)})
check(status()[0] == "NO THREES" and not a._bn_todo(), status())
read({}, cells=[(0, 0)])
check(status()[0] == "NO ITEMS", status())

# ---------------------------------------------------------------- "it doesn't find any items" in full cells (a player's report, 25 Dec 2026)
FULL = dict(zip(DOWN, [tablet(2), tablet(3), tablet(4), stack("Chaos Orb", 5), way(3)]))
got = lambda: {t.cell: t.text for t in a.bn_things}


def fresh(taken=lambda: False):
    a._plain_copy = None; a._told_plain = False; m.KY.copy_taken = taken


front_ = m.VO.game_in_front
m.VO.game_in_front = lambda: True


# something has Ctrl+Alt+C for itself and Windows doesn't know: Ctrl+C gives the same text
fresh()
log = read(FULL, cells=DOWN, taken=True)
check(got() == FULL and status()[0] == "LIST READY" and not GAME.log, (status(), sorted(got())))
check(sum("Ctrl+C" in l for l in log) == 1 and GAME.alts <= 3, ("said once, and only tried at the first item", GAME.alts, log))
n = GAME.alts; read(FULL, cells=DOWN, taken=True)
check(got() == FULL and GAME.alts == 0, ("remembered for the next time", GAME.alts))
fresh(lambda: True); read(FULL, cells=DOWN, taken=True)
check(got() == FULL and GAME.alts == 0, "Windows says so: Ctrl+Alt+C isn't even pressed")
# a slow game, or one that sees late what's under the mouse: every item is found, in its own cell, and it isn't blamed on the keys
for game in (dict(slow=250), dict(slow=390), dict(aim=60), dict(aim=120), dict(slow=200, aim=100)):
    for cells in (DOWN, DOWN[2:5], DOWN[:4]):
        fresh(); log = read(FULL, cells=cells, **game)
        check(got() == {c: t for c, t in FULL.items() if c in cells}, (game, sorted(got()), status()))
        check(not a._plain_copy and not any("Ctrl+C" in l for l in log), (game, "its keys work", log))
# the run that swaps goes on as patiently, and knows that reading works
for game in (dict(slow=250), dict(slow=390), dict(taken=True)):
    fresh(); read(FULL, cells=DOWN, **game); GAME.looks = 0; run()
    check(GAME.forged == 1 and status()[0] == "DONE" and not GAME.lifted and tablet(9, seen=False) in GAME.inv.values() and GAME.looks <= 22, (game, status(), GAME.looks, GAME.inv))
# a few empty cells in front, as when the whole inventory is marked
for first in (1, 5, 9):
    late = dict(zip(DOWN[first:], FULL.values()))
    for game in (dict(taken=True), dict(slow=300), dict(aim=100)):
        fresh(); read(late, cells=DOWN, **game)
        check(got() == late, (first, game, sorted(got()), status()))
# a game that answers at once: as before, one short look at every cell once an item was read
fresh(); read(FULL, cells=DOWN)
check(got() == FULL and GAME.looks == 60 == GAME.alts and GAME.now <= 60 * 240 + 2000, ("no second look, and once two seconds for an answer that comes late", GAME.looks, GAME.now))
# really empty: a second look at the first ten, seconds and not minutes. The text says what else it can be
fresh(); read({}, cells=DOWN)
check(status()[0] == "NO ITEMS" and GAME.looks == 70 and GAME.now <= 60 * 240 + 10 * 450 + 2000, (status(), GAME.looks, GAME.now))
check(all(w in status()[1] for w in ("inventory open", "in front", "Test positions")) and "Options > Input" not in status()[1], status())
way_ = m.KY.in_the_way; m.KY.in_the_way = lambda shift, text=None: [] if shift else [("Dodge/Sprint", "Control")]
read({}, cells=DOWN[:3])
check("Dodge/Sprint is on Control" in status()[1] and "Options > Input" in status()[1], ("his own key closes the inventory", status()))
read(FULL, cells=DOWN[:3]); check("Dodge/Sprint" not in status()[1], status())
m.KY.in_the_way = way_
# copied fine, but the word list for his language is missing: that isn't an empty cell
lang_ = m.LN.item_language, a._tr
m.LN.item_language = lambda text: "Thai" if text.startswith("Item Class") else ""; a._tr = lambda text: text.replace("Rarity:", "?")
read(FULL, cells=DOWN[:3]); check(status()[0] == "NO ITEMS" and "Your game's language is Thai" in status()[1], status())
m.LN.item_language, a._tr = lang_
# a clipboard that another program holds for a moment
pc_ = m.pyperclip.copy; busy = [2]


def held(text):
    if busy[0]:
        busy[0] -= 1
        raise RuntimeError("Error calling OpenClipboard")
    pc_(text)


# another window is in front: Ctrl+C means something else there, so the other keys are left alone
win_, there_ = m.IS_WIN, m.VO.game_there; m.IS_WIN = True; m.VO.game_in_front = m.VO.game_there = lambda: False      # (no window has the game's name: with one, the run would stop here)
fresh(); read({}, cells=DOWN[:9]); check(GAME.looks == GAME.alts == 9, (GAME.looks, GAME.alts)); m.IS_WIN = win_; m.VO.game_in_front, m.VO.game_there = lambda: True, there_
m.pyperclip.copy = held; fresh(); read(FULL, cells=DOWN[:5]); m.pyperclip.copy = pc_
check(set(got()) >= set(DOWN[1:5]), ("the clipboard was busy for a moment", sorted(got())))
fresh(); m.VO.game_in_front = front_

# ---------------------------------------------------------------- a read clicks nothing, so nothing brings the game to the front: the app does
calls, front = [], [False]
win_ = m.IS_WIN, m.VO.game_in_front, a._game_focus, a._bn_launch
m.IS_WIN, m.VO.game_in_front, a._game_focus, a._bn_launch = True, lambda: front[0], lambda: calls.append("focus") or True, lambda: calls.append("run")
a.bn_cells["inventory"] = set(DOWN[:3])
a.start(from_hotkey=True, kind="bn"); check(calls == ["focus", "run"], ("Start was pressed in the app, and he didn't click into the game", calls)); a.run_kind = None
calls.clear(); front[0] = True
a.start(from_hotkey=True, kind="bn"); check(calls == ["run"], ("in front already: nothing is touched", calls)); a.run_kind = None
m.IS_WIN, m.VO.game_in_front, a._game_focus, a._bn_launch = win_

# ---------------------------------------------------------------- one three
read(THREE)
log = run()
check(GAME.forged == 1 and not GAME.lifted and not GAME.stash, GAME.log)
check(GAME.inv == {(0, 0): tablet(9, seen=False)}, ("taken out into the first free cell", GAME.inv))
check([x for x in GAME.log if x[0] == "left"] == [("left", "cell", (0, 0), True), ("left", "cell", (1, 0), True),
                                                  ("left", "cell", (2, 0), True), ("left", "button", 0, False),
                                                  ("left", "out", 0, True)], ("nothing else is clicked", GAME.log))
check(status()[0] == "DONE" and "1 swap" in status()[1] and "3 items" in status()[1], status())
check(a.bn_stats["swaps"] == 1 and a.bn_stats["used"] == 3 and a.bn_stats["new"] == 1, a.bn_stats)
check(not a._bn_todo(), "done ones aren't done again")
check(GAME.seen <= {(0, 0), (1, 0), (2, 0), 0, 1, 2}, ("without the switch no other cell is looked at", GAME.seen))
check(not GAME.keys, "no key is left down")

# several, a waystone among them, and one the player unticked
inv = col(*[tablet(3, n=i) for i in range(3)], *[way(3)] * 3, *[tablet(5, "Ritual", n=i) for i in range(3)])
read(inv)
check(len(a.bn_swaps) == 3, a.bn_swaps)
a._bn_set(a.bn_swaps[1], False)
run()
check(GAME.forged == 2 and sum(t == way(3) for t in GAME.inv.values()) == 3, ("the unticked waystones stay", GAME.inv))
a._bn_set(a.bn_swaps[1], True)
run()                                                        # ticked again: Start goes on with what's left
check(GAME.forged == 3 and way(4) in GAME.inv.values(), GAME.inv)

# stacks: Reforge once per three, the rest of the stack comes back out
read({(0, 0): stack("Lesser Iron Rune", 7)})
run()
check(GAME.forged == 2 and sorted(GAME.inv.values()) == [stack("Iron Rune", 2), stack("Lesser Iron Rune", 1)], GAME.inv)
check(GAME.slots == [None] * 3 and GAME.out is None and a.bn_stats["used"] == 6, a.bn_stats)
for tail in (False, True):
    for sizes, forged, rest in (((2, 1), 1, 0), ((2, 2), 1, 1), ((1,) * 7, 2, 1), ((9, 8), 5, 2), ((10, 10, 9), 9, 2)):
        read(col(*[stack("Lesser Iron Rune", n) for n in sizes]), tail=tail)
        check(len(a.bn_swaps) == 1 and a.bn_swaps[0].times == forged, (sizes, a.bn_swaps))
        run()
        want = [stack("Iron Rune", forged)] + [stack("Lesser Iron Rune", rest)] * bool(rest)
        check(GAME.forged == forged and sorted(GAME.inv.values()) == want and not any(GAME.slots), (sizes, tail, GAME.inv, GAME.slots))
        check(status()[0] == "DONE" and a.bn_stats["used"] == 3 * forged, (sizes, status(), a.bn_stats))

# nothing goes in (tried in the game with the bench closed): it says so after a few looks, not after half a minute
read({(0, 0): stack("Lesser Iron Rune", 3)}, deaf=range(99))
GAME.looks = 0
run()
check(status()[0] == "STOPPED" and "stay in your inventory" in status()[1] and len(GAME.log) == 2, (status(), GAME.log))
check(GAME.looks <= 22, ("looks before it stops", GAME.looks))
# what's left of a stack can't be found in the slots: never "done" with something still in there
read({(0, 0): stack("Lesser Iron Rune", 4)}, hide=99)
run()
check(GAME.forged == 1 and any(GAME.slots) and status()[0] == "STOPPED" and "still in the bench" in status()[1], (GAME.slots, status()))
read({(0, 0): stack("Lesser Iron Rune", 4)}, hide=1)         # one look that misses it is fine
run()
check(status()[0] == "DONE" and not any(GAME.slots), (status(), GAME.slots))
# a missed click or a slow game with stacks
for missed in (0, 1, 2, 3):
    read(col(stack("Lesser Iron Rune", 2), stack("Lesser Iron Rune", 2)), deaf=(missed,))
    run()
    check(GAME.forged == 1 and status()[0] == "DONE" and sorted(GAME.inv.values()) == [stack("Iron Rune"), stack("Lesser Iron Rune")],
          (missed, status(), GAME.inv))
read(col(stack("Lesser Iron Rune", 9), stack("Lesser Iron Rune", 8)), lag=1)
run()
check(GAME.forged == 5 and status()[0] == "DONE" and not any(GAME.slots), (status(), GAME.inv))
# Wombgifts: single items, though the game calls them currency
gift = lambda n: f"Item Class: Wombgifts\nRarity: Currency\nSignet Wombgift\n--------\nItem Level: {n}\nRequires 952 Hiveblood"
read(col(gift(79), gift(80), gift(80), gift(80)))
run()
check(GAME.forged == 1 and GAME.inv == {(0, 0): gift(79), (1, 0): gift(80).replace("Signet", "Banded")}, GAME.inv)

# a slow game: the item shows in the slot a moment later, and so does the new one
read(THREE, lag=2)
run()
check(GAME.forged == 1 and status()[0] == "DONE" and not GAME.lifted, status())
read(col(*[tablet(3, n=i) for i in range(3)], *[way(3)] * 3), lag=2)    # the slots still show the last three for a moment
run()
check(GAME.forged == 2 and status()[0] == "DONE" and way(4) in GAME.inv.values(), (status(), GAME.inv))
# a click the game missed is tried once more
for missed in (0, 1, 3, 4):                                  # into the slots, Reforge, the new item out
    read(THREE, deaf=(missed,), blink=True)
    run()
    check(GAME.forged == 1 and status()[0] == "DONE" and GAME.inv == {(0, 0): tablet(9, seen=False)}, (missed, status(), GAME.inv))
read(THREE, deaf=(4, 5))                                     # it can't be taken out: say so instead of going on
run()
check(status()[0] == "STOPPED" and "can't be taken out" in status()[1], status())

# ---------------------------------------------------------------- when something isn't as expected, it stops
read(col(*[tablet(3, n=i) for i in range(6)]), is_open=False)
run()
check(len(GAME.stash) == 1 and GAME.forged == 0, ("the bench is closed: one item at most goes elsewhere", GAME.stash))
check(status()[0] == "STOPPED" and "open" in status()[1] and "stash" in status()[1], status())
read(THREE, slots=(way(1), None, None))
run()
check(not GAME.log and status()[0] == "BENCH NOT EMPTY", ("something was in the bench already", status()))
read(THREE, out=way(1))
run()
check(not GAME.log and status()[0] == "BENCH NOT EMPTY", status())
# an item was moved or swapped since the list was made: that three is left out, the next one goes on
read({**col(*[tablet(3, n=i) for i in range(3)]), **col(*[way(3)] * 3, first=5)})
GAME.inv[(1, 0)] = way(9)
log = run()
check(GAME.forged == 1 and way(9) in GAME.inv.values() and tablet(3) in GAME.inv.values(), GAME.inv)
check(any("changed" in l for l in log) and status()[0] == "DONE", (log, status()))
read(THREE)
del GAME.inv[(2, 0)]
run()
check(not GAME.log and status()[0] == "NOTHING DONE", ("gone: nothing is clicked", status()))
# a dark button: the three come back, and no other three of that kind is tried
read({**col(*[tablet(3, n=i) for i in range(6)]), **col(*[way(3)] * 3, first=6)}, dead=("Breach Tablet",))
log = run()
check(GAME.forged == 1 and sum("Breach" in t for t in GAME.inv.values()) == 6 and GAME.slots == [None] * 3, GAME.inv)
check(sum(x[1] == "button" for x in GAME.log) <= 3 and any("doesn't take" in l for l in log), (GAME.log, log))
check(status()[0] == "DONE" and "1 swap" in status()[1], status())


# stop: no click after the key, and the message says what is still in the bench
class Stopper:
    def __init__(s, when):
        s.left = when

    def __call__(s, ms):
        if a.stop_event.is_set():
            raise m._Stopped()
        if len(GAME.log) >= s.left:
            a.stop_event.set()
            s.left = 10 ** 6


for when in (1, 2, 3, 4, 5):
    read(THREE)
    a._sleep = Stopper(when)
    run()
    a._sleep = lambda ms: None
    check(len(GAME.log) == when and status()[0] == "STOPPED", (when, GAME.log, status()))
    n = sum(1 for t in GAME.slots + [GAME.out] if t)
    check(("still in the bench" in status()[1]) == bool(n), (when, n, status()))
    check(not GAME.keys, "no key is left down")
read(THREE)
a._sleep = lambda ms: (_ for _ in ()).throw(m._Stopped()) if GAME.found and GAME.mouse == OUT else None
run()                                                        # the new one was seen, but not taken out yet
a._sleep = lambda ms: None
check(GAME.out and "still in the bench" in status()[1], (GAME.out, status()))
# the mouse in a corner is the other emergency stop
read(THREE)
was = pg.moveTo
pg.moveTo = lambda x, y, **k: (_ for _ in ()).throw(pg.FailSafeException()) if (x, y) == SLOTS[0] else was(x, y)
run()
pg.moveTo = was
check(status()[0] == "ABORTED" and not GAME.keys and GAME.forged == 0, status())
# dry run: looks, never clicks
a.vars["dry_run"].set(True)
read(THREE)
run()
check(not GAME.log and GAME.inv == THREE and status()[0] == "DRY RUN DONE", (GAME.log, status()))
check(a._bn_todo(), "a dry run doesn't tick anything off")
a.vars["dry_run"].set(False)

# ---------------------------------------------------------------- the player's own search
a.bn_keep.set_text('"increased things"')
read(THREE)
check(not a.bn_swaps and {w for _t, w in a.bn_left} == {"matches your search"}, a.bn_left)
a.bn_keep.set_text('"14\\(10-15\\)% increased things"')
inv = col(*[tablet(3, n=i) for i in range(4)])
read(inv)
check([t.cell for t, _w in a.bn_left] == [(2, 0)] and [t.cell for t in a.bn_swaps[0].things] == [(0, 0), (1, 0), (3, 0)], a.bn_left)
a.bn_keep.set_text("")                                       # changed after reading: the list follows at once
check(not any(w == "matches your search" for _t, w in a.bn_left), a.bn_left)
# changed while a run works: that run's list stays, nothing that matches now goes in, and the list follows at the end
read(col(*[tablet(3, n=i) for i in range(3)], *[way(3)] * 3))
was, a._running = a._running, lambda: True
a.bn_keep.set_text('"tier 3"')
a._running = was
check(len(a._bn_todo()) == 2, a.bn_swaps)
log = run()
check(GAME.forged == 1 and sum(t == way(3) for t in GAME.inv.values()) == 3 and any("matches your search" in l for l in log), (log, GAME.inv))
check(not a._bn_todo() and all(x[2] not in [(3, 0), (4, 0), (0, 1)] for x in GAME.log), GAME.log)
read(col(*[tablet(3, n=i) for i in range(3)], *[way(3)] * 3))        # the waystones are kept by the search
check(len(a.bn_swaps) == 1, a.bn_swaps)
was, a._running = a._running, lambda: True
a.bn_keep.set_text("")
a._running = was
run()
check([x.goes_in for x in a._bn_todo()] == ["3 × Waystone (Tier 3)"], ("the list follows the search after the run", a.bn_swaps))
a.bn_keep.set_text('"(broken"')
check(not a._bn_ready_check() and status()[0] == "BROKEN SEARCH", status())
a.bn_keep.set_text("")

# ---------------------------------------------------------------- "Use new items again"
SCROLLS = (4, 11)
positions(bn_scroll=XY[SCROLLS])
a.vars["bn_again"].set(True)
good = tablet(9, mod="Collector's", n=1)
a.bn_keep.set_text('"collector"')
inv = {**col(*[tablet(3, n=i) for i in range(9)]), SCROLLS: stack("Scroll of Wisdom", 5, 40)}
make = [tablet(9, n=0), good, tablet(9, n=2), tablet(10, n=3)]
read(inv, cells=DOWN[:9], make=list(make))
check(len(a.bn_swaps) == 3, a.bn_swaps)
log = run()
check(GAME.forged == 3 and good in GAME.inv.values(), ("9 tablets make 3; one is kept, two aren't three", GAME.inv))
check(BN.look(GAME.inv[SCROLLS]).stack == 2 and a.bn_stats["kept"] == 1 and a.bn_stats["new"] == 3, a.bn_stats)
check(not GAME.lifted and any("Kept" in l for l in log), log)
green = lambda: {cell for cell, state in a.bn_grid.state.items() if state == "hit"}
check(green() == {cell for cell, t in GAME.inv.items() if "Tablet" in t}, ("the new ones are green on the grid", a.bn_grid.state))
a.bn_keep.set_text('"collectors"')                           # a new search never brings back what was used up
check(not a._bn_todo() and not a.bn_things, (a.bn_swaps, a.bn_things))
# without a match they go in again, with one that had no third before
a.bn_keep.set_text('"nothing like this"')
read({**inv, (4, 1): tablet(1, n=8)}, cells=DOWN[:10], make=[tablet(9, n=i) for i in range(9)])
run()
check(GAME.forged == 4 and a.bn_stats["swaps"] == 4 and sum("Tablet" in t for t in GAME.inv.values()) == 2, (GAME.inv, a.bn_stats))
check(status()[0] == "DONE", status())
# what comes out identified (waystones, runes) needs no scroll
read({**col(*[way(3)] * 9), SCROLLS: stack("Scroll of Wisdom", 5, 40)}, cells=DOWN[:9])
run()
check(GAME.forged == 4 and [t for t in GAME.inv.values() if "Waystone" in t] == [way(5)], GAME.inv)
check(BN.look(GAME.inv[SCROLLS]).stack == 5, "no scroll used")
read({(0, 0): stack("Lesser Iron Rune", 9)}, cells=[(0, 0)])
run()
check(GAME.forged == 4 and [t for t in GAME.inv.values()] == [stack("Greater Iron Rune")], GAME.inv)
# out of scrolls: the list is still finished, the new ones stay unidentified and nothing is lifted
read({**inv, SCROLLS: stack("Scroll of Wisdom", 1, 40)}, cells=DOWN[:9], make=[tablet(9, n=i) for i in range(9)])
log = run()
check(GAME.forged == 3 and not GAME.lifted and sum("Unidentified" in t for t in GAME.inv.values()) == 2, GAME.inv)
check(any("Scroll" in l for l in log) and "scroll" in status()[1].lower(), (log, status()))
# ... and no new round starts, also when three identified ones are there
read({**col(*[tablet(3, n=i) for i in range(9)], *[tablet(3, "Ritual", n=i) for i in range(3)]),
      SCROLLS: stack("Scroll of Wisdom", 3, 40)}, cells=DOWN[:12], make=[tablet(9, n=i) for i in range(9)])
run()
check(GAME.forged == 4 and BN.look(GAME.inv[DOWN[3]]).why == "not identified", (GAME.forged, GAME.inv))
# what had no third joins in: 11 make 3, those and the 2 make 1 more, and that one with the last 2 another
a.bn_keep.set_text("")
read({**col(*[tablet(3, n=i) for i in range(9)], tablet(4, n=1), tablet(4, n=2)), SCROLLS: stack("Scroll of Wisdom", 9, 40)},
     cells=DOWN[:11], make=[tablet(9, n=i) for i in range(9)])
run()
check(GAME.forged == 5 and sum("Tablet" in t for t in GAME.inv.values()) == 1, (GAME.forged, GAME.inv))
# stacks: new runes join a marked stack and go on from there; what's left over is used too
read(col(stack("Lesser Iron Rune", 10), stack("Iron Rune", 4)))
run()
check(GAME.forged == 5 and sorted(GAME.inv.values()) == [stack("Greater Iron Rune", 2), stack("Iron Rune"), stack("Lesser Iron Rune")],
      (GAME.forged, GAME.inv))
read(col(stack("Iron Rune", 2), stack("Lesser Iron Rune", 3)))        # the 2 aren't left alone in the end
check([w for _t, w in a.bn_left] == ["no three of them"], a.bn_left)
run()
check(GAME.forged == 2 and not a.bn_left and green() == {(0, 0)}, (a.bn_left, green(), GAME.inv))
check(not a.bn_left_lbl.config.call_args[1]["text"], a.bn_left_lbl.config.call_args)
read(col(stack("Iron Rune", 5), stack("Lesser Iron Rune", 3)))        # 2 are left over, and the new one makes them 3
run()
check(GAME.forged == 3 and list(GAME.inv.values()) == [stack("Greater Iron Rune", 2)], (GAME.forged, GAME.inv))
# new runes made a stack of a later row grow, so its stacks don't all fit any more: the last one waits for the next round
iron = lambda n: stack("Iron Rune", n)
for again, greater in ((True, 11), (False, 8)):              # 10 + 10 + 4 go in, 9 wait
    a.vars["bn_again"].set(again)
    read(col(stack("Lesser Iron Rune", 9), iron(10), iron(10), iron(1), iron(9)))
    check([x.times for x in a.bn_swaps] == [3, 10], [vars(x) for x in a.bn_swaps])
    run()
    have = lambda name: [BN.look(t).stack for t in GAME.inv.values() if t.split("\n")[2] == name]
    check(status()[0] == "DONE" and sum(have("Greater Iron Rune")) == greater, (again, status(), GAME.inv))
    check(sum(have("Iron Rune")) == 33 - 3 * greater and not any(GAME.slots), (again, have("Iron Rune"), GAME.slots))
a.vars["bn_again"].set(True)
# ... but never when the player took the tick off that stack, or didn't mark it
read(col(stack("Iron Rune", 4), stack("Lesser Iron Rune", 9)))
a._bn_set(next(x for x in a.bn_swaps if x.things[0].cell == (0, 0)), False)
run()
check(GAME.forged == 3 and GAME.inv == {(0, 0): stack("Iron Rune", 7)} and all(x[2] != (0, 0) for x in GAME.log), GAME.inv)
read(col(stack("Iron Rune", 4), stack("Lesser Iron Rune", 9)), cells=[(1, 0)])
run()
check(GAME.forged == 3 and GAME.inv == {(0, 0): stack("Iron Rune", 7)} and all(x[2] != (0, 0) for x in GAME.log), GAME.inv)
a.bn_keep.set_text('"^iron rune$"')
read({(0, 0): stack("Lesser Iron Rune", 9)})
run()
check(GAME.forged == 3 and GAME.inv == {(0, 0): stack("Iron Rune", 3)} and a.bn_stats["kept"] == 3, (GAME.inv, a.bn_stats))
a.bn_keep.set_text("")
# an unmarked item that looks just like a new one isn't taken for it
read(col(way(4), *[way(3)] * 9), cells=DOWN[1:10])
run()
check(GAME.forged == 4 and GAME.inv[(0, 0)] == way(4) and all(x[2] != (0, 0) for x in GAME.log), (GAME.forged, GAME.inv))
# something else that lands in the free cell during the run is neither identified nor used
loot = ring(seen=False)
log = read({**col(*[tablet(3, n=i) for i in range(3)]), SCROLLS: stack("Scroll of Wisdom", 5, 40)}, cells=DOWN[:3],
           make=[tablet(9, n=i) for i in range(9)], drop=loot)
log = run()
check(loot in GAME.inv.values() and BN.look(GAME.inv[SCROLLS]).stack == 5 and any("Couldn't find" in l for l in log), (log, GAME.inv))
# uniques: the player ticks them himself, and new ones aren't used again on their own
read({**col(*[ring(n=i) for i in range(9)]), SCROLLS: stack("Scroll of Wisdom", 5, 40)}, cells=DOWN[:9],
     make=[ring(n=i) for i in range(9)])
check(len(a.bn_swaps) == 3 and not a._bn_todo(), a.bn_swaps)
for x in a.bn_swaps:
    a._bn_set(x, True)
run()
check(GAME.forged == 3 and sum("Ventor" in t for t in GAME.inv.values()) == 3, (GAME.forged, GAME.inv))
# items the player didn't mark are never touched, wherever the new item lands
gem = stack("Divine Orb", 3)
read({(0, 0): gem, SCROLLS: stack("Scroll of Wisdom", 5, 40), **col(*[tablet(3, n=i) for i in range(9)], first=1)},
     cells=DOWN[1:10], make=[tablet(9, n=i) for i in range(9)])
run()
check(GAME.inv[(0, 0)] == gem and GAME.forged == 4 and all(x[2] != (0, 0) for x in GAME.log), (GAME.forged, GAME.inv))
# many unmarked items before the first free cell: 25 took 8 seconds in the game, so the log says what the mouse is doing
said = lambda log: sum("first free cell" in l for l in log)
read(col(*[gem] * 10, *[way(3)] * 6), cells=DOWN[10:16])
log = run()
check(said(log) == 1 and GAME.forged == 2 and green() == {DOWN[10], DOWN[11]}, (log, green()))
read(col(*[way(3)] * 6))
check(not said(run()) and GAME.forged == 2, GAME.inv)
# stopped after the first three and started again: the cells that got free in between are known
read(col(*[way(3)] * 9))
a._sleep = Stopper(6)                                        # 5 clicks for the first three, 1 for the next
run()
a._sleep = lambda ms: None
check(GAME.forged == 1 and status()[0] == "STOPPED" and GAME.slots[0] == way(3), (GAME.forged, status()))
GAME.slots = [None] * 3                                      # the player takes it out again
GAME.free(way(3))
log = run()
check(status()[0] == "DONE" and GAME.forged == 2 and not any("Couldn't find" in l for l in log), (status(), log, GAME.inv))
check(green() == {cell for cell, t in GAME.inv.items() if t == way(4)} and len(green()) == 2, (green(), GAME.inv))
# Pause waits between two rows, never with something in the bench
waits, was = [], a._wait_if_paused
a._wait_if_paused = lambda: waits.append(any(GAME.slots) or bool(GAME.out))
read(col(*[tablet(3, n=i) for i in range(3)], *[way(3)] * 3))
waits.clear()
run()
a._wait_if_paused = was
check(len(waits) == 2 and not any(waits), waits)
# the scroll position is needed only with the switch on
positions()
check(not a._bn_ready_check() and status()[0] == "NO POSITIONS" and "Scroll" in status()[1], status())
a.vars["bn_again"].set(False)
check(a._bn_ready_check(), status())
positions(bn_btn=(0, 0))
check(not a._bn_ready_check() and "Reforge" in status()[1], status())
positions()
a.bn_cells["inventory"] = set()
check(not a._bn_ready_check() and status()[0] == "NO CELLS", status())

# ---------------------------------------------------------------- Start and F9: the first press reads, the next one runs
started, launch = [], a._bn_launch
a._countdown, a._bn_launch = lambda n, then, msg: then(), lambda: started.append(len(a._bn_todo()))
a.bn_cells["inventory"] = {(0, 0), (1, 0), (2, 0)}
a.bn_swaps, a.bn_left = [], []
a._bn_reset()
a.start(kind="bn")
check(started == [0], ("nothing to work off yet: this one reads", started))
read(THREE); a.run_kind = None; a.start(kind="bn")
check(started == [0, 1], ("now there is a list to work off", started))
a._bn_launch = launch

# positions from the screen size: the bench sits in the middle of what the inventory leaves free
import poe2_calib as CB
b = CB.bench(3440, 1440)
check(b["slot1"][1] == b["slot3"][1] and b["out"][0] == b["btn"][0] == round((b["slot1"][0] + b["slot3"][0]) / 2), b)
half = CB.bench(1920, 1080)
check(half["btn"][0] < CB.grid("inventory", 1920, 1080)[0][0] and abs(half["btn"][1] - b["btn"][1] * 0.75) <= 1, half)
a.cal_screen = (3440, 1440)
a._bn_fill_positions()
check((a.vars["bn_slot1_x"].get(), a.vars["bn_slot1_y"].get()) == b["slot1"] and a.vars["inventory_x1"].get() == 2613, "filled in")
print(count, "checks passed")
