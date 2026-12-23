# Chaos spam, "Keep the orb in hand": one right-click, then Shift stays down and every left-click uses an orb (a player's wish,
# 23 Dec 2026). The fake game does what the real one did that day: the orb stays on the cursor while Shift is down and is gone
# when it goes up, an item can be copied with Shift down, and a Shift+click without an orb leaves the item alone. A click
# without Shift and without an orb picks the item up. Whatever ends a run, Shift has to go up: it would stay down in Windows.
# Run: python tests/smoke_shift.py
import os, queue
__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
AX = m.AX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

W.destroy = lambda s: None                # a real window has it
a = m.App()
a.clog.enabled = False
real_sleep, a._sleep = a._sleep, lambda ms: (_ for _ in ()).throw(m._Stopped()) if a.stop_event.is_set() else None
ORB, ITEM = (10, 20), (300, 400)
class Shifty:
    """after: {click on the item: what happens right after it} for a player who does something in the middle of a run."""
    def __init__(s, stack=20, hit=99, after=None):
        s.stack, s.hit, s.after, s.at, s.keys, s.held, s.used, s.clicks = stack, hit, after or {}, (0, 0), set(), False, 0, []
        s.lifted = s.gone = s.corner = s.shifted = False
    def click(s, b):
        if s.corner:
            raise FailSafeException()
        shift = "shift" in s.keys
        s.clicks.append((b, "orb" if s.at == ORB else "item" if s.at == ITEM else s.at, shift))
        if b == "right" and s.at == ORB:
            s.held = not s.held and s.stack > 0                         # a second right-click puts it back
        elif b == "right":
            s.held = False                                              # so does one on the item
        elif b == "left" and s.at == ITEM:
            if s.held:
                s.stack -= 1; s.used += 1
                s.held = shift and s.stack > 0
            elif not shift:
                s.lifted = True
            s.after.get(sum(1 for c in s.clicks if c[0] == "left"), lambda: None)()
    def down(s, k):
        s.keys.add(k)
        s.shifted |= k == "shift"
        if k == "c" and {"ctrl", "alt"} <= s.keys:
            if s.at == ORB and s.stack > 0 and not s.gone:
                clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: {s.stack}/20\n"
            elif s.at == ITEM and not s.lifted and not s.gone:
                n = 175 if s.used >= s.hit else 80 + s.used % 9
                clip["t"] = BASE + ('{ Prefix Modifier "Merciless" (Tier: 1) }\n%d(170-179)' if n == 175 else
                                    '{ Prefix Modifier "Heavy" (Tier: 6) }\n%d(75-89)') % n + "% increased Physical Damage\n"
    def up(s, k):
        if s.corner and pg.FAILSAFE:
            raise FailSafeException()                                   # pyautogui does this before it does anything
        if k == "shift" and k in s.keys:                                # an "up" without a "down" before it does nothing
            s.held = False
        s.keys.discard(k)
pg.moveTo = lambda x, y, **k: setattr(GAME, "at", (x, y))
pg.click = lambda button="left": GAME.click(button)
pg.keyDown, pg.keyUp = lambda k: GAME.down(k), lambda k: GAME.up(k)
phys = AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1",))
def run(game, keep=True, **more):
    global GAME
    GAME = game
    while not a.q.empty():
        a.q.get_nowait()
    a.stop_event.clear(); a.pause_event.clear()
    cfg = dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=50, stall_limit=3, action_ms=1, copy_ms=0, verify_ms=0,
               need=1, dry_run=False, keep_orb=keep)
    a._run(dict(cfg, **more), [phys])
    out = []
    while not a.q.empty():
        out.append(a.q.get_nowait())
    done = next(x for x in out if x[0] == "done")
    check(not GAME.keys and not GAME.lifted and pg.FAILSAFE, ("every key is up and the item is in place", done, GAME.keys, GAME.lifted))
    check(not GAME.held, ("nothing left on the cursor", done))
    return done[2], GAME.used, [c for c in GAME.clicks if c[0] == "right"], [c for c in GAME.clicks if c[0] == "left"]

