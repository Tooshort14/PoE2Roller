# Omens in "Run in game" (23 Dec 2026). In the game a right-click switches an omen on, a second one off again, and when one of a stack was
# used the rest STAYS ON. The app right-clicked it before every orb, so every second orb of a repeated step went without the omen.
# The fake game does it like the real one. What the app sees of the screen comes in four kinds: "clear" (the red border as in the game),
# "odd" (other colours, as a monitor setting could make them), "black" and "none" (the screen can't be read, as on a Mac).
# Run: python tests/smoke_omens.py
import os, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "smoke_waits.py"), encoding="utf-8").read().split("CORNER = False  ")[0])
CORNER, TL = False, m.TL
WHITTLE, LEFT, RIGHT, EXALT = (2612, 962), (2612, 1032), (2682, 962), (90, 20)          # inventory cells are 70 points wide at 1440p
ORB_OF = {WHITTLE: "Chaos Orb", LEFT: "Exalted Orb", RIGHT: "Exalted Orb"}
NAMES = {WHITTLE: "Omen of Whittling", LEFT: "Omen of Sinistral Exaltation", RIGHT: "Omen of Dextral Exaltation"}
P = lambda n: mod("Prefix", "Heavy", 6, f"{75 + n}(75-89)% increased Physical Damage")
S = lambda n: mod("Suffix", "of Renown", 2, f"{14 + n % 3}(14-16)% increased Attack Speed")


class Open(Bow):
    """A rare bow with free slots for Exalted Orbs: an omen says which side the new mod lands on, without one it is a suffix."""
    def __init__(s): s.mods, s.omens, s.rarity = [P(0)], [], "Rare"
    def take(s, orb):
        side = "P" if "Omen of Sinistral Exaltation" in s.omens else "S"
        s.mods.append((P if side == "P" else S)(len(s.mods)))
        return True
    def text(s): return "Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n" + "".join(s.mods)


class OGame(Game):
    """on: the omens switched on when the run starts. deaf_omen: the right-clicks on omens that the game misses (1 = the first).
    frame: how long the red border takes to change, {click: ms}."""
    def __init__(s, item, on=(), deaf_omen=(), sees="clear", many=9, frame=None, **k):
        super().__init__(item, **k)
        s.stacks[EXALT] = ["Exalted Orb", 20]
        for at, name in NAMES.items():
            s.stacks[at] = [name, many]
        s.on, s.deaf_omen, s.sees, s.frame, s.shown = set(on), set(deaf_omen), sees, frame or {}, [(-1, set(on))]
        s.omen_clicks, s.wrong, s.spent = 0, [], []
        s.at_pause = None
    def take(s, b):
        if s.at not in ORB_OF or s.closed:
            return super().take(b)
        if b != "right" or s.hand:
            s.wrong.append(("a click on an omen that must not be", b, s.hand))
        s.omen_clicks += 1
        if s.omen_clicks not in s.deaf_omen and s.stacks[s.at][1]:
            s.on ^= {s.at}
            s.show(s.frame.get(s.omen_clicks, 80))
    def show(s, ms=0): s.shown.append((s.ms + ms, set(s.on)))
    def use(s, at):
        mine = [o for o in s.on if ORB_OF[o] == s.stacks[at][0]]
        s.item.omens = [NAMES[o] for o in mine]
        if not super().use(at):
            return
        s.spent.append([NAMES[o].split()[2] for o in mine])
        for o in mine:
            s.stacks[o][1] -= 1
            if not s.stacks[o][1]:
                s.on.discard(o)
        s.show()
        return True
    def picture(s, x, y, half):
        """The screen around a spot: a dark inventory with the numbers on the stacks, and the border of every omen that is on."""
        if s.sees == "none":
            return None
        n = 2 * half
        if s.sees == "black":
            return bytes(n * n * 4)
        data = bytearray(b"".join(bytes(((k * 7) % 23 + 5, (k * 5) % 19 + 5, (k * 3) % 17 + 5, 0)) for k in range(n)) * n)
        on = [o for t, o in s.shown if t <= s.ms][-1]
        def dot(px, py, colour):
            i, j = px - x + half, py - y + half
            if 0 <= i < n and 0 <= j < n:
                data[(j * n + i) * 4:(j * n + i) * 4 + 3] = bytes(reversed(colour))
        for o in on:
            for k in range(-35, 36):
                for d in range(3):
                    for px, py, colour in ((o[0] - 36 + d, o[1] + k, (229, 72, 33)), (o[0] + 34 + d, o[1] + k, (229, 72, 33)),
                                           (o[0] + k, o[1] - 36 + d, (238, 94, 28)), (o[0] + k, o[1] + 34 + d, (190, 24, 12))):
                        dot(px, py, colour if s.sees == "clear" else (200, 200, 205))
        for o in ORB_OF:                                                # the white number of the stack
            for k in range(8):
                dot(o[0] - 25, o[1] - 30 + k, (240, 240, 240))
        return bytes(data)


