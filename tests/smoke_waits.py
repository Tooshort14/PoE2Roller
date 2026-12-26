# When the game misses a click, and the waits players set for it (Settings > Clicking and reading; 23 Dec 2026).
# The fake game does what the real one did that day: a right-click on a stack takes an orb in hand, or puts back the one that is
# there; a right-click on an item takes it off the mouse as well, and does nothing without one; a left-click on an item uses it;
# without an orb that click picks the item up; when Shift goes up the orb is dropped; a skill on Shift closes the stash.
# "deaf" are the left-clicks it misses (1 = the first), "slow" is how long an orb must be in hand before a click counts, "late" how
# much later it gets to a click, at the place where the mouse is by then. "lag" is how long the server takes to answer a click: the orb
# is off the mouse, the item and the stack change later ({left-click: ms}). "events" are things the player does: [(ms, function)].
# Every run goes through the page's own start, so with the waits from Settings. Run: python tests/smoke_waits.py
import json, os, queue
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
_tools = open(os.path.join(HERE, "smoke_tools.py"), encoding="utf-8").read()
exec(_tools[_tools.index("FIRE ="):_tools.index("ORBS =")])               # waystone mods and what each Chaos Orb brings
AX = m.AX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

CHAOS, TRANS, TRANS2, AUG, SCROLL, OMEN = (10, 20), (30, 20), (40, 20), (50, 20), (60, 20), (70, 20)
SPOT, BASE_AT, STONE_AT = (300, 400), (310, 410), (320, 420)              # the item of each page
def mod(affix, name, tier, line): return '{ %s Modifier "%s" (Tier: %d) }\n%s\n' % (affix, name, tier, line)
class Bow:
    """A rare bow (Chaos Orbs, a hit after `hit` of them) or a white one (Transmutation, then Augmentation brings the hit)."""
    def __init__(s, hit=5, white=False, same=()): s.hit, s.n, s.rarity, s.same = hit, 0, "Normal" if white else "Rare", same
    def take(s, orb):
        fits = {"Chaos Orb": s.rarity == "Rare", "Orb of Transmutation": s.rarity == "Normal",
                "Orb of Augmentation": s.rarity == "Magic" and s.n == 1}[orb]
        s.n += fits
        s.rarity = "Magic" if fits and orb == "Orb of Transmutation" else s.rarity
        return fits
    def text(s):
        good = mod("Prefix", "Merciless", 1, "175(170-179)% increased Physical Damage")
        speed = mod("Suffix", "of Renown", 2, "15(14-16)% increased Attack Speed")
        if s.rarity == "Rare":
            now = s.n - sum(x <= s.n for x in s.same)                   # same: the orbs (1 = the first) that bring the same roll again
            mods = good if s.n >= s.hit else mod("Prefix", "Heavy", 6, f"{75 + now % 15}(75-89)% increased Physical Damage")
        else:
            mods = ["", speed, speed + good][s.n]
        name = "Doom Song\nWarmonger Bow" if s.rarity == "Rare" else "Warmonger Bow"
        return f"Item Class: Bows\nRarity: {s.rarity}\n{name}\n--------\nItem Level: 82\n--------\n{mods}"
class Stone:
    def __init__(s, same=0): s.n, s.same = 0, same                      # same: so many Chaos Orbs bring the same mods again first
    def take(s, orb):
        s.same -= 1
        s.n += s.same < 0
        return True
    def text(s):
        return ("Item Class: Waystones\nRarity: Rare\nWaystone (Tier 15)\n--------\nWaystone Tier: 15\n--------\nItem Level: 79\n--------\n"
                + "".join(f'{{ Prefix Modifier "X" }}\n{l}\n' for l in ROLLS[s.n % len(ROLLS)]))
class Unknown:
    done = False
    def take(s, orb): s.done = orb == "Scroll of Wisdom"; return s.done
    def text(s): return "Item Class: Rings\nRarity: Magic\nSapphire Ring\n--------\n" + ("Item Level: 80\n" if s.done else "Unidentified\n")
class Game:
    def __init__(s, item, deaf=(), slow=0, stop_at=0, then=None, skill=False, deaf_right=(), late=0, deaf_orb=(), lag=None, events=()):
        s.item, s.deaf, s.slow, s.stop_at, s.then = item, set(deaf), slow, stop_at, then     # then: what happens right after a right-click
        s.lag, s.answers, s.events = lag or {}, [], sorted(events, key=lambda e: e[0])
        s.skill, s.closed, s.shifted, s.stray = skill, False, False, 0                       # skill: one on Shift. stray: clicks in the world
        s.rights, s.deaf_right = 0, set(deaf_right)                                          # right-clicks on the item, and the missed ones
        s.late, s.waiting, s.places = late, [], set()                                        # places: where it was clicked, stacks aside
        s.deaf_orb, s.takes = set(deaf_orb), 0                                               # right-clicks on a stack, and the missed ones
        s.stacks = {CHAOS: ["Chaos Orb", 20], TRANS: ["Orb of Transmutation", 20], TRANS2: ["Orb of Transmutation", 20],
                    AUG: ["Orb of Augmentation", 20], SCROLL: ["Scroll of Wisdom", 20], OMEN: ["Omen of Whittling", 20]}
        s.at, s.keys, s.hand, s.lifted, s.ms, s.since, s.lefts, s.used = (0, 0), set(), None, False, 0, 0, 0, []
        s.rests, s.held_for, s.moved, s.c_down = [], [], 0, 0
    def tick(s, ms):
        s.ms += ms
        while s.waiting and s.waiting[0][0] <= s.ms:
            s.take(s.waiting.pop(0)[1])
        while s.answers and s.answers[0][0] <= s.ms:
            s.use(s.answers.pop(0)[1])
        while s.events and s.events[0][0] <= s.ms:
            s.events.pop(0)[1]()
    def click(s, b):
        s.rests.append(s.ms - s.moved)
        s.waiting.append((s.ms + s.late, b))
        s.tick(0)
    def take(s, b):
        if s.closed:
            s.stray += 1
            return
        if s.at not in s.stacks:
            s.places.add(s.at)
        if b == "right" and s.at not in s.stacks:
            s.rights += 1
            if s.rights not in s.deaf_right and not (s.hand and s.ms - s.since < s.slow):
                s.hand = None
            return
        if b == "right":
            s.takes += 1
            if s.takes in s.deaf_orb:
                return
            s.hand, s.since = None if s.hand else s.at if s.stacks[s.at][1] else None, s.ms
            if s.then:
                s.then()
            return
        s.lefts += 1
        if s.lefts == s.stop_at:
            a.stop_event.set()
        if s.lefts in s.deaf or s.hand and s.ms - s.since < s.slow:
            return
        if not s.hand:
            s.lifted |= "shift" not in s.keys
            return
        due = max([s.ms + s.lag.get(s.lefts, 0)] + [t for t, _at in s.answers])          # the server answers one click after the other
        if due > s.ms:
            s.answers.append((due, s.hand))
        elif not s.use(s.hand):
            return                                                      # an orb that can't be used on it stays on the mouse
        if "shift" not in s.keys:
            s.hand = None
    def use(s, at):
        if s.item.take(s.stacks[at][0]):
            s.used.append(s.stacks[at][0]); s.stacks[at][1] -= 1
            return True
    def down(s, k):
        s.keys.add(k)
        if k == "shift":
            s.shifted = True
            if s.skill:
                s.closed, s.hand = True, None
        if k == "c":
            s.c_down = s.ms
            if s.closed:
                return
            if s.at in s.stacks:
                if s.stacks[s.at][1]:                                   # an empty cell copies nothing
                    clip["t"] = "Item Class: Stackable Currency\nRarity: Currency\n%s\n--------\nStack Size: %d/20\n" % tuple(s.stacks[s.at])
            elif not s.lifted:
                clip["t"] = s.item.text()
    def up(s, k):
        if k == "c" and k in s.keys:
            s.held_for.append(round(s.ms - s.c_down))
        if k == "shift" and k in s.keys:                                # an "up" without a "down" before it does nothing
            s.hand = None
        s.keys.discard(k)