# as before without the switch: a right-click for every orb, no Shift
end, used, right, left = run(Shifty(hit=5), keep=False)
check((end, used, len(right), len(left)) == ("MATCH FOUND", 5, 5, 5) and not GAME.shifted, (end, used, GAME.clicks))
# with it: one right-click (without Shift), then only left-clicks with Shift down. It stops on the hit, not one orb later
end, used, right, left = run(Shifty(hit=5))
check((end, used, right, left) == ("MATCH FOUND", 5, [("right", "orb", False)], [("left", "item", True)] * 5), (end, used, GAME.clicks))
end, used, right, left = run(Shifty(hit=0))
check((end, used, GAME.clicks) == ("MATCH FOUND", 0, []), "the item has it already: nothing is clicked or held")
# the stack runs out: found before a click, as before
end, used, right, left = run(Shifty(stack=3))
check((end, used, len(left)) == ("OUT OF ORBS", 3, 3), (end, used, GAME.clicks))
end, used, right, left = run(Shifty(stack=3, hit=6, after={3: lambda: setattr(GAME, "stack", 9)}))
check((end, used, len(right), len(left)) == ("MATCH FOUND", 6, 2, 6), ("a new stack in its place: a right-click on it, no try wasted", end, used, GAME.clicks))
end, used, right, left = run(Shifty(stack=45, hit=44))
check((end, used, len(right)) == ("MATCH FOUND", 44, 1), ("one right-click for the whole stack", end, used, len(right)))
end, used, right, left = run(Shifty(stack=30), max_chaos=7)
check((end, used, len(left)) == ("STOPPED", 7, 7), ("the orb limit", end, used))
# the player taps Shift: the orb is gone, the next click does nothing, and the app starts over with a right-click
end, used, right, left = run(Shifty(hit=6, after={3: lambda: GAME.up("shift")}))
check((end, used, len(right)) == ("MATCH FOUND", 6, 2), ("goes on after a lost orb", end, used, GAME.clicks))
# nothing changes any more (another item under the orb's place, say): stops at the stall limit
class Stuck(Shifty):
    def click(s, b):
        s.used, before = 0, s.stack
        super().click(b)
        s.used, s.stack = 0, before
end, used, right, left = run(Stuck())
check(end == "STOPPED" and len(left) == 3 and len(right) == 3, ("stall limit: every try starts with a fresh right-click", end, GAME.clicks))
# Stop, a screen corner, a closed stash (a skill on Shift made the character walk away): Shift goes up every time
end, used, right, left = run(Shifty(after={4: a.stop_event.set}))
check((end, used) == ("STOPPED", 4), (end, used))
end, used, right, left = run(Shifty(after={4: lambda: setattr(GAME, "corner", True)}))
check((end, used) == ("ABORTED", 4), (end, used))
end, used, right, left = run(Shifty(after={2: lambda: setattr(GAME, "gone", True)}))
check((end, used) == ("ERROR", 2), (end, used))
# Pause lets go too (the player wants his mouse), and Resume starts with a right-click
seen = []
def resume(s):
    if a.pause_event.is_set() and "c" not in GAME.keys and s == 0.05:       # not the wait inside a copy: the run is paused
        seen.append((set(GAME.keys), GAME.held))
        a.pause_event.clear()
old, m.time.sleep = m.time.sleep, resume
end, used, right, left = run(Shifty(hit=6, after={3: a.pause_event.set}))
m.time.sleep = old
check((end, used, len(right)) == ("MATCH FOUND", 6, 2) and seen == [(set(), False)], ("nothing is held while paused", end, used, seen, GAME.clicks))
# a dry run presses nothing
end, used, right, left = run(Shifty(), dry_run=True)
check(end == "DRY RUN DONE" and not GAME.clicks and not GAME.shifted, (end, GAME.clicks))
# the app is closed in the middle of a run
GAME = Shifty()
a._hold_orb()
check(GAME.keys == {"shift"}, "held")
a.destroy()
check(not GAME.keys, "closing the app lets go of Shift")
a._drop_orb()
a._in_hand, a._item_at = True, (300, 400, 30, 120, 360)
a.destroy()
check(not GAME.clicks and not GAME.keys, ("closing the app clicks nothing", GAME.clicks))
# stopped in the moment Shift goes down
a.stop_event.set()
try:
    a._hold_orb()
    check(False, "a stopped run doesn't go on")
except m._Stopped:
    check(not GAME.keys, "Shift is up again")
a.stop_event.clear()

# ---- the switch ----
check(m.DEFAULTS["keep_orb"] is False, "off until the player turns it on")
started = {}
class Thread:
    def __init__(s, target=None, args=(), daemon=None): started["cfg"] = args[0]
    def start(s): pass
    def is_alive(s): return False
real, m.threading.Thread = m.threading.Thread, Thread
try:
    a.targets = [phys]
    for on in (False, True):
        a.vars["keep_orb"].set(on)
        a._launch()
        check(started["cfg"]["keep_orb"] is on, ("the run gets the switch", on, started["cfg"]))
finally:
    m.threading.Thread = real
print(ok, "checks passed")