m.screen_part = lambda x, y, half: GAME.picture(x, y, half)
step = lambda kind, omen=None, repeat="Once", top=1: {
    "kind": kind, "tier": "Orb", "repeat": repeat, "max": top,
    "omen": next((k for k, v in TL.OMEN_PRICE_NAME.items() if omen and v == "omen of " + omen), "None")}
POS = {"Item": SPOT, "Chaos Orb": CHAOS, "Exalted Orb": EXALT, **{v: k for k, v in NAMES.items()}}


def route(steps, dry=False, most=50, cells=None):
    return lambda: a._pl_run(dict(a._waits(), max_total=most, need=1, dry_run=dry, stop_hit=False, pos=dict(POS)), steps, [phys], cells)


def go(steps, game, **k):
    """One route in the fake game. Returns (label, detail, log, numbers) and checks what holds for every run."""
    a.stop_event.clear(); a.pause_event.clear()
    end, text, log, st = run(route(steps, **k), game)
    check(not game.wrong, (end, text, game.wrong))
    return end, text, log, st


WHITTLING = [step("Chaos", "whittling", "Until a stat lands", 20)]
EVERY = ("clear", "odd", "black", "none")
# ---- the rest of a stack stays on: every orb gets its omen, and the page counts what was used ----
for sees in EVERY:
    end, text, log, st = go(WHITTLING, OGame(Bow(5), sees=sees))
    check((end, st["used"]) == ("MATCH FOUND", {"Chaos Orb": 5, "Omen of Whittling": 5}), (sees, end, text, st))
    check(GAME.spent == [["Whittling"]] * 5 and GAME.stacks[WHITTLE][1] == 4, ("no orb without the omen", sees, GAME.spent))
    check(not GAME.on, ("switched off again, or the player's next orb uses one up", sees, GAME.on))
    end, text, log, st = go(WHITTLING, OGame(Bow(9), sees=sees, many=3))
    check((end, st["used"]) == ("STOPPED", {"Chaos Orb": 3, "Omen of Whittling": 3}) and "no Omen of Whittling" in text, ("out of omens", sees, end, text))
# ---- the omen is on already when the run starts, or the game misses the click on it ----
for how in (dict(on={WHITTLE}), dict(deaf_omen={1}), dict(deaf_omen={1, 2}), dict(on={WHITTLE}, deaf_omen={1})):
    end, text, log, st = go(WHITTLING, OGame(Bow(4), **how))
    check((end, GAME.spent, st["used"]) == ("MATCH FOUND", [["Whittling"]] * 4, {"Chaos Orb": 4, "Omen of Whittling": 4}), (how, end, text, GAME.spent))
end, text, log, st = go(WHITTLING, OGame(Bow(4), deaf_omen=range(1, 99)))
check((end, st["used"], GAME.used) == ("STOPPED", {}, []) and "switch" in text and "Omen of Whittling" in text, ("no orb without it", end, text, st))
# where the app can't see the border, it finds out after the first orb, says so and stops
for sees in ("black", "none"):
    for how in (dict(on={WHITTLE}), dict(deaf_omen={1})):
        end, text, log, st = go(WHITTLING, OGame(Bow(4), sees=sees, **how))
        check((end, st["used"], st["total"], GAME.spent) == ("STOPPED", {"Chaos Orb": 1}, 1, [[]]) and "without" in text, (sees, how, end, text, st))
# the border comes late (a slow server): no second click, which would switch it off again
for ms in (400, 1200, 2500):
    end, text, log, st = go(WHITTLING, OGame(Bow(3), frame={1: ms}))
    check((end, GAME.spent) == ("MATCH FOUND", [["Whittling"]] * 3), (ms, end, text, GAME.spent, GAME.omen_clicks))