def go_to(x, y, **k): GAME.at, GAME.moved = (x, y), GAME.ms
def nap(ms):
    if a.stop_event.is_set():
        raise m._Stopped()
    GAME.tick(ms)
    if a.stop_event.is_set():
        raise m._Stopped()
pg.moveTo, pg.click = go_to, lambda button="left": GAME.click(button)
pg.keyDown, pg.keyUp = lambda k: GAME.down(k), lambda k: GAME.up(k)
class Now:
    """A run in the test's own thread."""
    def __init__(s, target=None, args=(), daemon=None): s.go = lambda: target(*args)
    def start(s): s.go()
    def is_alive(s): return False
m.game_at = lambda x, y: True                           # on Windows it asks which window is really there: here it's the fake game
m.KY.copy_taken, m.KY.settings_file = lambda: False, lambda: ""          # not what this PC really has: another program with Ctrl+Alt+C, the player's own keys
m.VO.game_in_front = lambda: True                                       # nor another window in front of the game that isn't there
a = m.App()
a._sleep = nap
a._clock = lambda: GAME.ms
real_nap, real_thread = m.time.sleep, m.threading.Thread
m.time.sleep, m.threading.Thread = lambda s: GAME.tick(s * 1000), Now
phys = AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1",))
a.targets, a.ta_targets = [phys], [phys]
for k, (x, y) in dict(orb=CHAOS, item=SPOT, ta_trans=TRANS, ta_trans2=TRANS2, ta_aug=AUG, ta_item=BASE_AT, wr_chaos=CHAOS, wr_item=STONE_AT).items():
    a.vars[k + "_x"].set(x); a.vars[k + "_y"].set(y)
a.vars["ta_mode"].set("single"); a.vars["wr_mode"].set("single"); a.vars["wr_table"].set("Waystones"); a.vars["wr_use_alch"].set(False)
a.vars["wr_goal"].set("regex"); a.rxg["wr"].mode_changed(); a.rxg["wr"].set_text('"extra cold"')
def run(start, game, lifted=False, **settings):
    """start: the page's start. lifted: the game picks the item up in this one. Returns (label, detail, the run's log, the numbers the
    page shows)."""
    global GAME
    GAME = game
    for k, v in settings.items():
        a.vars[k].set(v)
    while not a.q.empty():
        a.q.get_nowait()
    start()
    out = []
    while not a.q.empty():
        out.append(a.q.get_nowait())
    done = next(x for x in out if x[0] in ("done", "ta_done", "wr_done", "pl_done"))
    shown = [x[1] for x in out if x[0] in ("used", "ta_stats", "wr_stats", "pl_stats")]
    label, detail = (done[2], done[4]) if done[0] == "done" else (done[1], done[3])
    check(game.lifted == lifted, ("the item stays where it is", label, detail))
    check(game.hand is None and not game.keys, ("nothing left on the mouse, no key down", label, detail, game.hand, game.keys))
    check(not game.stray, ("no click after the stash closed", label, detail, game.stray))
    check(len(game.places) < 2, ("only the stacks and the run's item are clicked", label, detail, game.places))
    check(a.vars["keep_orb"].get() or not game.shifted or CORNER, ("Shift is only pressed with the switch on", label, detail))
    return label, detail, [x[1] for x in out if x[0] == "log"], shown[-1] if shown else None

CORNER = False                                          # the mouse is in a screen corner: no click any more, so Shift takes the orb off
# ---- Chaos spam: the game misses one click (in 0.18.0 the retry put the orb back and picked the item up) ----
for keep in (False, True):
    for deaf in ({1}, {3}, {2, 3}, {1, 4, 5}):
        end, text, log, used = run(a._launch, Game(Bow(5), deaf), keep_orb=keep)
        check((end, len(GAME.used), used) == ("MATCH FOUND", 5, 5) and "after 5 Chaos" in text,
              ("goes on, and counts only orbs that were used", keep, deaf, end, text, GAME.used, used))
end, text, log, used = run(a._launch, Game(Bow(5)), keep_orb=False)
check(end == "MATCH FOUND" and not log, ("nothing to say when nothing was missed", log))
end, text, log, used = run(a._launch, Game(Bow(5), {2}, stop_at=4))
check((end, used, len(GAME.used)) == ("STOPPED", 3, 3), ("stopped right after the third orb was used: it counts", end, used, GAME.used))

# an orb that brings the same roll again is used all the same: it counts, for the player's maximum too, and nothing was missed
for keep in (False, True):
    end, text, log, used = run(a._launch, Game(Bow(6, same=(2, 3))), keep_orb=keep)
    check((end, used, len(GAME.used), log) == ("MATCH FOUND", 6, 6, []), (keep, end, text, used, log))
    end, text, log, used = run(a._launch, Game(Bow(99, same=range(1, 50))), max_chaos=4)
    check((end, used, len(GAME.used)) == ("STOPPED", 4, 4) and "maximum" in text, (keep, end, text, used, GAME.used))
    end, text, log, used = run(a._launch, Game(Bow(6, same=(2,)), {2, 4}), max_chaos=100)
    check((end, used, len(GAME.used)) == ("MATCH FOUND", 6, 6), ("both at once", keep, end, text, used))
a.vars["keep_orb"].set(False)
game = Game(Bow(9, same=(1,))); game.stacks[CHAOS][1] = 1
end, text, log, used = run(a._launch, game)
check((end, used) == ("OUT OF ORBS", 1), ("the last orb of the stack", end, text, used))
end, text, log, st = run(a._wr_launch, Game(Stone(same=2)))
check((end, st["chaos"], len(GAME.used), log[0][:4]) == ("DONE", 5, 5, "DONE"), (end, text, st, GAME.used, log))
# ---- the server answers late: the click counted all the same, so a hit is never rolled over and no orb is left out of the count ----
PAGES = ((a._launch, lambda: Bow(3), 3, {"keep_orb": False}), (a._launch, lambda: Bow(3), 3, {"keep_orb": True}),
         (a._ta_launch, lambda: Bow(white=True), 2, {"keep_orb": False}), (a._wr_launch, Stone, 3, {}))
for start, thing, hit, sets in PAGES:
    for wait in (1500, 2900, 3100, 3300, 3500, 4600, 5900) + (() if sets.get("keep_orb") else (3700, 3900, 4100)):          # 4.5 s at most until 0.23.0
        for nth in range(1, hit + 1):
            end, text, log, st = run(start, Game(thing(), lag={nth: wait}), **sets)
            used = st if start == a._launch else st["trans"] + st["augs"] if start == a._ta_launch else st["chaos"]
            check((end in ("MATCH FOUND", "HIT", "DONE"), len(GAME.used), used) == (True, hit, hit),
                  ("late, not missed", start.__name__, sets, wait, nth, end, text, used, GAME.used))
            check(not any("missed" in x.lower() for x in log), ("nothing was missed", log))
