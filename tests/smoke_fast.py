# Fast mode of Chaos spam (24 Dec 2026): the game's own stash search says whether an orb hit. A fake game draws what the real one drew that
# night in the owner's game: a gold line around the item while the search matches, a box with the item's text that blinks when a new roll
# comes, a glow after every orb. tests/fast_line.z is the real line, filmed after four orbs (two grey, two lit).
# Run: python tests/smoke_fast.py
import os, queue, random, re, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "smoke_chaos.py")
exec(open(__file__).read().split("a=m.App()")[0])
import poe2_fast as FM
AX, RX = m.AX, m.RX
ok = 0
def check(c, msg):
    global ok
    if not c:
        print("FAIL", msg); raise SystemExit(1)
    ok += 1

# ---------------------------------------------------------------- the real line, filmed in the game
film = zlib.decompress(open(os.path.join(HERE, "fast_line.z"), "rb").read())
n, looks = struct.unpack("<HH", film[:4]); at = 4; shots = []
for k in range(2 * looks):
    orb, ms = struct.unpack("<HH", film[at:at + 4]); shots.append((k >= looks, orb, ms, film[at + 4:at + 4 + 3 * n])); at += 4 + 3 * n
bgrx = lambda rgb: b"".join(bytes((rgb[i + 2], rgb[i + 1], rgb[i], 0)) for i in range(0, len(rgb), 3))
grey0, lit0 = bgrx(shots[0][3]), bgrx(shots[looks][3])
line = FM.Line([4 * i for i in range(n)], lit0, grey0)
check(all(line.read(bgrx(s)) == ("lit" if is_lit else "grey") for is_lit, _o, _ms, s in shots), "every one of the 168 looks is read right, also through the glow")
# with an orb in hand the edge of an item pulses, also without a match: red 83 to 153 of 255 in the owner's game (the light: 200 and more)
for red in (83, 110, 138, 153):
    check(line.read(bytes((red - 10, red - 8, red, 0)) * n) == "grey", ("the pulse isn't the light", red))