# ---- only the omen that a step asks for: the others are off, also those the player had switched on ----
for sees in EVERY:
    end, text, log, st = go([step("Exalted", "sinistral exaltation"), step("Exalted")], OGame(Open(), sees=sees))
    check((end, GAME.spent, st["used"]) == ("ROUTE DONE", [["Sinistral"], []], {"Exalted Orb": 2, "Omen of Sinistral Exaltation": 1}),
          ("the second orb needs no omen", sees, end, text, GAME.spent))
    end, text, log, st = go([step("Exalted", "sinistral exaltation"), step("Exalted", "dextral exaltation")], OGame(Open(), sees=sees))
    check((end, GAME.spent) == ("ROUTE DONE", [["Sinistral"], ["Dextral"]]) and not GAME.on, ("one at a time", sees, end, text, GAME.spent))
end, text, log, st = go([step("Exalted"), step("Exalted", "sinistral exaltation")], OGame(Open(), on={LEFT}))
check((end, GAME.spent) == ("ROUTE DONE", [[], ["Sinistral"]]), ("on when the run started, not wanted yet", end, text, GAME.spent))
# ---- a run that ends in the middle: nothing stays switched on, and an omen counts only when it was used ----
def when(n, what):
    """what() right after the n-th right-click on a stack of orbs."""
    seen = []
    def f():
        seen.append(1)
        if len(seen) == n:
            what()
    return f
for sees in EVERY:
    end, text, log, st = go(WHITTLING, OGame(Bow(9), sees=sees, then=a.stop_event.set))
    check((end, st["used"], GAME.used) == ("STOPPED", {}, []) and not GAME.on, ("Stop before the orb was used", sees, end, text, st, GAME.on))
    end, text, log, st = go(WHITTLING, OGame(Bow(9), sees=sees, deaf={3}))
    check((end, st["used"], st["total"]) == ("STOPPED", {"Chaos Orb": 2, "Omen of Whittling": 2}, 2) and not GAME.on, ("a missed orb", sees, end, text, st))
    check("switched on" not in text, ("nothing to warn about", text))
end, text, log, st = go(WHITTLING, OGame(Bow(9), then=when(2, lambda: (GAME.deaf_omen.update(range(1, 99)), a.stop_event.set()))))
check(end == "STOPPED" and GAME.on and "Omen of Whittling is still switched on" in text, ("the game misses that click: the player is told", text))
# Stop right after the app's own click on the omen: it knows about that click, and leaves it off
class StopAt(OGame):
    """Stop at the n-th right-click on an omen."""
    def __init__(s, *x, n=1, **k): super().__init__(*x, **k); s.n = n
    def take(s, b):
        super().take(b)
        if s.at in ORB_OF and b == "right" and s.omen_clicks == s.n:
            a.stop_event.set()
TWO = [step("Exalted", "sinistral exaltation"), step("Exalted")]
for sees in EVERY:
    for n, uses in ((1, 0), (2, 1)):
        end, text, log, st = go(TWO, StopAt(Open(), n=n, sees=sees))
        check((end, st["total"]) == ("STOPPED", uses) and not GAME.on, ("nothing stays on", sees, n, end, text, GAME.on))
    # the game misses the click that switches it off: the next orb must not use one up, and where it can't be seen the run stops and counts it
    end, text, log, st = go(TWO, OGame(Open(), sees=sees, deaf_omen={2}))
    right = {"Exalted Orb": 2, "Omen of Sinistral Exaltation": 1 if sees == "clear" else 2}
    check(st["used"] == right == {"Exalted Orb": len(GAME.used), "Omen of Sinistral Exaltation": 9 - GAME.stacks[LEFT][1]}, (sees, end, text, st, GAME.spent))
    check(end == ("ROUTE DONE" if sees == "clear" else "STOPPED") and (sees == "clear" or "Omen of Sinistral Exaltation, too" in text), (sees, end, text))