# a click that the game really missed takes that long now, too: not longer
for keep in (False, True):
    ms_ = [(run(a._launch, Game(Bow(5), deaf), keep_orb=keep), GAME.ms)[1] for deaf in ((), {3})]
    check(ms_[1] - ms_[0] < 8000, ("a missed click costs", keep, ms_[1] - ms_[0]))
a.vars["keep_orb"].set(False)
# once an answer came that late, the app waits longer for each roll of that run: the next one may be later still
end, text, log, used = run(a._launch, Game(Bow(3), lag={1: 3300, 3: 5000}), keep_orb=False)
check((end, used, len(GAME.used)) == ("MATCH FOUND", 3, 3) and sum("late" in x for x in log) == 1, (end, used, GAME.used, log))
end, text, log, used = run(a._launch, Game(Bow(3), lag={3: 3300}), max_chaos=3)
check((end, used) == ("MATCH FOUND", 3), ("the player's maximum holds", end, used))
end, text, log, used = run(a._launch, Game(Bow(9), lag={3: 3300}), max_chaos=3)
check((end, used, len(GAME.used)) == ("STOPPED", 3, 3) and "maximum" in text, ("and never one orb more", end, used, GAME.used))
check(a.vars["verify_ms"].get() == 1500, "the player's setting stays as it is")
a.vars["max_chaos"].set(100)
# the player presses Stop between the two clicks: the orb doesn't stay on the mouse, where the next click would use it
for start in (a._launch, a._ta_launch, a._wr_launch):
    end, text, log, st = run(start, Game(Stone() if start == a._wr_launch else Bow(white=start == a._ta_launch), then=a.stop_event.set))
    check(end == "STOPPED" and not GAME.used and "right-click its stack" in text, (start.__name__, end, text))
end, text, log, used = run(a._launch, Game(Bow(5), stop_at=2))
check(end == "STOPPED" and "right-click" not in text, ("nothing was in hand", text))
# the game missed the click, and the player stops because nothing happens: the orb is still there (run() checks the mouse)
for start in (a._launch, a._ta_launch, a._wr_launch):
    run(start, Game(Stone() if start == a._wr_launch else Bow(white=start == a._ta_launch), {1}, stop_at=1))
# the same with the mouse in a screen corner (the emergency stop): no click and no move after it, but the orb goes
def corner():
    def refuse(*x, **k):
        if pg.FAILSAFE:
            raise FailSafeException()
    pg.click = pg.moveTo = lambda *x, **k: (_ for _ in ()).throw(FailSafeException())
    pg.keyDown, pg.keyUp = lambda k: (refuse(), GAME.down(k)), lambda k: (refuse(), GAME.up(k))
CORNER = True
end, text, log, used = run(a._launch, Game(Bow(5), then=corner))
check(end == "ABORTED" and not GAME.used and pg.FAILSAFE, (end, text))
pg.moveTo, pg.click, CORNER = go_to, lambda button="left": GAME.click(button), False
pg.keyDown, pg.keyUp = lambda k: GAME.down(k), lambda k: GAME.up(k)

# ---- a skill on the Shift key: one press of it closes the stash (tried in the game, 23 Dec 2026) ----
for start in (a._launch, a._ta_launch, a._wr_launch):
    thing = lambda: Stone() if start == a._wr_launch else Bow(5, white=start == a._ta_launch)
    end, text, log, st = run(start, Game(thing(), {1}, skill=True), keep_orb=False)
    check(end in ("MATCH FOUND", "HIT", "DONE") and GAME.used, ("a missed click, and the run goes on", start.__name__, end, text))
    n = len(GAME.used)
    # the game misses the right-click that takes the orb off, too
    end, text, log, st = run(start, Game(thing(), {1}, skill=True, deaf_right={1}))
    check(end in ("MATCH FOUND", "HIT", "DONE") and len(GAME.used) == n, ("and that one", start.__name__, end, text, GAME.used))
    run(start, Game(thing(), {1}, stop_at=1, skill=True))
    # a game that gets to every click 0.1 s later: the app waits long enough for that, also around the right-click on the item
    end, text, log, st = run(start, Game(thing(), {1, 2}, late=100))
    check(end in ("MATCH FOUND", "HIT", "DONE") and len(GAME.used) == n, ("late clicks", start.__name__, end, text, GAME.used))
    for how in (dict(late=100), dict(slow=100), dict(slow=250)):
        run(start, Game(thing(), then=a.stop_event.set, **how))
    run(start, Game(thing(), then=a.stop_event.set, deaf_right={1}))
    end, text, log, st = run(start, Game(thing(), skill=True, then=a.stop_event.set))
    check(end == "STOPPED" and not GAME.used and "right-click its stack" in text, (start.__name__, end, text))
# the switch can't work then: found before the first left-click, and said
end, text, log, used = run(a._launch, Game(Bow(5), skill=True), keep_orb=True)
check((end, used, GAME.used, GAME.lefts) == ("SHIFT IN THE WAY", None, [], 0) and "Keep the orb in hand" in text
      and text.endswith("Nothing was used."), (end, text, used))
end, text, log, used = run(a._launch, Game(Bow(5)), keep_orb=True)
check((end, used) == ("MATCH FOUND", 5), ("no skill there: as before", end, text))
a.vars["keep_orb"].set(False)
# Stop, but another window lies over the item: no click on that one, and the text says what to do
real_at, m.game_at = m.game_at, lambda x, y: False
GAME = game = Game(Bow(5), then=a.stop_event.set)
while not a.q.empty():
    a.q.get_nowait()
a._launch()
done = [x for x in iter(lambda: a.q.get_nowait() if not a.q.empty() else None, None) if x[0] == "done"][0]
check(done[2] == "STOPPED" and not game.rights and not game.shifted and "right-click its stack" in done[4], (done, game.rights))
m.game_at = real_at
# the game misses the right-click on the orbs: the item is picked up, and there are no more clicks at its place
GAME = game = Game(Bow(5), deaf_orb={1})
a._launch()
done = [x for x in iter(lambda: a.q.get_nowait() if not a.q.empty() else None, None) if x[0] == "done"][0]
check(done[2] == "ERROR" and game.lifted and (game.rights, game.lefts) == (0, 1), (done, game.rights, game.lefts))
# no orb was used by that click, so it isn't counted: not on the page, not in the text (found 23 Dec 2026)
steps = [{"kind": "Chaos", "tier": "Orb", "omen": "None", "repeat": "Until a stat lands", "max": 9}]
def route():
    a._pl_run(dict(a._waits(), max_total=50, need=1, dry_run=False, pos={"Item": SPOT, "Chaos Orb": CHAOS}), steps, [phys])
for start, thing in ((a._launch, lambda: Bow(9)), (route, lambda: Bow(9)), (a._wr_launch, Stone), (a._ta_launch, lambda: Bow(white=True))):
    for nth in (1, 2):
        end, text, log, st = run(start, Game(thing(), deaf_orb={nth}), lifted=True)
        shown = st if start == a._launch else st["trans"] + st["augs"] if start == a._ta_launch else st["total"] if start == route else st["chaos"]
        check((end, shown, len(GAME.used)) == ("ERROR", nth - 1, nth - 1) and "isn't counted" in text, (start.__name__, nth, end, text, st))
        check(start != route or st["used"] == ({"Chaos Orb": 1} if nth == 2 else {}), st)