check(line.read(bytes((115, 175, 204, 0)) * n) == "lit", "a light that is a little darker")
half = bgrx(shots[0][3])[:4 * (n // 2)] + bgrx(shots[looks][3])[4 * (n // 2):]
check(line.read(half) == "" and line.read(bytes(4 * n)) in ("", "grey"), "half and half: not sure")

# ---------------------------------------------------------------- finding the line: the smallest closed frame around the spot
def paint(w, h, frames=(), dots=()):
    b = bytearray(b"\x10\x20\x10\x00" * (w * h))
    for x1, y1, x2, y2, col in frames:
        for x in range(x1, x2 + 1):
            for y in (y1, y2): b[(y * w + x) * 4:(y * w + x) * 4 + 3] = col
        for y in range(y1, y2 + 1):
            for x in (x1, x2): b[(y * w + x) * 4:(y * w + x) * 4 + 3] = col
    for x, y in dots: b[(y * w + x) * 4:(y * w + x) * 4 + 3] = b"\xff\xff\xff"
    return bytes(b)
GOLD = bytes((115, 175, 224)); W_, H_ = 400, 420
near = [(5 + 60 * i, 5 + 60 * j, 55 + 60 * i, 55 + 60 * j, GOLD) for i in range(6) for j in range(6)
        if not (55 + 60 * i > 110 and 5 + 60 * i < 235 and 55 + 60 * j > 80 and 5 + 60 * j < 315)]             # the cells beside it
staff = [(150, y) for y in range(100, 280)]                                      # bright art that greys out, too: a straight staff
mine = (120, 90, 227, 305, GOLD)
got = FM.frame_around(paint(W_, H_, near + [mine], staff), paint(W_, H_), W_, H_, 170, 250)
check(got == (120, 90, 227, 305), got)
check(FM.frame_around(paint(W_, H_, near), paint(W_, H_), W_, H_, 30, 30) == (5, 5, 55, 55), "a small cell between others")
check(FM.frame_around(paint(W_, H_, near), paint(W_, H_), W_, H_, 390, 410) is None and FM.frame_around(paint(W_, H_), paint(W_, H_), W_, H_, 100, 100) is None, "no line there: an item in the inventory")
holes = bytearray(paint(W_, H_, [mine]));
for y in range(200, 215): holes[(y * W_ + 227) * 4:(y * W_ + 227) * 4 + 4] = b"\x10\x20\x10\x00"
check(FM.frame_around(bytes(holes), paint(W_, H_), W_, H_, 170, 250) == (120, 90, 227, 305), "something lies over a bit of it")

# ---------------------------------------------------------------- what goes into the search box
T = FM.stat_search
check(T([{"Virile"}], set(), 1) == ('"r .(virile)."', ""), T([{"Virile"}], set(), 1))
check(T([{"Virile", "Fecund"}, {"of Magma"}], set(), 1)[0] == '"r .(fecund|virile|of magma)."', T([{"Virile", "Fecund"}, {"of Magma"}], set(), 1))
check(T([{"Virile"}, {"of Magma"}], set(), 2)[0] == '"r .(virile)." "r .(of magma)."', "all of them: both parts have to match")
check(T([{"Virile"}, {"of Magma"}, {"Rapid"}], {1}, 2)[0] == '"r .(virile|rapid)."', "two of three with one on it: it can't be done without another one")
check(T([{"Virile"}, {"of Magma"}, {"Rapid"}], set(), 2)[0] == '"r .(virile|of magma|rapid)."', "two of three")
check(T([set()], set(), 1)[0] == "" and T([{"x" * 40 + str(i)} for i in range(9)], set(), 1)[0] == "", "no name, or too long for the box: no Fast mode")
check(FM.own_search('Rarity: Rare\n{ Prefix Modifier "Merciless" (Tier: 1) }\n175') == '"r .(merciless)."', "a mod the item has now")
check(FM.own_search('{ Präfix-Modifikator "Gnadenlos" (Rang: 1) }\n175', plain=True) == '"gnadenlos"' and FM.own_search("nothing") == "", "in any language")

# ---- every stat the picker offers: an item that has it always lights up, or the run would roll over it
a = m.App(); a.clog.enabled = False; a._save_config = lambda *x, **k: None
seen = 0
for cls, fams in a.affixes.classes.items():
    for fam in fams.values():
        for tiers in (("T1",), ("T1", "T2")):
            t = AX.Target(fam, tiers); names = fam.names(tiers)
            text, why = T([names], set(), 1)
            if not text:
                continue
            s = RX.Search(text)
            for r in fam.rows(tiers):
                lines = r["Mod"].replace(" / ", "\n")
                item = f'Item Class: {cls}\nRarity: Rare\nDoom Loop\nBase\n--------\nItem Level: 82\n--------\n{{ {fam.affix} Modifier "{r["Affix name"]}" (Tier: 1) — Life }}\n{lines}\n'
                check(s.matches(item), (cls, fam.family, r["Affix name"], text)); seen += 1
check(seen > 2000, seen)

# ---------------------------------------------------------------- a fake game with a screen
SW, SH = 1500, 700                                                                # its window
ORB, ITEM, CELL = (60, 300), (220, 330), (190, 240, 260, 380)
real_sleep = m.time.sleep
class Clock:
    now = 1000.0
def nap(s): Clock.now += s; GAME.tick()
class Screen:
    """Chaos spam with a screen: the search box, the light, the item's box, the glow. lag: orb number -> seconds until its roll shows. hits: at which orbs
    the wanted mod is there. deaf: clicks the game misses. blink: does the box vanish for a moment when a roll comes?"""
    def __init__(s, hits=(12,), stack=40, lag=None, deaf=(), blink=True, inventory=False, same=(), at=None, blind=False, short=False, taken=False):
        s.taken = taken; s.alts = 0; s.hits, s.stack, s.lag, s.deaf, s.blink, s.inventory, s.same, s.blind, s.short = set(hits), stack, lag or {}, set(deaf), blink, inventory, set(same), blind, short
        s.at, s.keys, s.held, s.used, s.lefts, s.shown, s.wait = (0, 0), set(), False, 0, 0, 0, []
        s.search, s.box, s.focus, s.gone_until, s.glow_until, s.lifted, s.events = "", "", False, 0, 0, False, at or {}
        s.rolled_over = 0; s.times = []; s.searches = []; s.copies = 0; s.front = True
        s.closed = s.chat = False; s.after_stop = []                             # closed: the stash is. chat: an Enter without the search box opens it
        s.together = True                                                        # the number on the stack changes with the item (as in PoE1 3.30.0f), not at the click
    def text(s, k=None):
        k = s.shown if k is None else k
        k = k - 1 if k in s.same else k
        hit = k in s.hits
        n = 175 if hit else 80 + (k * 7) % 9
        return ("Item Class: Bows\nRarity: Rare\nDoom Song\nWarmonger Bow\n--------\nItem Level: 82\n--------\n" +
                ('{ Prefix Modifier "Merciless" (Tier: 1) }\n%d(170-179)' if hit else '{ Prefix Modifier "Heavy" (Tier: 6) }\n%d(75-89)') % n +
                "% increased Physical Damage\n" + '{ Suffix Modifier "of Skill" (Tier: 7) }\n%d(5-7)%% increased Attack Speed\n' % (5 + k % 3))
    def tick(s):
        for t, k in list(s.wait):
            if Clock.now >= t:
                s.wait.remove((t, k)); s.shown = k
                s.gone_until = Clock.now + .016 if s.blink else 0; s.glow_until = Clock.now + .42
    def click(s, b):
        s.tick()
        if b == "right":
            s.held = s.at == ORB and s.stack > 0 and not s.held
            return
        s.lefts += 1; s.times.append(Clock.now)
        s.events.get(s.lefts, lambda: None)()
        if s.at != ITEM: return
        if s.held and s.lefts not in s.deaf:
            if s.shown in s.hits or any(k in s.hits for _t, k in s.wait): s.rolled_over += 1
            s.stack -= 1; s.used += 1; s.held = "shift" in s.keys and s.stack > 0
            s.wait.append((Clock.now + s.lag.get(s.used, .1), s.used))
        elif not s.held and "shift" not in s.keys:
            s.lifted = True
    def down(s, k):
        s.tick(); s.keys.add(k)
        if s.closed: return
        if "ctrl" in s.keys and k == "f": s.focus = True
        if k == "c" and {"ctrl", "alt"} <= s.keys: s.alts += 1
        if k == "c" and "ctrl" in s.keys and not (s.taken and "alt" in s.keys):         # taken: another program has Ctrl+Alt+C, the game never gets it
            s.copies += 1
            n = s.stack + len(s.wait) * s.together
            if s.at == ORB and n > 0: clip["t"] = f"Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: {n}/20\n"
            elif s.at == ITEM and not s.lifted: clip["t"] = s.text()
    def up(s, k):
        if k == "shift": s.held = False
        s.keys.discard(k)
    def hot(s, *ks):
        s.tick()
        if a.stop_event.is_set(): s.after_stop.append(ks)
        if ks == ("ctrl", "f"): s.focus = not s.closed
        elif ks == ("ctrl", "v") and s.focus: s.search = clip["t"]; s.searches.append(s.search)
    def press(s, k):
        if a.stop_event.is_set(): s.after_stop.append(k)
        if k == "enter": s.chat |= not s.focus; s.focus = False
        if k == "delete" and s.focus: s.search = ""
    def lit(s):
        return bool(s.search) and not s.inventory and RX.Search(s.search).matches(s.text())
    def grab(s, box):
        """The screen as the game draws it. One look takes one refresh."""
        nap(.0167)
        l, t, r, b = box; w = r - l
        if s.blind: return bytes((r - l) * (b - t) * 4)
        rows = [bytearray(b"\x10\x20\x10\x00" * w) for _ in range(b - t)]
        def put(x, y, col):
            if l <= x < r and t <= y < b: rows[y - t][(x - l) * 4:(x - l) * 4 + 3] = col
        x1, y1, x2, y2 = CELL
        glow = Clock.now < s.glow_until
        red = 83 + int(70 * abs((Clock.now / .65) % 2 - 1)) if s.held else 90 if glow else 15        # it pulses while an orb is in hand
        col = GOLD if s.lit() else bytes((red // 2, max(33, red - 8), red))
        for x in range(x1, x2 + 1): put(x, y1, col); put(x, y2, col)
        for y in range(y1, y2 + 1): put(x1, y, col); put(x2, y, col)
        if s.at == ITEM and not s.lifted and Clock.now >= s.gone_until:          # the item's box: a line of "letters" for each line of the text
            X = 300 if s.held else 40; rnd = random.Random
            for i, ln in enumerate(s.text().splitlines()):
                q = rnd(ln); y0 = 20 + 24 * i
                for _ in range(60):
                    x, y = X + q.randrange(330), y0 + q.randrange(14)
                    put(x, y, b"\xff\xb0\xb0"); put(x + 1, y, b"\xff\xb0\xb0")
        rnd = random.Random(int(Clock.now * 60))                                 # a torch in the game world
        for _ in range(12): put(1200 + rnd.randrange(60), 200 + rnd.randrange(60), b"\x40\xc0\xff")
        return b"".join(bytes(x) for x in rows)
pg.moveTo = lambda x, y, **k: setattr(GAME, "at", (x, y))
pg.position = lambda: GAME.at
pg.click = lambda button="left": GAME.click(button)
pg.keyDown, pg.keyUp, pg.hotkey, pg.press = lambda k: GAME.down(k), lambda k: GAME.up(k), lambda *k: GAME.hot(*k), lambda k: GAME.press(k)
W.destroy = lambda s: None
def sleep_(ms):
    if a.stop_event.is_set(): raise m._Stopped()
    nap(ms / 1000)
a._sleep = sleep_
a._clock = lambda: Clock.now * 1000
phys = AX.Target(a.affixes.family("Bows", "Prefix", "LocalPhysicalDamagePercent"), ("T1",))
m.FM.screen, m.game_rect, m.IS_WIN = (lambda: (lambda box: GAME.grab(box))), (lambda: (0, 0, SW, SH)), True
old_time, old_sleep = m.time.time, m.time.sleep
def run(game, fast=True, targets=None, need=1, **more):
    global GAME
    GAME = game
    while not a.q.empty(): a.q.get_nowait()
    a.stop_event.clear(); a.pause_event.clear()
    cfg = dict(orb_x=ORB[0], orb_y=ORB[1], item_x=ITEM[0], item_y=ITEM[1], max_chaos=60, stall_limit=3, action_ms=1, copy_ms=0, verify_ms=1500, aim_ms=1,
               need=need, dry_run=False, keep_orb=True, fast=fast)
    cfg.update(more)
    m.time.time, m.time.sleep, m.time.perf_counter = (lambda: Clock.now), nap, (lambda: Clock.now)
    try:
        a._run(cfg, targets or [phys])
    finally:
        m.time.time, m.time.sleep = old_time, old_sleep
    out = []
    while not a.q.empty(): out.append(a.q.get_nowait())
    done = next(x for x in out if x[0] == "done")
    run.log, run.text, run.counts = [x[1] for x in out if x[0] == "log"], done[4], [x[1] for x in out if x[0] == "used"]
    check(not GAME.keys and not GAME.lifted and not GAME.held, ("no key down, nothing on the mouse, the item is in place", done, GAME.keys, GAME.lifted))
    check(not GAME.rolled_over, ("never an orb on an item that hit", done, GAME.used))
    check(not GAME.after_stop and not GAME.chat, ("nothing is typed after Stop, and the chat stays closed", done, GAME.after_stop, GAME.chat))
    return done[2], done[1], GAME.used

slow = run(Screen(hits=(30,)), fast=False); slow_copies = GAME.copies
check(slow == ("MATCH FOUND", 30, 30) and not GAME.searches, slow)
t0 = Clock.now; end = run(Screen(hits=(30,))); took = Clock.now - t0
check(end == ("MATCH FOUND", 30, 30), (end, run.log, run.text))
check(GAME.copies < slow_copies / 3, ("it hardly copies", GAME.copies, slow_copies))
check(GAME.searches[0] == '"r .(heavy)."' and GAME.searches[-1] == '"r .(merciless)."', GAME.searches)
check(any("Fast mode is on" in l for l in run.log) and run.counts[-1] == 30, run.log)
t0 = Clock.now; run(Screen(hits=(24,))); one = Clock.now - t0; t0 = Clock.now; run(Screen(hits=(4,))); check((one - (Clock.now - t0)) / 20 < .16, ("seconds an orb", (one - (Clock.now - t0)) / 20))
for hit in (1, 2, 3, 26, 27):                                                     # the first orbs, and around the look it takes every 25 orbs
    check(run(Screen(hits=(hit,))) == ("MATCH FOUND", hit, hit), (hit, run.log))
check(run(Screen(hits=(0,)))[0:2] == ("MATCH FOUND", 0) and not GAME.searches, "it had it already: not even a search")
# the box doesn't blink where the screen refreshes slowly: the changed text tells
check(run(Screen(hits=(22,), blink=False)) == ("MATCH FOUND", 22, 22), (run.text, run.log))
# the same roll again, without a blink: nothing changes on the screen. It looks at the item and the stack, as always
check(run(Screen(hits=(20,), blink=False, same=(7, 13))) == ("MATCH FOUND", 20, 20), (run.text, run.log))
check(run(Screen(hits=(20,), same=(7, 13))) == ("MATCH FOUND", 20, 20), (run.text, run.log))
# slow answers and missed clicks
for lag in (.4, 1.2, 1.7, 2.5):
    check(run(Screen(hits=(9,), lag={9: lag})) == ("MATCH FOUND", 9, 9), ("the hit comes late", lag, run.text, run.log))
    check(run(Screen(hits=(9,), lag={6: lag})) == ("MATCH FOUND", 9, 9), ("another roll comes late", lag, run.text, run.log))
check(run(Screen(hits=(9,), deaf=(4, 7))) == ("MATCH FOUND", 9, 9), ("missed clicks", run.text, run.log))
# four slow answers, or the same roll again now and then, are no reason to go the slow way for the rest of the run (until 0.23.0 they were)
off = lambda: next((l for l in run.log if "Fast mode is off" in l), "")
for words, game in (("four answers of 1.7 s", dict(lag={k: 1.7 for k in (15, 30, 45, 60)})), ("answers of 1.2 to 4 s", dict(lag={12: 1.2, 25: 2.5, 40: 4, 55: 1.7, 70: 3})),
                    ("the same roll again, no blink", dict(same=(12, 24, 36, 48, 60, 72), blink=False)), ("missed clicks", dict(deaf=(12, 24, 36, 48, 60)))):
    t0 = Clock.now; end = run(Screen(hits=(80,), stack=200, **game), max_chaos=100)
    check(end == ("MATCH FOUND", 80, 80) and not off(), (words, end, run.text, run.log))
    check(Clock.now - t0 < 50, (words, "and it stays fast", Clock.now - t0))
# but a server that answers late every time has no use for it. Then the search box is emptied at once: his stash isn't grey for the rest of the run
g = Screen(hits=(30,), lag={k: 1.7 for k in range(1, 99)}); greys = []
g.click = lambda b, real=g.click: (greys.append(bool(g.search)), real(b))[1]
check(run(g) == ("MATCH FOUND", 30, 30) and "steady" in off() and greys[-1] is False, (run.text, run.log, greys[-5:]))
# the same roll again: a moment, not five seconds
t0 = Clock.now; run(Screen(hits=(20,), blink=False)); one = Clock.now - t0; t0 = Clock.now; run(Screen(hits=(20,), blink=False, same=(7, 13)))
check((Clock.now - t0 - one) / 2 < 3.5, ("seconds longer for each", (Clock.now - t0 - one) / 2))
# a very slow answer, on the normal way, too: the click counted, and the next orb would land on the hit. With the waits that players have
USUAL = {k: m.DEFAULTS[k] for k in m.WAITS}
for fast in (True, False):
    for game in (dict(hits=(9,), lag={9: 5.2}), dict(hits=(9,), lag={8: 5.2}), dict(hits=(1,), lag={1: 5.2}), dict(hits=(9,), lag={9: 5.2, 5: 2}, deaf=(3,)), dict(hits=(6,), lag={6: 5.5})):
        n = next(iter(game["hits"])); check(run(Screen(**game), fast=fast, **USUAL) == ("MATCH FOUND", n, n), ("a very slow answer", fast, game, run.text, run.log))
for lag in (1.2, 1.6, 2):                                                         # never seen: the number changes at the click, the item only then
    g = Screen(hits=(9,), lag={9: lag}); g.together = False; check(run(g) == ("MATCH FOUND", 9, 9), ("the number was quicker than the item", lag, run.text, run.log))
# the answer comes right after the item was read: then the light says so, and the item is read once more before anything happens to it
counts = lambda: (setattr(a.clog, "enabled", True), setattr(a.clog, "run", {"uses": 0}), setattr(a.clog, "roll", lambda *x, **k: a.clog.run.__setitem__("uses", a.clog.run["uses"] + bool(x[4]))))
counts()
for ms in (0, 5, 10):
    g = Screen(hits=(9,), lag={9: 99}); real = a._fast_true; a.clog.run["uses"] = 0
    def true(*x, g=g, ms=ms):
        if g.used == 9 and g.wait and g.wait[0][0] > Clock.now + 9: g.wait = [(Clock.now + ms / 1000, 9)]
        return real(*x)
    a._fast_true = true; end = run(g); a._fast_true = real
    check(end == ("MATCH FOUND", 9, 9) and not off() and a.clog.run["uses"] == 9, (ms, end, a.clog.run, run.text, run.log))
# the craft log counts all of these orbs, too
a.clog.run["uses"] = 0; run(Screen(hits=(40,), lag={15: 1.7, 28: 2.5}, same=(20,), blink=False)); check(a.clog.run["uses"] == 40, ("every orb counts", a.clog.run)); a.clog.enabled = False; del a.clog.roll
# the end of a run: the search box is empty, or everything in his stash would stay grey
for words, game, more in (("a hit", dict(hits=(9,)), {}), ("the limit", dict(hits=()), dict(max_chaos=9)), ("an empty stack", dict(hits=(), stack=8), {}), ("a missed click at the end", dict(hits=(9,), deaf=(9,)), {})):
    run(Screen(**game), **more); check(any("Fast mode is on" in l for l in run.log) and GAME.search == "" and not GAME.focus and "search" not in run.text, ("after " + words, GAME.search, run.text))
# after Stop, or with the mouse in the corner, no key is pressed any more: the text says what to do. A stash that was closed: the keys would do something else in the game
def corner(): GAME.press = GAME.hot = lambda *k: (_ for _ in ()).throw(FailSafeException()); raise FailSafeException()
def shut(): GAME.closed = True; GAME.lifted = True
for words, what in (("Stop", a.stop_event.set), ("the corner", corner)):
    run(Screen(hits=(), at={9: what})); check(GAME.search == '"r .(merciless)."' and "Ctrl+F" in run.text, ("after " + words, GAME.search, run.text))
g = Screen(hits=()); g.events = {9: lambda: setattr(g, "closed", True)}; g.copied = g.down
def down(k):
    if g.closed and k == "c": g.keys.add(k); return
    g.copied(k)
g.down = down; run(g); check(g.search and "Ctrl+F" in run.text, ("the stash was closed", g.search, run.text))
run(Screen(hits=(6,), inventory=True)); check("Ctrl+F" not in run.text, "it never stayed there")
# limits, stacks, stop, pause
check(run(Screen(hits=()), max_chaos=17) == ("STOPPED", 17, 17), "the orb limit holds")
check(run(Screen(hits=(), stack=8)) == ("OUT OF ORBS", 8, 8), (run.text, run.log))
check(run(Screen(hits=(), at={9: a.stop_event.set}))[0] == "STOPPED" and GAME.lefts == 9, ("F8: not one click more", GAME.lefts))
def pause():
    a.pause_event.set(); GAME.paused_at = GAME.lefts
real_wait = a._wait_if_paused
def resume():
    was = a.pause_event.is_set()
    if was: check(GAME.lefts == GAME.paused_at, ("paused: no click more", GAME.lefts)); a.pause_event.clear(); a._drop_orb(); a._orb_left = {}
    return was
a._wait_if_paused = resume
check(run(Screen(hits=(15,), at={6: pause})) == ("MATCH FOUND", 15, 15), (run.text, run.log)); a._wait_if_paused = real_wait
# someone moves the mouse: no click anywhere else
def shove(): GAME.shoved = GAME.at; pg.moveTo(900, 500)
g = Screen(hits=(15,)); orig = g.grab; moved = [0]
def jolt(box):
    if g.lefts == 6 and not moved[0]: moved[0] = 1; g.at = (900, 500)
    return orig(box)
g.grab = jolt
check(run(g) == ("MATCH FOUND", 15, 15), (run.text, run.log))
# where it can't work the run goes on as before, and says why
check(run(Screen(hits=(6,), inventory=True)) == ("MATCH FOUND", 6, 6) and any("has to be in your stash" in l for l in run.log), run.log)
check(GAME.search == "", ("the search box is empty again: his stash isn't grey", GAME.search))
check(run(Screen(hits=(6,), blind=True)) == ("MATCH FOUND", 6, 6) and any("Fast mode is off" in l for l in run.log), run.log)
check(run(Screen(hits=(6,)), keep_orb=False) == ("MATCH FOUND", 6, 6) and not GAME.searches, "without the orb in hand there is no Fast mode")
# somebody changes the search in the middle of the run: the item doesn't light up any more. Found at the next look, 25 orbs later at most
g = Screen(hits=range(10, 99), at={9: lambda: setattr(GAME, "search", "zzz")})
global_over = check
GAME = g
def loose(c, msg):
    if isinstance(msg, tuple) and msg and msg[0] == "never an orb on an item that hit": return
    global_over(c, msg)
check = loose; end = run(g); check = global_over
check(end[0] == "MATCH FOUND" and end[1] <= 9 + 27, (end, run.log))
# My regex: the search is the player's own
card = a.rxg["chaos"]
goal = RX.Goal(RX.Search('"17\\d\\(170"'), lambda *x: None, a.extra.names, lambda *x: "", "chaos")
goal.on = lambda t: type("On", (), {"blocked": lambda s: "", "can_finish": lambda *x: True})()
a._cant_reach = lambda *x, **k: None
check(run(Screen(hits=(14,)), targets=[goal]) == ("MATCH FOUND", 14, 14) and GAME.searches[-1] == '"17\\d\\(170"', (run.text, run.log, GAME.searches))
# another program has Ctrl+Alt+C for itself in all of Windows (Claude's app on the owner's PC, 24 Dec 2026): then Ctrl+C copies the item, which gives the same text
said = lambda: sum("Ctrl+C" in l for l in run.log)
for fast in (True, False):
    a._plain_copy = False; a._told_plain = False; m.KY.copy_taken = lambda: True
    check(run(Screen(hits=(9,), taken=True), fast=fast) == ("MATCH FOUND", 9, 9) and GAME.alts == 0 and said() == 1, ("Windows says so: Ctrl+Alt+C isn't even pressed", fast, run.text, GAME.alts, run.log))
    a._plain_copy = False; a._told_plain = False; m.KY.copy_taken = lambda: False
    check(run(Screen(hits=(9,), taken=True), fast=fast) == ("MATCH FOUND", 9, 9) and GAME.alts <= 2 and said() == 1, ("Windows doesn't know: found out by trying", fast, run.text, GAME.alts, run.log))
    check(run(Screen(hits=(9,), taken=True), fast=fast) == ("MATCH FOUND", 9, 9) and GAME.alts == 0 and said() == 0, ("remembered, and told once", GAME.alts, run.log))
    a._plain_copy = False; a._told_plain = False
    check(run(Screen(hits=(9,)), fast=fast) == ("MATCH FOUND", 9, 9) and GAME.alts == GAME.copies and said() == 0, ("everyone else: as before", GAME.alts, GAME.copies, run.log))
# the Speed slider: never two orbs closer together than it says, whatever happens, and hardly slower than that
def gaps(): return [b - c for c, b in zip(GAME.times, GAME.times[1:])]
for speed in (1, 2, 3, 4, 5, 6):
    gap = FM.gap(speed); check(abs(gap - 1 / speed) < 1e-9, (speed, gap))
    check(run(Screen(hits=(33,)), gap=gap) == ("MATCH FOUND", 33, 33), (speed, run.text, run.log))
    check(min(gaps()) >= gap - 1e-6, (speed, "orbs a second at most, yet", min(gaps())))
    check(sorted(gaps())[len(gaps()) // 2] < gap + .012, (speed, "it isn't much slower either", sorted(gaps())[len(gaps()) // 2]))
    for game in (dict(hits=(9,), lag={6: 1.2}), dict(hits=(9,), lag={6: 1.7}), dict(hits=(9,), deaf=(4, 7)), dict(hits=(9,), same=(3, 5)), dict(hits=(9,), blink=False)):
        check(run(Screen(**game), gap=gap) == ("MATCH FOUND", 9, 9) and min(gaps()) >= gap - 1e-6, (speed, game, run.text, min(gaps())))
for game in (dict(blind=True), dict(inventory=True)):                              # no Fast mode after all: the run goes on the normal way, no faster than the slider
    check(run(Screen(hits=(9,), **game), gap=1) == ("MATCH FOUND", 9, 9) and min(gaps()) >= 1 - 1e-6, (game, run.text, min(gaps())))
check(FM.gap(7) == 0 == FM.gap(99) and FM.gap(0) == 1, "all the way to the right: no limit")
run(Screen(hits=(33,)), gap=0); check(sorted(gaps())[len(gaps()) // 2] < .16, ("no limit is as fast as before", sorted(gaps())[len(gaps()) // 2]))
# F8, a pause and a hand on the mouse during the wait: not one click more
def during(n, what):
    """what happens .3 s after the n-th click, in the middle of the wait"""
    due = []
    def tick(real=Screen.tick):
        real(GAME)
        if due and Clock.now >= due[0]: due.clear(); what()
    GAME_ = Screen(hits=(), at={n: lambda: due.append(Clock.now + .3)}); GAME_.tick = tick
    return GAME_
check(run(during(6, a.stop_event.set), gap=1)[0] == "STOPPED" and GAME.lefts == 6, ("stopped while it waits", GAME.lefts))
def moved(): pg.moveTo(900, 500); GAME.moved_at = GAME.lefts, len(GAME.times)
got = run(during(6, moved), gap=1, max_chaos=12); check(got[1:] == (12, 12) and GAME.moved_at[0] == 6, ("the mouse was moved while it waits: it looks again", got, run.text, run.log))
real_wait, a._wait_if_paused = a._wait_if_paused, resume
got = run(during(6, pause), gap=1, max_chaos=12); a._wait_if_paused = real_wait
check(got[1:] == (12, 12) and GAME.paused_at == 6 and min(gaps()) >= 1 - 1e-6, ("paused while it waits", got, GAME.paused_at, min(gaps())))
# how long the player's orbs take, in words
for n, speed, want in ((500, 3, "500 orbs in about 3 minutes"), (500, 7, "500 orbs in about 80 seconds"), (1, 1, "1 orb in a few seconds"), (20, 2, "20 orbs in about 10 seconds"),
                       (300, 1, "300 orbs in about 5 minutes"), (100000, 1, "100,000 orbs in about 28 hours"), (10000, 2, "10,000 orbs in about 1.5 hours")):
    check(FM.how_long(n, speed) == want, (n, speed, FM.how_long(n, speed)))
check([FM.speed_words(i) for i in (1, 3, 7)] == ["1 orb a second", "3 orbs a second", "No limit"], "the slider's words")
# the craft log: orbs that weren't read count as used, but not as rolls (only hits would be read: the real odds would come out too good)
a.clog.enabled = True; rolls = []
a.clog.run = {"uses": 0}; real_roll = a.clog.roll
a.clog.roll = lambda tool, cur, before, after, changed=True: (rolls.append(1), a.clog.run.__setitem__("uses", a.clog.run["uses"] + bool(changed)))
run(Screen(hits=(30,)))
check(a.clog.run["uses"] == 30 and len(rolls) < 6, (a.clog.run, len(rolls)))
a.clog.enabled = False; a.clog.roll = real_roll
# off until the player turns it on; it brings the held orb with it
check(m.DEFAULTS["fast"] is False, "off by default")
started = {}
class Thread:
    def __init__(s, target=None, args=(), daemon=None): started["cfg"] = args[0]
    def start(s): pass
    def is_alive(s): return False
old, m.threading.Thread = m.threading.Thread, Thread
busy = []; m.KY.in_the_way = lambda *x: busy; a.targets = [phys]
for on, dry, keys, want in ((False, False, [], False), (True, False, [], True), (True, True, [], False), (True, False, [("a skill", "Shift")], False)):
    a.vars["fast"].set(on); a.vars["keep_orb"].set(False); a.vars["dry_run"].set(dry); busy[:] = keys
    a._launch(); check(started["cfg"]["fast"] is want, (on, dry, keys, started["cfg"]["fast"]))
    if want: check(started["cfg"]["keep_orb"], "Fast mode holds the orb")
    check(started["cfg"].get("gap", 0) == (1 / 3 if want else 0), ("3 orbs a second to start with, and only Fast mode has a limit", started["cfg"].get("gap")))
check(m.DEFAULTS["fast_speed"] == 3, "nobody gets the highest speed by accident")
for speed, gap in ((1, 1), (6, 1 / 6), (7, 0), (0, 1), (50, 0)):
    a.vars["fast_speed"].set(speed); a.vars["fast"].set(True); a.vars["dry_run"].set(False); busy[:] = []; a._launch(); check(started["cfg"]["gap"] == gap, (speed, started["cfg"]["gap"]))
a.vars["fast_speed"].set(3)
# a skill slot on Shift can be empty, and the game's file doesn't say so: the player can. A dodge on Shift is never empty
slot, dodge = ("Use Bound Skill 4", "Shift"), ("Dodge/Sprint", "Shift")
check(m.KY.slots([slot, dodge]) == [slot], m.KY.slots([slot, dodge]))
a.vars["fast"].set(True); a.vars["dry_run"].set(False)
for keys, empty, want in (([slot], False, False), ([slot], True, True), ([slot, dodge], True, False), ([dodge], True, False), ([], False, True)):
    busy[:] = keys; a.vars["shift_empty"].set(empty); said = len(a.log_lines); a._launch(); told = " ".join(a.log_lines[said:])
    check(started["cfg"]["fast"] is want and started["cfg"]["keep_orb"] is want, (keys, empty, started["cfg"]))
    check(("is empty" in told) == (keys == [slot] and not empty) and ("Dodge/Sprint" in told) == (dodge in keys), (keys, empty, told))
check(m.DEFAULTS["shift_empty"] is False, "nobody is taken by surprise")
m.threading.Thread = old
print(ok, "checks passed")