for sees in ("odd", "black", "none"):                                   # on already when the run starts, and the first step wants none
    end, text, log, st = go([step("Exalted"), step("Exalted", "sinistral exaltation")], OGame(Open(), on={LEFT}, sees=sees))
    check((end, st["used"]) == ("STOPPED", {"Exalted Orb": 1, "Omen of Sinistral Exaltation": 1}), (sees, end, text, st))
# the game misses every click that switches it off when the player pauses, and Resume comes before the app waits: it knows that it's on
game = OGame(Open(), deaf_omen={2, 3, 4}, events=[(3000, lambda: a.pause_event.set()), (7000, lambda: a.pause_event.clear())])
end, text, log, st = go([step("Exalted", "sinistral exaltation", "Up to max", 2), step("Exalted")], game)
check((end, GAME.spent) == ("ROUTE DONE", [["Sinistral"], ["Sinistral"], []]) and any("still switched on" in x for x in log), (end, text, GAME.spent, log))
# a red border that can be seen never counts as off, whatever else changes on the screen
real_changed, TL.points_changed = TL.points_changed, lambda *x: 500
end, text, log, st = go(TWO, OGame(Open(), deaf_omen={2}))
check((end, GAME.spent) == ("ROUTE DONE", [["Sinistral"], []]) and not GAME.on, (end, text, GAME.spent))
TL.points_changed = real_changed
# a hit on an orb that went without its omen says so
end, text, log, st = go(WHITTLING, OGame(Bow(1), on={WHITTLE}, sees="none"))
check(end == "MATCH FOUND" and "without your Omen of Whittling" in text, (end, text))
# with the mouse in a screen corner (the emergency stop) there are no more clicks
def corner():
    pg.click = pg.moveTo = lambda *x, **k: (_ for _ in ()).throw(FailSafeException())
CORNER = True
end, text, log, st = go(WHITTLING, OGame(Bow(9), then=when(2, corner)))
pg.moveTo, pg.click, CORNER = go_to, lambda button="left": GAME.click(button), False
check(end == "ABORTED" and "Omen of Whittling is still switched on" in text and GAME.omen_clicks == 1, (end, text, GAME.omen_clicks))
# the item was picked up and hangs on the mouse: no click on the omen with it
a.stop_event.clear()
end, text, log, st = run(route(WHITTLING), OGame(Bow(9), deaf_orb={2}), lifted=True)
check((end, st["used"]) == ("ERROR", {"Chaos Orb": 1, "Omen of Whittling": 1}) and "still switched on" in text and not GAME.wrong, (end, text, st))
# another window lies over the omen at the end of the run
real_at, m.game_at = m.game_at, lambda x, y: (x, y) != WHITTLE
end, text, log, st = go(WHITTLING, OGame(Bow(3)))
check(end == "MATCH FOUND" and "still switched on" in text and GAME.omen_clicks == 1, (end, text, GAME.omen_clicks))
m.game_at = real_at
# ---- paused: the player's own orbs don't use up the omen, and the run goes on with it ----
def resume_later(seen, wait=6000):
    """The player presses Resume some seconds after the pause; what is switched on by then goes into seen."""
    since = []
    def f():
        if a.pause_event.is_set():
            since.append(GAME.ms)
            if GAME.ms - since[0] > wait:
                seen.append(set(GAME.on)); since.clear(); a.pause_event.clear()
    return [(k * 500, f) for k in range(1, 400)]
for sees in EVERY:
    seen = []
    end, text, log, st = go(WHITTLING, OGame(Bow(4), sees=sees, then=when(2, a.pause_event.set), events=resume_later(seen)))
    check((end, GAME.spent, seen) == ("MATCH FOUND", [["Whittling"]] * 4, [set()]), (sees, end, text, GAME.spent, seen))
# the player switches the omen off in between, or uses the last ones by hand: the app notices
end, text, log, st = go(WHITTLING, OGame(Bow(9), sees="none", then=when(2, lambda: (GAME.on.clear(), GAME.show()))))
check((end, st["used"]) == ("STOPPED", {"Chaos Orb": 2, "Omen of Whittling": 1}) and "without" in text, (end, text, st))
# ---- a step done by hand: the player's turn starts with the omens off ----
seen = []
game = OGame(Open(), events=resume_later(seen))
end, text, log, st = go([step("Exalted", "sinistral exaltation"), step("Desecrate"), step("Exalted", "sinistral exaltation")], game)
check((end, GAME.spent) == ("ROUTE DONE", [["Sinistral"], ["Sinistral"]]) and seen == [set()], (end, text, GAME.spent, seen))
# ---- a tab of bases: every base gets its omen ----
class Tab(OGame):
    """Two items, one per cell."""
    def __init__(s, items, **k): super().__init__(items[0], **k); s.items = items
    def click(s, b): s.pick(); super().click(b)
    def down(s, k): s.pick(); super().down(k)
    def pick(s): s.item = s.items[1] if s.at == (SPOT[0] + 90, SPOT[1]) else s.items[0] if s.at == SPOT else s.item