# Stop while the app takes the orb off, with the longest wait a player can set: the run ends at once
class Halt(Game):
    def take(s, b):
        super().take(b)
        if s.rights == 1 and not a.stop_event.is_set():
            s.stopped = s.ms
            a.stop_event.set()
run(a._launch, Halt(Bow(5), {1}), action_max=5000)
check(GAME.ms - GAME.stopped < 700, ("not ten seconds later", GAME.ms - GAME.stopped))
a.vars["action_max"].set(360)

# ---- F8 is also the game's screenshot key, and the game misses keys while it saves one: a run keeps F8 to itself ----
class Kept(Exception): pass
class Listener:
    def suppress_event(s): raise Kept()
class Data:
    def __init__(s, vk): s.vkCode = vk
DOWN, UP, F8, F10 = 0x100, 0x101, 0x77, 0x79
def key(msg, vk):
    """True when the key goes on to the game and the other programs."""
    try:
        a._key_filter(msg, Data(vk))
        return True
    except Kept:
        return False
a.hotkeys, running = Listener(), [False]
a._running = lambda: running[0]
a.stop_event.clear()
check(key(DOWN, F8) and key(UP, F8) and not a.stop_event.is_set(), "no run: F8 is the game's own key")
running[0] = True
check(key(DOWN, F10) and key(DOWN, 0x41) and key(UP, F10), "other keys go through")
check(not key(DOWN, F8) and a.stop_event.is_set(), "a run: the app stops, the game doesn't see the key")
running[0] = False
a.stop_event.clear()
check(not key(DOWN, F8) and not key(UP, F8) and not a.stop_event.is_set(), "nor the rest of the same press, when the run is over already")
check(key(DOWN, F8) and key(UP, F8), "the next press is the game's again")
a._running = lambda: 1 / 0
check(key(DOWN, F8), "whatever goes wrong here, the keys go on working")
del a._running

# ---- the wait after each click goes from the first number to the second ----
A = "action_ms"
end, text, log, used = run(a._launch, Game(Bow(5), slow=200))
check((end, len(GAME.used)) == ("MATCH FOUND", 5) and any("240 ms" in x and "120 ms" in x for x in log[:1]), (end, log))
check("1 of 1 at 120 ms" in log[-1] and "0 of 5 at 240 ms" in log[-1] and "first number" in log[-1], ("which wait worked", log[-1]))
check(a.vars[A].get() == 120, "the player's setting stays as it is")
end, text, log, used = run(a._launch, Game(Bow(5), slow=330))
check((end, len(GAME.used)) == ("MATCH FOUND", 5) and "360 ms" in log[1] and "0 of 5 at 360 ms" in log[-1], (end, log))
end, text, log, used = run(a._launch, Game(Bow(5), deaf=range(1, 99)))
check((end, GAME.lefts, used) == ("STOPPED", 3, 0) and "3 times in a row" in text, ("the stall limit, as before", end, text, used))
check(not any("Missed clicks" in x for x in log), ("nothing worked, so it isn't the wait: no advice on it", log))
game = Game(Bow(40), {5, 9, 14, 20}); game.stacks[CHAOS][1] = 40
end, text, log, used = run(a._launch, game, max_chaos=30)
check((end, used, len(GAME.used)) == ("STOPPED", 30, 30), (end, used, len(GAME.used)))
check("larger" in log[-1] and "360 ms" in log[-1], ("missed even at the second number", log[-1]))
end, text, log, used = run(a._launch, Game(Bow(5), slow=200), action_max=120)
check((end, GAME.lefts) == ("STOPPED", 3) and not any("240" in x for x in log), ("both numbers the same: a fixed wait", end, log))
end, text, log, used = run(a._launch, Game(Bow(5), {2}), action_ms=500, action_max=360)
check(end == "MATCH FOUND" and not any("360" in x for x in log), ("a second number below the first counts for nothing", log))
a.vars[A].set(120); a.vars["action_max"].set(360)

# ---- Transmute & Augment and the Waystone roller: a missed click is tried again on the same stack ----
for deaf in ({1}, {2}, {1, 3}, {1, 2}):
    end, text, log, st = run(a._ta_launch, Game(Bow(white=True), deaf), ta_mode="single")
    check((end, st["trans"], st["augs"]) == ("HIT", 1, 1) and GAME.used == ["Orb of Transmutation", "Orb of Augmentation"], (deaf, end, text, st, GAME.used))
    check(not any("empty" in x for x in log), ("the stack isn't empty", log))
end, text, log, st = run(a._ta_launch, Game(Bow(white=True), deaf=range(1, 99)))
check((end, GAME.lefts, st["trans"]) == ("STOPPED", 3, 0) and "missed" in text, (end, text, GAME.lefts))
for deaf in ({1}, {2, 3}):
    end, text, log, st = run(a._wr_launch, Game(Stone(), deaf))
    check((end, st["chaos"]) == ("DONE", len(GAME.used)) and COLD in GAME.item.text(), (deaf, end, text, st, GAME.used))
end, text, log, st = run(a._wr_launch, Game(Stone(), deaf=range(1, 99)))
check((end, GAME.lefts, st["chaos"]) == ("STOPPED", 3, 0), (end, text))
# several stacks: the next one is for when a stack is empty, not for missed clicks
a.vars["stash_x1"].set(300); a.vars["stash_y1"].set(400); a.vars["stash_x2"].set(1100); a.vars["stash_y2"].set(1200)
a.ta_cells["stash"] = {(0, 0)}
game = Game(Bow(white=True), {1}); game.stacks[TRANS][1] = 0
end, text, log, st = run(a._ta_launch, game, ta_mode="stash")
check((end, st["trans"], game.stacks[TRANS2][1]) == ("HIT", 1, 19) and sum("using stack 2" in x for x in log) == 1, (end, text, log, st))
end, text, log, st = run(a._ta_launch, Game(Bow(white=True), {1, 2, 3}), ta_mode="stash")
check((end, st["trans"]) == ("STOPPED", 0) and "3 times in a row" in text and not any("stack" in x for x in log), (end, text, log, st))

# ---- a planner route stops, as before, and the bench's scroll too: with nothing on the mouse ----
end, text, log, st = run(route, Game(Bow(3)))
check(end == "MATCH FOUND" and len(GAME.used) == 3, (end, text))
end, text, log, st = run(route, Game(Bow(3), {2}))
check((end, len(GAME.used), st["total"], st["used"]) == ("STOPPED", 1, 1, {"Chaos Orb": 1}) and "did not change" in text and "Settings" in text,
      (end, text, st))
end, text, log, st = run(route, Game(Bow(3), {1}))
check((end, st["total"], st["used"]) == ("STOPPED", 0, {}), ("used nothing, not 0 Chaos Orbs", end, st))
end, text, log, st = run(route, Game(Bow(3), then=a.stop_event.set))
check(end == "STOPPED" and not GAME.used, (end, text))
a.stop_event.clear()
check(not any("Waiting" in x for x in log), ("no longer wait: this run is over", log))
GAME = Game(Unknown(), {1})
hands = m._BenchHands(a, dict(a._waits(), dry_run=False, scroll=SCROLL))
try:
    hands.identify(SPOT, GAME.item.text())
    check(False, "a missed scroll stops the bench")
except m.BN.Stop:
    check(GAME.hand is None and not GAME.keys and not GAME.lifted, "nothing on the mouse")
GAME = Game(Unknown(), deaf_orb={1})
try:
    hands.identify(SPOT, GAME.item.text())
    check(False, "a missed right-click stops it, too")
except m.BN.Stop:
    check(GAME.lifted and not GAME.rights and not a._in_hand, ("no more clicks where the item was", GAME.rights))

# ---- a tablet that can't hold more mods isn't a missed click: no advice on the waits (found 23 Dec 2026) ----
class Slab(Stone):
    """A rare tablet with room for so many mods."""
    def __init__(s, room): s.room, s.mods, s.n = room, 1, 0
    def take(s, orb):
        s.n += orb == "Chaos Orb"
        if orb == "Exalted Orb" and s.mods < s.room:
            s.mods += 1
            return True
        return orb == "Chaos Orb"
    def text(s):
        return ("Item Class: Tablet\nRarity: Rare\nLegendary Rite\nIrradiated Tablet\n--------\nItem Level: 66\n--------\n"
                + "".join(mod("Prefix", "Challenger's", 1, f"{10 + s.n + k}% increased Gold found in Map") for k in range(s.mods)))
EXALT = (90, 20)
class Slabs(Game):
    def __init__(s, *x, **k): super().__init__(*x, **k); s.stacks[EXALT] = ["Exalted Orb", 20]
a.vars["wr_exalt_x"].set(EXALT[0]); a.vars["wr_exalt_y"].set(EXALT[1])
a.vars["wr_table"].set("Tablet"); a.vars["wr_goal"].set("stats"); a.rxg["wr"].mode_changed()
a.rx_sel["Tablet"] = {a.mapmods["Tablet"].fams[0]["key"]: "want"}
end, text, log, st = run(a._wr_launch, Slabs(Slab(2)), wr_use_exalt=True)
check((end, st["exalt"], GAME.used) == ("STOPPED", 1, ["Exalted Orb"]) and "2, 3 or 4 mods" in text, (end, text, st))
check(not any("Missed clicks" in x for x in log), ("the tablet is full: the waits are fine", log))
a.vars["wr_use_exalt"].set(False); a.vars["wr_table"].set("Waystones"); a.vars["wr_goal"].set("regex"); a.rxg["wr"].mode_changed()

# ---- the game on a screen left of the main one, and higher: every position is below 0 there. Until 0.23.0 Pick took them and Start said NO POSITIONS
SPOTS = {k: a.vars[k].get() for k in ("orb_x", "orb_y", "item_x", "item_y", "ta_trans_x", "ta_trans_y", "ta_trans2_x", "ta_trans2_y", "ta_aug_x", "ta_aug_y", "ta_item_x", "ta_item_y", "wr_chaos_x", "wr_chaos_y", "wr_item_x", "wr_item_y")}
LEFT = {k: x - (3000 if k.endswith("_x") else 1000) for k, x in SPOTS.items()}
def spots(now, move): pg.moveTo = move; [a.vars[k].set(x) for k, x in now.items()]
modes = {k: a.vars[k].get() for k in ("ta_mode", "wr_mode")}; [a.vars[k].set("single") for k in modes]
status_, told_ = a._set_status, []; a._set_status = lambda *x, **k: (told_.append(x), status_(*x, **k))[1]
for now, move in ((LEFT, lambda x, y, **k: go_to(x + 3000, y + 1000)), (SPOTS, go_to)):
    spots(now, move)
    for ready, start, thing, end_ in ((a._ready_check, a._launch, lambda: Bow(3), "MATCH FOUND"), (a._ta_ready_check, a._ta_launch, lambda: Bow(white=True), "HIT"), (a._wr_ready_check, a._wr_launch, Stone, "DONE")):
        check(ready(), (now is LEFT, start.__name__, told_[-1:])); end, text, log, st = run(start, Game(thing())); check(end == end_, (now is LEFT, start.__name__, end, text))
    a.vars["pl_pos"].set(json.dumps({"Chaos Orb": [now["orb_x"], now["orb_y"]], "Item": [now["item_x"], now["item_y"]]})); a.pl_steps, was_ = [{"kind": "Chaos"}], a.pl_steps
    check(a._pl_ready_check(), (now is LEFT, "the route", told_[-1:])); a.pl_steps = was_
# not picked yet is still seen, and each page names what is missing
for key, page, name in (("orb", a._ready_check, "Chaos Orb"), ("item", a._ready_check, "Item"), ("ta_trans", a._ta_ready_check, "Transmutation"), ("ta_item", a._ta_ready_check, "Base"), ("wr_chaos", a._wr_ready_check, "Chaos"), ("wr_item", a._wr_ready_check, "Item")):
    x, y = SPOTS[key + "_x"], SPOTS[key + "_y"]; a.vars[key + "_x"].set(0); a.vars[key + "_y"].set(0)
    check(not page() and told_[-1][0] == "NO POSITIONS" and f"Set the {name} position with Pick first." in told_[-1][2], (key, told_[-1])); a.vars[key + "_x"].set(x); a.vars[key + "_y"].set(y)
a.vars["wr_use_alch"].set(True); a.vars["wr_alch_x"].set(0); check(not a._wr_ready_check() and "Set the Alchemy position with Pick first, or take the tick off \"Alchemy normal ones first\"." in told_[-1][2], told_[-1]); a.vars["wr_use_alch"].set(False)
a._set_status = status_; [a.vars[k].set(x) for k, x in modes.items()]

# ---- a game in Korean: two real waystones (tests/real_korean.txt), one Chaos Orb turns the first into the second. Until 0.23.0 the first look stopped the run ("doesn't know this line")
WAYS = open(os.path.join(HERE, "real_korean.txt"), encoding="utf-8").read().split("\n=====\n")[:2]
class Korean(Stone):
    def text(s): return WAYS[s.n % 2]
goal = a.vars["wr_mode"].get(), dict(a.rx_sel); a.vars["wr_mode"].set("single"); a.vars["wr_goal"].set("stats"); a.rxg["wr"].mode_changed()
fam = lambda what: next(f["key"] for f in a.mapmods["Waystones"].fams if what in f["text"])
a.rx_sel["Waystones"] = {fam("Shocked Ground"): "want"}
end, text, log, st = run(a._wr_launch, Game(Korean()))
check((end, st["chaos"], GAME.used) == ("DONE", 1, ["Chaos Orb"]), ("picked: Shocked Ground, the second one has it", end, text, st, log[-4:]))
a.rx_sel["Waystones"] = {fam("as Extra Cold"): "want", fam("Chilled Ground"): "avoid"}
end, text, log, st = run(a._wr_launch, Game(Korean())); check((end, st["chaos"]) == ("DONE", 1), ("both deal extra cold, the first one has the no-go, too", end, text, st))
a.rx_sel["Waystones"] = {fam("Chilled Ground"): "want"}
end, text, log, st = run(a._wr_launch, Game(Korean())); check((end, st["chaos"]) == ("DONE", 0), ("the first one has it: no orb is used", end, text, st))
a.vars["wr_mode"].set(goal[0]); a.rx_sel.clear(); a.rx_sel.update(goal[1]); a.vars["wr_goal"].set("regex"); a.rxg["wr"].mode_changed()