for sees in EVERY:
    GAME = Tab([Open(), Open()], sees=sees)
    a.stop_event.clear(); a.pause_event.clear()
    route([step("Exalted", "sinistral exaltation")], cells=[(0, 0) + SPOT, (0, 1, SPOT[0] + 90, SPOT[1])])()
    done = [x for x in iter(lambda: a.q.get_nowait() if not a.q.empty() else None, None) if x[0] == "pl_done"][0]
    check(done[1] == "DONE" and GAME.spent == [["Sinistral"]] * 2 and not GAME.on and not GAME.wrong, (sees, done, GAME.spent))
# paused between two bases: the omens go off there, too
seen = []
GAME = Tab([Open(), Open()], events=resume_later(seen))
real_pl_one = a._pl_one
def then_pause(*x):
    got = real_pl_one(*x)
    if not seen:
        a.pause_event.set()
    return got
a._pl_one = then_pause
a.stop_event.clear(); a.pause_event.clear()
route([step("Exalted", "sinistral exaltation")], cells=[(0, 0) + SPOT, (0, 1, SPOT[0] + 90, SPOT[1])])()
del a._pl_one
check(seen[:1] == [set()] and GAME.spent == [["Sinistral"]] * 2, (seen, GAME.spent))
# ---- a dry run switches nothing and counts nothing ----
end, text, log, st = go(WHITTLING, OGame(Bow(9)), dry=True)
check((end, st["used"], st["total"], GAME.omen_clicks, GAME.lefts) == ("DRY RUN DONE", {}, 0, 0, 0), (end, text, st))
# ---- the craft log: the omen is in the line only when it was used ----
import tempfile
a.clog = m.CL.CraftLog(tempfile.mkdtemp())
a.clog.start_run("Run route")
go(WHITTLING, OGame(Bow(3)))
go(WHITTLING, OGame(Bow(3), on={WHITTLE}, sees="none"))
check([r["currency"] for r in a.clog.rolls()] == ["Chaos Orb + Omen of Whittling"] * 3 + ["Chaos Orb"], [r["currency"] for r in a.clog.rolls()])

# ---- real pictures of an omen's cell in the game (3440x1440): with the mouse on it, off, off below one that is on, away, ... ----
raw = open(os.path.join(HERE, "omen_borders.png"), "rb").read()
wide, high = struct.unpack(">II", raw[16:24])
rows = zlib.decompress(raw[raw.index(b"IDAT") + 4:raw.index(b"IEND") - 8])
def crop(k, dx=0, dy=0, half=60, grow=1.0):
    """The k-th picture as the app reads the screen, seen from a spot dx, dy off the middle, as if the screen were larger or smaller."""
    out = bytearray()
    for y in range(-half, half):
        for x in range(-half, half):
            px, py = 60 + dx + round(x / grow), 60 + dy + round(y / grow)
            i = py * (wide * 3 + 1) + 1 + (k * 120 + px) * 3
            out += bytes((rows[i + 2], rows[i + 1], rows[i], 0)) if 0 <= px < 120 and 0 <= py < 120 else b"\0\0\0\0"
    return bytes(out)
WANT = (True, False, False, True, False, True)
for k, on in enumerate(WANT):
    for dx, dy in ((0, 0), (-18, 0), (18, 0), (0, -18), (0, 18), (14, 14), (-14, -14)):
        check(TL.omen_on(crop(k, dx, dy), 120) == on, ("a position picked off the middle", k, dx, dy))
    for grow in (0.75, 1.5):                                            # 1080p and 2160p
        check(TL.omen_on(crop(k, half=110, grow=grow), 220) == on, ("another screen size", k, grow))
print(ok, "checks passed")