# ---- paused: the item is looked at again before the next orb, on every page (waystones didn't; found 23 Dec 2026) ----
def by_hand(what, n):
    """After n orbs the player pauses the run, does something by hand and presses Resume."""
    did = []
    def f():
        if len(GAME.used) >= n and not did:
            did.append(GAME.ms); a.pause_event.set()
        elif did and did[-1] and GAME.ms - did[-1] > 6000:
            what(); did.append(0); a.pause_event.clear()
    return [(k * 200, f) for k in range(1, 400)]
def own_orb(): GAME.item.take("Chaos Orb")
for deaf in ((), {3}):
    end, text, log, st = run(a._wr_launch, Game(Stone(), deaf, events=by_hand(own_orb, 2)))       # the third roll is the hit
    check((end, st["chaos"], len(GAME.used), GAME.item.n) == ("DONE", 2, 2, 3), ("the player's own orb brought the hit", deaf, end, text, st, GAME.item.n))
    end, text, log, used = run(a._launch, Game(Bow(3), deaf, events=by_hand(own_orb, 2)))
    check((end, used, GAME.item.n) == ("MATCH FOUND", 2, 3), ("Chaos spam, as before", end, text, used))
class Other(Bow):
    def text(s): return super().text().replace("Item Class: Bows", "Item Class: Rings")
def swap(): GAME.item = Other(99)
for start, thing in ((a._launch, lambda: Bow(9)), (a._wr_launch, Stone), (route, lambda: Bow(9))):
    end, text, log, st = run(start, Game(thing(), events=by_hand(swap, 1)))
    check(end in ("ERROR", "SKIPPED", "WRONG ITEM") and GAME.item.n == 0, ("another item lies there now: no orb on it", start.__name__, end, text, GAME.item.n))

# ---- a dry run uses nothing, so it counts nothing ----
a.vars["dry_run"].set(True)
end, text, log, st = run(a._wr_launch, Game(Stone()))
check((end, st["chaos"], st["alch"], GAME.lefts) == ("DRY RUN DONE", 0, 0, 0) and not any("Chaos" in x and "Gave up" in x for x in log), (end, text, st, log))
end, text, log, st = run(a._ta_launch, Game(Bow(white=True)), ta_mode="single")
check((end, st["trans"], st["augs"], GAME.lefts) == ("DRY RUN DONE", 0, 0, 0), (end, text, st))
end, text, log, used = run(a._launch, Game(Bow(9)))
check((end, used, GAME.lefts) == ("DRY RUN DONE", None, 0), (end, text, used))
a.vars["dry_run"].set(False)

# ---- the craft log counts orbs that were used ----
import tempfile
log = m.CL.CraftLog(tempfile.mkdtemp())
log.start_run("Chaos spam")
b, c = Bow(9).text(), Bow(1).text()
for changed in (True, False, True):
    log.roll("Chaos spam", "Chaos Orb", b, c if changed else b, changed)
check(log.run["uses"] == 2 and [r["changed"] for r in log.rolls()] == ["1", "0", "1"], (log.run, log.rolls()))
# each page's run is logged with the page's own stats (Transmute & Augment had those of Chaos spam; found 23 Dec 2026)
a.clog, spam = m.CL.CraftLog(tempfile.mkdtemp()), (a.targets, a.ta_targets)
ring = [AX.Target(next(f for f in a.affixes.families("Rings") if f.affix == side), ("T1",)) for side in ("Prefix", "Suffix")]
a.ta_targets = ring
for k, v in dict(item_class="Bows", est_variant="Warmonger Bow", need="1", ta_item_class="Rings", ta_variant="Ruby Ring", ta_need="2").items():
    a.vars[k].set(v)
def logged(start, game):
    run(start, game)
    return tuple(a.clog.run[k] for k in ("tool", "item_class", "base", "goal", "need"))
check(logged(a._ta_launch, Game(Bow(white=True))) == ("Transmute & Augment", "Rings", "Ruby Ring", " + ".join(t.describe() for t in ring), 2),
      a.clog.run)
check(logged(a._launch, Game(Bow(5))) == ("Chaos spam", "Bows", "Warmonger Bow", phys.describe(), 1), a.clog.run)
a.targets, a.ta_targets = spam
a.vars["ta_need"].set("1"); a.vars["est_variant"].set("")

# items that had the mods before the first orb aren't crafts, for the average per finished item (a grid with finished ones in it)
a.vars["wr_mode"].set("stash"); a.wr_cells["stash"] = {(0, 0), (0, 1)}; a.vars["wr_on_hit"].set("Continue")
class Two(Game):
    """A finished waystone in the first cell, one to roll in the second."""
    def __init__(s): super().__init__(Stone()); s.done = Stone(); s.done.n = 3; s.todo = s.item
    def click(s, b): s.item = s.done if s.at == (300, 400) else s.todo; super().click(b)
    def down(s, k): s.item = s.done if s.at == (300, 400) else s.todo; super().down(k)
end, text, log, st = run(a._wr_launch, Two())
check((st["good"], st["had"], st["chaos"]) == (2, 1, 3), (end, text, st))
# one answer of the game comes late: that cell looks empty, and its text lands in the next cell. A finished waystone there was rolled over (found 25 Dec 2026 with a game that hiccups)
class Hiccup(Game):
    """Cells with finished (3) and unfinished (0) waystones. slow_: {how many copies of a waystone before: ms until the game answers that one}"""
    def __init__(s, *have, slow_=()):
        super().__init__(Stone()); s.cells = {(x, y): Stone() for _r, _c, x, y in a._wr_cells_xy()}; s.slow_, s.copies = dict(slow_), 0
        for one, n in zip(s.cells.values(), have): one.n = n
    def here(s): s.item = s.cells.get(s.at, s.item)
    def click(s, b): s.here(); super().click(b)
    def down(s, k):
        s.here(); was = clip["t"]; super().down(k)
        if k == "c" and s.at in s.cells:
            wait_, text = s.slow_.get(s.copies, 0), clip["t"]; s.copies += 1
            if wait_: clip["t"] = was; s.events.append((s.ms + wait_, lambda: clip.__setitem__("t", text))); s.events.sort(key=lambda e: e[0])
a.wr_cells["stash"] = {(0, 0), (0, 1), (0, 2), (0, 3)}
for have in ((3, 0, 3, 0), (3, 0, 3, 3), (0, 3, 0, 3)):
    for slow_ in [{}] + [{k: ms} for k in (1, 2, 3) for ms in range(360, 700, 20)] + [{1: ms, 2: 700 - ms // 2} for ms in range(360, 700, 20)]:
        GAME = Hiccup(*have, slow_=slow_); a._wr_launch(); a.q.queue.clear(); left_ = [x.n for x in GAME.cells.values()]
        check(all(n == 3 for n, was in zip(left_, have) if was == 3) and not GAME.lifted, ("a finished waystone is never rolled over", have, slow_, left_))
        check(slow_ or left_ == [3] * 4, ("a game that answers at once: all of them done", have, left_))
a.wr_cells["stash"] = {(0, 0), (0, 1)}
ended = []
real_after, a.clog.end_run = a.after, lambda label, hits=0: ended.append(hits)
a.q.put(("wr_stats", st)); a.q.put(("wr_done", "DONE", m.ACCENT, "")); a.after = lambda *x: None; a._poll()
check(ended == [1], ("one was crafted", ended))
a.pl_stats = {}; a.q.put(("pl_stats", {"hits": 3, "had": 2})); a.q.put(("pl_done", "DONE", m.ACCENT, "")); a._poll()
check(ended == [1, 1], ("a route over a tab, too", ended))
del a.clog.end_run
a.after = real_after
a.vars["wr_mode"].set("single")
# the luck card goes by the stats the run was for, also when the player picks others while it runs
a.vars["need"].set("1"); cards = []; a._luck_show = cards.append
tries = lambda mean: {"mean": mean, "median": mean, "p90": mean * 2, "floor": None, "hits": 100, "capped": 0, "runs": [mean / 2] * 50 + [mean * 2] * 50,
                      "cut": [], "own": False}
a._est_res, a.vars["item_class"], other = tries(80), type(a.vars["item_class"])(value="Bows"), AX.Target(phys.family, ("T1", "T2"))
def pick_another(): a.targets, a._est_res = [other], tries(4000)
for change in (False, True):
    a.targets, a._est_res = [phys], tries(80)
    end, text, log, used = run(a._launch, Game(Bow(5), events=[(4000, pick_another)] if change else ()))
    a._luck_after_chaos(used, end)
    check("Average: 80 " in cards[-1]["sub"] and cards[-1]["share"] == (1.0, 0.0), ("the run's own goal", change, cards[-1]))
a.targets, a._est_res = [phys], None                    # not worked out yet at the start: the result for the same stats counts
end, text, log, used = run(a._launch, Game(Bow(5), events=[(4000, lambda: setattr(a, "_est_res", tries(80)))]))
a._luck_after_chaos(used, end)
check("Average: 80 " in cards[-1]["sub"], cards[-1])
run(a._launch, Game(Bow(5), events=[(4000, pick_another)]))
a._chaos_tier("Greater"); a._luck_after_chaos(5, "MATCH FOUND")
check(cards[-1]["share"] is None and "Average" not in cards[-1]["sub"], ("another orb and other stats: unknown, no guess", cards[-1]))
a.vars["est_chaos_tier"].set("Orb"); a.targets = [phys]
a._est_res = tries(80)                                  # the player looks at Perfect Chaos Orbs meanwhile, the run goes on with normal ones
def pick_perfect(): a.vars["est_chaos_tier"].set("Perfect"); a._est_res = tries(5)
end, text, log, used = run(a._launch, Game(Bow(5), events=[(4000, pick_perfect)]))
a._luck_after_chaos(used, end)
check("Average: 80 " in cards[-1]["sub"], ("the orb the run used", cards[-1]))
a.vars["est_chaos_tier"].set("Orb"); a._est_res = tries(80)
run(a._launch, Game(Bow(5)))
a._chaos_tier("Greater"); a._est_res = tries(30); a._luck_after_chaos(5, "MATCH FOUND")
check("Average: 30 " in cards[-1]["sub"], ("the stack held Greater ones: the average for those", cards[-1]))
a.vars["est_chaos_tier"].set("Orb")

# ---- the player's own waits ----
D = m.DEFAULTS
check((D["aim_ms"], D[A], D["action_max"], D["hold_ms"], D["copy_ms"], D["verify_ms"]) == (30, 120, 360, 50, 150, 1500), "the normal ones")
check(a._waits() == {k: D[k] for k in ("aim_ms", A, "action_max", "hold_ms", "copy_ms", "verify_ms")}, a._waits())
end, text, log, used = run(a._launch, Game(Bow(5)))
check(set(GAME.rests) == {30} and set(GAME.held_for) == {50}, ("as before", GAME.rests, set(GAME.held_for)))
end, text, log, used = run(a._launch, Game(Bow(5)), aim_ms=90, hold_ms=200)
check(end == "MATCH FOUND" and set(GAME.rests) == {90} and set(GAME.held_for) == {200}, (GAME.rests, GAME.held_for))
end, text, log, used = run(a._launch, Game(Bow(5), {2}), aim_ms=90, hold_ms=200)
check(end == "MATCH FOUND" and GAME.rights and set(GAME.rests) == {90}, ("the right-click on the item, too", GAME.rests))
run(a._ta_launch, Game(Bow(white=True)), ta_mode="single")
check(set(GAME.rests) == {90} and set(GAME.held_for) == {200}, ("Transmute & Augment too", GAME.rests, GAME.held_for))
run(a._wr_launch, Game(Stone()))
check(set(GAME.rests) == {90} and set(GAME.held_for) == {200}, ("waystones too", GAME.rests, GAME.held_for))
GAME = Game(Bow()); GAME.at = SPOT
a.check_hovered()
check(GAME.held_for == [200], ("F6 too", GAME.held_for))
GAME = Game(Bow()); a._ctrl_click(*SPOT, dict(a._waits(), dry_run=False))
check(GAME.rests == [290] and not GAME.keys, ("Ctrl+click: the wait before the click, and Ctrl as long as the copy keys", GAME.rests))
# the log advises a number for the first box, so that one takes what the second one does
check(m.WAITS[A][1] == m.WAITS["action_max"][1], m.WAITS)
# numbers no run can use
for k, v, want in (("aim_ms", -5, 10), (A, 0, 10), ("hold_ms", -1, 10), ("verify_ms", 10 ** 9, 5000), ("copy_ms", "", 150)):
    old = a.vars[k].get(); a.vars[k].set(v)
    check(a._waits()[k] == want, (k, v, a._waits()[k])); a.vars[k].set(old)
a._normal_waits()
check(a._waits() == {k: D[k] for k in a._waits()}, "back to the normal ones")
# settings from before: the second number is three times the player's own wait
def saved(**data):
    with open(m.CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f)
    b = m.App()
    return b.vars[A].get(), b.vars["action_max"].get()
check(saved(action_ms=300) == (300, 900), "a slower PC keeps room to go up")
check(saved(action_ms=120) == (120, 360) and saved(action_ms=60) == (60, 360), "the normal one is enough")
check(saved(action_ms=2000) == (2000, 5000), "never more than the box takes")
check(saved(action_ms=3000) == (3000, 5000), "a number the log can advise")
check(saved(action_ms=300, action_max=300) == (300, 300), "chosen by the player: kept")

# ---- Alt+Tab in the middle of a run: until 0.23.0 the app went on clicking and pressing keys in the other program. Now it stops before the next click, key or copy, and says why
class Away(Game):
    """Another program is in front from `at` ms on: what it gets is counted. back: ms until the game is in front again."""
    at_, back, clicks, typed = 0, 10 ** 9, 0, []
    def away(s): return s.at_ <= s.ms < s.at_ + s.back
    def click(s, b):
        if s.away(): s.clicks += 1
        else: super().click(b)
    def down(s, k):
        if s.away(): s.typed = s.typed + [k]
        super().down(k) if not s.away() else s.keys.add(k)
win_, there_, own_ = m.IS_WIN, m.VO.game_there, m.VO.own_in_front; OWN = [False]
m.IS_WIN, m.VO.game_in_front, m.VO.game_there, m.VO.own_in_front = True, lambda: not (hasattr(GAME, "away") and GAME.away()), lambda: True, lambda: OWN[0]
a.vars["ta_mode"].set("single"); a.vars["wr_mode"].set("single")
def scan(): a._sc_run(dict(a._waits(), dry_run=False, **a._sc_rules()), [(0, i, 300 + 70 * i, 400) for i in range(6)])
def go_away(start, item, at, keep=False, back=10 ** 9):
    global GAME
    GAME = Away(item()); GAME.at_, GAME.back = at, back; a.vars["keep_orb"].set(keep); a.vars["max_chaos"].set(100); a.q.queue.clear(); a.stop_event.clear(); start()
    done = [x for x in list(a.q.queue) if x[0] in ("done", "ta_done", "wr_done", "pl_done", "sc_done")][-1]; a.q.queue.clear()
    return done[2:5:2] if done[0] == "done" else (done[1], done[3])
steps = [{"kind": "Chaos", "tier": "Orb", "omen": "None", "repeat": "Until a stat lands", "max": 30}]
for name, start, item, keep in (("Chaos spam", a._launch, lambda: Bow(99), False), ("the orb kept in hand", a._launch, lambda: Bow(99), True), ("Transmute & Augment", a._ta_launch, lambda: Bow(white=True), False),
                                ("Waystone roller", a._wr_launch, lambda: Stone(same=99), False), ("a route", route, lambda: Bow(99), False), ("Stash scanner", scan, lambda: Bow(99), False)):
    for at in range(400, 1500 if name in ("Transmute & Augment", "Stash scanner") else 3000, 30):
        end, text = go_away(start, item, at, keep)
        check(not GAME.clicks and not GAME.typed, ("nothing for the other program", name, at, end, text, GAME.clicks, GAME.typed))
        if end in ("MISS", "HIT", "SCAN DONE") and GAME.ms < at + 400: continue                              # it had nothing left to click or copy
        check(end == "STOPPED" and "nother window" in text and not GAME.keys, ("and it says why", name, at, end, text, GAME.keys))
        check(GAME.hand is None or "hangs on your mouse" in text, ("an orb that is still in hand there", name, at, text))
end, text = go_away(a._launch, lambda: Bow(3), 0, back=1200); check(end == "MATCH FOUND", ("the game may need a moment to come to the front at the start", end, text))
end, text = go_away(a._launch, lambda: Bow(3), 0); check(end == "STOPPED" and not GAME.typed and not GAME.used, ("it never came", end, text))
OWN[0] = True; end, text = go_away(a._launch, lambda: Bow(3), 900, back=100); check(end != "STOPPED" or "nother window" not in text, ("the app's own window, to press Pause or Stop there: as before", end, text)); OWN[0] = False
m.VO.game_there = lambda: False; end, text = go_away(a._launch, lambda: Bow(3), 900, back=100); check("nother window" not in text, ("a game whose window has another name: as before", end, text))
m.IS_WIN, m.VO.game_in_front, m.VO.game_there, m.VO.own_in_front = win_, lambda: True, there_, own_; a.vars["keep_orb"].set(False)

# ---- a chat key and the stash search key: the game can hang for a moment and paste later. Then it pasted what was in the clipboard before, and sent it as a message (until 0.23.0)
class Chat:
    """The game does the keys once it is back, in their order, and pastes what the clipboard holds then."""
    def __init__(s, hang): s.now, s.back, s.board, s.keys = 0.0, hang, [(0.0, "a password")], []
    def tick(s, ms): s.now += ms / 1000
    def sent(s):
        text, out = "", []
        for t, k in s.keys:
            if k == ("ctrl", "v"): text = [x for at, x in s.board if at <= max(t, s.back)][-1]
            if k == ("enter",) and text: out.append(text); text = ""
        return out
old_ = getattr(pg, "press", None), getattr(pg, "hotkey", None), pc.copy, pc.paste, a._game_focus, a.rx_saved_text; a._game_focus = lambda: True; a.rx_saved_text = lambda name: '"life"'
pg.press, pg.hotkey = lambda k: GAME.keys.append((GAME.now, (k,))), lambda *k: GAME.keys.append((GAME.now, k))
pc.copy, pc.paste = lambda t: GAME.board.append((GAME.now, t)), lambda: GAME.board[-1][1]
for hang in (0, .3, .5, 1, 2):
    for action, text in (("hideout", "/hideout"), ("search", '"life"')):
        GAME = Chat(hang); a._chat_action(action, from_game=True)
        check(GAME.sent() == [text], ("never what was in the clipboard before", action, hang, GAME.sent()))
        check(GAME.board[-1][1] == "a password", ("and the player has it back", action, hang, GAME.board))
GAME = Chat(0); tick_ = GAME.tick; GAME.tick = lambda ms: (tick_(ms), GAME.now > 1 and GAME.board[-1][1] == "/hideout" and pc.copy("something new"))
a._chat_action("hideout", from_game=True); check(GAME.board[-1][1] == "something new", ("what he copied meanwhile stays", GAME.board))
del GAME.tick
class Later:
    """The clipboard is given back by a thread of its own: a second key can come before that."""
    todo = []
    def __init__(s, target=None, args=(), daemon=None): s.go = lambda: target(*args)
    def start(s): Later.todo.append(s.go)
m.threading.Thread = Later; GAME = Chat(0); a._chat_action("hideout", from_game=True); a._chat_action("search", from_game=True)
first, second = Later.todo; real_sleep_ = m.time.sleep; busy_ = []
def nested(s):                                          # the second key is pressed while the first one still waits
    real_sleep_(s)
    if not busy_ and GAME.board[-1][1] == "/hideout" and s >= .5: busy_.append(1); second()
m.time.sleep = nested; first(); m.time.sleep = real_sleep_
check(GAME.sent() == ["/hideout", '"life"'] and GAME.board[-1][1] == "a password", ("two keys in a row: his own text comes back, not the first command", GAME.sent(), GAME.board))
m.threading.Thread = Now
# pressed in another program: nothing is typed there
win_ = m.IS_WIN; m.IS_WIN, m.VO.game_in_front, m.VO.game_there = True, lambda: False, lambda: True
for action in ("hideout", "search"):
    GAME = Chat(0); a._chat_action(action, from_game=True); check(not GAME.keys and len(GAME.board) == 1, ("another window is in front", action, GAME.keys))
m.VO.game_there = lambda: False; GAME = Chat(0); a._chat_action("hideout", from_game=True); check(GAME.sent() == ["/hideout"], "a game whose window has another name: as before")
m.IS_WIN, m.VO.game_in_front, m.VO.game_there = win_, lambda: True, there_
for title, kind, yes in (("Path of Exile 2", "POEWindowClass", True), ("Path of Exile 2 KAKAO", "POEWindowClass", True), ("Path of Exile 2", "TkTopLevel", True), ("Path of Exile 2", "CabinetWClass", False), ("Trade - Path of Exile", "Chrome_WidgetWin_1", False),
                          ("Path of Exile 2 on Steam - Google Chrome", "Chrome_WidgetWin_1", False), ("Path of Exile 2 Wiki \u2014 Mozilla Firefox", "MozillaWindowClass", False), ("Path of Exile 2 notes.txt - Notepad", "Notepad", False), ("", "", False)):
    check(m.VO.is_game(title, kind) is yes, ("the game's own window", title, kind))
pg.press, pg.hotkey, pc.copy, pc.paste, a._game_focus, a.rx_saved_text = old_
m.time.sleep, m.threading.Thread = real_nap, real_thread
print(ok, "checks passed")
