"""The Forgemaster's Bench (3-to-1): which copied items go in three at a time (plan), what comes out, why the rest stays, and
the run that works the list off step by step (Run). No window and no clicks of its own: the Forgemaster's Bench page in
poe2_roller.py shows the list and lends the run its hands. The rules and where they come from are in
docs/crafting_mechanics.md, "Forgemaster's Bench: 3-to-1"."""
import re

import poe2_affixes as AX

TOP_TIER = 15                 # three waystones of this tier don't light the button (tried in the game)
MOST_USES = 10                # a tablet's uses are added up to this at most
SLOTS = 3
ONE_CELL = ("Rings", "Amulets", "Jewels", "Charms")            # equipment that takes one inventory cell
RUNES = ("Adept", "Body", "Charging", "Desert", "Glacial", "Inspiration", "Iron", "Mind", "Rebirth", "Resolve", "Robust",
         "Stone", "Storm", "Vision", "Ward")
# three of one make the next; the last one, the Potent and the Ancient ones make nothing the app knows of
LIQUIDS = ("Diluted Liquid Ire", "Diluted Liquid Guilt", "Diluted Liquid Greed", "Liquid Paranoia", "Liquid Envy",
           "Liquid Disgust", "Liquid Despair", "Concentrated Liquid Fear", "Concentrated Liquid Suffering",
           "Concentrated Liquid Isolation")
NO_THIRD = "no three of them"
NO_UPGRADE = ("Delirium", "Horror", "Hysteria", "Insanity", "the Abyss", "the Breach", "the Sanguar")   # Essence of ...
_RARITIES = ("Normal", "Magic", "Rare", "Unique")


class Thing:
    """One inventory cell: a copied item or stack. key: things with the same key go in together. why: the reason it can't
    go in at all ("" when it can). raw: the game's own words when `text` is translated."""

    def __init__(self, text, cell=None, raw=None):
        self.text, self.raw, self.cell = text, raw or text, cell
        self.cls = self.rarity = self.name = self.base = self.why = ""
        self.ilvl = self.tier = self.uses = self.stack = self.most = None        # most: a full stack
        self.key = None


class Swap:
    """What goes into the bench at once: `things` (three items, left slot first, or stacks of one kind), Reforge clicked
    `times` times, `rest` of the stacks left over. on: ticked in the list. state: "" until a run gets to it."""

    def __init__(self, things, goes_in, comes_out, times=1, rest=0, on=True):
        self.things, self.goes_in, self.comes_out = things, goes_in, comes_out
        self.times, self.rest, self.on, self.state = times, rest, on, ""


def _made(name):
    """What three of a stackable make: its name, "a random ..." or "" when the app knows no recipe."""
    m = re.fullmatch(r"(Lesser )?(\w+) Rune", name)
    if m and m.group(2) in RUNES:
        return f"{m.group(2)} Rune" if m.group(1) else f"Greater {name}"
    m = re.fullmatch(r"(Lesser |Greater |Perfect )?Essence of (.+)", name)
    if m:
        size, kind = (m.group(1) or "").strip(), m.group(2)
        if size in ("Greater", "Perfect"):
            return f"a random {size} Essence"
        return f"Essence of {kind}" if size else "" if kind in NO_UPGRADE else f"Greater Essence of {kind}"
    if name in LIQUIDS[:-1]:
        return LIQUIDS[LIQUIDS.index(name) + 1]
    if name.startswith("Soul Core of "):
        return "a random Soul Core"
    if name.endswith(" Catalyst"):
        return "a random catalyst"
    if name.endswith(" Wombgift"):
        return "a random Wombgift"
    return ""


def _base(info, names):
    """The base type from the name lines: a magic item's is its name without the names of its two mods."""
    if len(names) > 1:
        base = names[1]
    else:
        base = names[0] if names else ""
        for b in info["blocks"]:
            if b["affix"] == "Prefix" and base.startswith(b["name"] + " "):
                base = base[len(b["name"]) + 1:]
            elif b["affix"] == "Suffix" and base.endswith(" " + b["name"]):
                base = base[:-len(b["name"]) - 1]
    return base[len("Superior "):] if base.startswith("Superior ") else base


def look(text, cell=None, raw=None):
    """A copied item as a Thing."""
    t = Thing(text, cell, raw)
    text = AX.plain_copy(text or "").replace("\r", "")
    info = AX.parse_item(text)
    lines = [l.strip() for l in text.split("\n")]
    t.cls, t.rarity = info["item_class"], info["rarity"]
    at = next((i for i, l in enumerate(lines) if l.startswith("Rarity:")), len(lines))
    names = []
    for l in lines[at + 1:at + 4]:
        if not l or l.startswith("---"):
            break
        names.append(l)
    t.name, t.base = (names[0] if names else ""), _base(info, names)

    def number(pattern):
        m = next(filter(None, (re.fullmatch(pattern, l) for l in lines)), None)
        return int(re.sub(r"\D", "", m.group(1))) if m else None
    t.ilvl = number(r"Item Level: (\d+)")
    t.uses = number(r"(\d+) uses? remaining")
    t.stack, t.most = number(r"Stack Size: ([\d,.\s]+)/.*"), number(r"Stack Size: .*/([\d,.\s]+)")
    m = re.search(r"\(Tier (\d+)\)", t.base)
    t.tier = int(m.group(1)) if m else None

    if t.rarity not in _RARITIES:
        t.why = "" if _made(t.name) else "no recipe the app knows"
        if t.ilvl and not t.stack:                             # a Wombgift: a single item with an item level
            t.key = (t.cls, t.name)
        else:
            t.key, t.stack, t.most = ("stack", t.name), t.stack or 1, t.most or 1
        return t
    marks = {l.lower() for l in lines}
    t.stack = t.most = None
    if any(l.startswith("unidentified") for l in marks):       # "Unidentified (Tier 3)" too
        t.why = "not identified"
    elif any(l.endswith("corrupted") for l in marks):
        t.why = "corrupted"
    elif "mirrored" in marks:
        t.why = "mirrored"
    elif t.cls == "Waystones":
        t.key = ("waystone", t.tier)
        t.why = "unique" if t.rarity == "Unique" else "no recipe the app knows" if not t.tier else \
            f"Tier {TOP_TIER} already" if t.tier >= TOP_TIER else ""
    elif t.cls == "Tablet" or t.cls in ONE_CELL:
        t.key = (t.cls, t.base, t.rarity, t.name if t.rarity == "Unique" else "")
        t.why = "normal (white)" if t.rarity == "Normal" else ""
    else:
        t.why = "bigger than one cell" if t.ilvl else "no recipe the app knows"
    return t


def _at(t):
    """Down the first column, then the next: how the game fills the inventory."""
    r, c = t.cell or (0, 0)
    return c, r


def _threes(items):
    """(threes, left over) of one group of single items. Tablets are shared out so that few uses are lost above ten, and
    the fullest stay. A waystone group uses up normal ones first. Others get the lowest item level of the three, so high
    goes with high and the lowest stay."""
    n = len(items) // SLOTS * SLOTS
    if items[0].cls == "Tablet":
        items = sorted(items, key=lambda t: (t.uses or 0, _at(t)))
        groups = [[] for _ in range(n // SLOTS)]
        for t in reversed(items[:n]):
            min((g for g in groups if len(g) < SLOTS), key=lambda g: sum(x.uses or 0 for x in g)).append(t)
        return groups, items[n:]
    if items[0].cls == "Waystones":
        items = sorted(items, key=lambda t: (_RARITIES.index(t.rarity), _at(t)))
    else:
        items = sorted(items, key=lambda t: (-(t.ilvl or 0), _at(t)))
    return [items[i:i + SLOTS] for i in range(0, n, SLOTS)], items[n:]


def _swap(things):
    """A Swap of three single items."""
    t = things[0]
    if t.cls == "Waystones":
        return Swap(things, f"{SLOTS} × Waystone (Tier {t.tier})", f"a Tier {t.tier + 1} waystone")
    if t.rarity not in _RARITIES:
        return Swap(things, f"{SLOTS} × {t.name}", f"{_made(t.name)}, item level {min(x.ilvl for x in things)}")
    unique = t.rarity == "Unique"
    goes = f"{SLOTS} × {t.name if unique else t.base}, {t.rarity.lower()}"
    if t.cls == "Tablet":
        uses = [x.uses or 0 for x in things]
        if not all(uses):
            out = "a new one"
        elif sum(uses) <= MOST_USES:
            out = f"a new one, {sum(uses)} uses ({' + '.join(map(str, uses))})"
        else:
            out = f"a new one, {MOST_USES} of {sum(uses)} uses"
    else:
        levels = [x.ilvl for x in things]
        out = f"a new one, item level {min(levels)}" if all(levels) else "a new one"
    return Swap(things, goes, out, on=not unique)


def plan(things, keep=None):
    """(swaps, [(thing, why it stays)]) for the things read. keep(text) -> True for an item the player's own search
    matches: it never goes in. Swaps come in the order their first item has in the inventory."""
    groups, swaps, left = {}, [], []
    for t in things:
        if t.why:
            left.append((t, t.why))
        elif keep and keep(t.raw):
            left.append((t, "matches your search"))
        else:
            groups.setdefault(t.key, []).append(t)
    for key, items in groups.items():
        if key[0] == "stack":
            room, packs = 0, []                         # stacks join in the slots, so as many go in as fit
            for t in sorted(items, key=lambda t: (-t.stack, _at(t))):
                if t.stack > room:
                    packs.append([])
                    room = SLOTS * t.most
                packs[-1].append(t)
                room -= t.stack
            for some in packs:
                some.sort(key=_at)
                times, rest = divmod(sum(t.stack for t in some), SLOTS)
                if times:
                    swaps.append(Swap(some, f"{times * SLOTS} × {key[1]}", (f"{times} × " if times > 1 else "") + _made(key[1]),
                                      times, rest))
                else:
                    left += [(t, NO_THIRD) for t in some]
            continue
        threes, over = _threes(items)
        swaps += [_swap(sorted(g, key=_at)) for g in threes]
        left += [(t, NO_THIRD) for t in over]
    swaps.sort(key=lambda s: _at(s.things[0]))
    return swaps, left


class Stop(Exception):
    """A run ends here, before another click: (status word, what to tell the player)."""


class NoScrolls(Exception):
    """No Scroll of Wisdom where they should be: (what to tell the player)."""


class Run:
    """Works off a list of Swaps at the bench. Each step is checked by reading the game before the next click, and anything
    unexpected raises Stop.

    hands: what touches the game. copy(spot, sure=False) -> the text of the item there ('' = nothing; sure: look longer),
    raw(text) -> the game's own words for it, move(spot) = Ctrl+click, press(spot) = click, hover(spot), wait(ms),
    pause() before each row, identify(spot, text) -> the text after a Scroll of Wisdom (raises NoScrolls).
    spots: {"slots": [left, middle, right], "btn", "out"}. cells: {(row, column): spot} of the whole inventory.
    things: everything that was read (their cells are taken). spare: the ones that had no third.
    again: identify new items, keep what matches `keep`, and put the rest back in until no three are left.
    tell(kind, ...): "log" text tone ("", "good", "warn", "row"), "row" swap state, "more" swaps, "cell" cell state, "item" the
    text of a new item, "stats"."""
    WHERE = ("left slot", "middle slot", "right slot")
    LOOKS = 5                                       # how often a spot is read while the game catches up
    LOOKS_NEW = 8                                   # the new item takes about a second

    def __init__(self, hands, spots, cells, things, tell, keep=None, again=False, spare=()):
        self.hands, self.cells, self.tell, self.keep, self.again = hands, cells, tell, keep, again
        self.slots, self.btn, self.out = spots["slots"], spots["btn"], spots["out"]
        self.order = sorted(cells, key=lambda rc: (rc[1], rc[0]))
        self.taken = {t.cell: True for t in things}                 # {cell: holds something}; the rest was never looked at
        self.spare = [t for t in spare if t.stack is None]          # single items that can go in with new ones
        self.stacks = {t.cell for t in spare if t.stack is not None}        # stacks may have grown: read again each round
        self.fresh = []
        self.inside = 0                                             # how many items are in the bench right now
        self.refused = set()                                        # keys of what the bench didn't take
        self.stats = {"swaps": 0, "used": 0, "new": 0, "kept": 0}
        self.note = ""

    # ---------- looking ----------
    def _until(self, spot, ok, looks=LOOKS):
        """Reads a spot until ok(text). Returns the last text."""
        for _ in range(looks):
            text = self.hands.copy(spot)
            if ok(text):
                break
            self.hands.wait(80)
        return text

    def _empty(self, spot):
        return not self.hands.copy(spot) and not self.hands.copy(spot)      # one look can miss an item in a slow game

    @staticmethod
    def _same(t, text):
        """Is this the item from the list, as it was read? A stack may have grown."""
        if t.stack is None or not text:
            return text == t.text
        now = look(text)
        return now.name == t.name and (now.stack or 0) >= t.stack

    def _first_free(self):
        """The cell the next item from the bench goes to: the game fills the first free one, down the columns. A cell that
        wasn't marked is looked at once, so that nothing of the player's is taken for a new item."""
        looked = 0
        for cell in self.order:
            if cell not in self.taken:
                self.taken[cell] = not self._empty(self.cells[cell])
                looked += 1
                if looked == 4:                         # only the first time in a run: after that they're known
                    self.tell("log", "Looking for the first free cell in your inventory.", "")
            if not self.taken[cell]:
                return cell
        return None

    # ---------- one step each ----------
    def _amount(self, name, enough):
        """How many of a stackable are in the slots (looks no further once there are `enough`)."""
        n = 0
        for spot in self.slots:
            t = look(self.hands.copy(spot))
            n += t.stack or 0 if t.name == name else 0
            if n >= enough:
                break
        return n

    def _arrived(self, t, i, total):
        """Is it in the bench now? A single item shows up in the next slot. A stack joins the ones of its kind there and what
        doesn't fit goes to an empty slot (tried in the game), so there the amounts have to add up."""
        if t.stack is None:
            return self._same(t, self._until(self.slots[i], lambda text: self._same(t, text)))
        for _ in range(2):                              # each time all three slots, so that's enough for a slow game
            if self._amount(t.name, total) >= total:
                return True
            self.hands.wait(80)
        return False

    def _put(self, t, i, total):
        """An item or stack from the inventory into the bench, as number `i`; `total`: how many of a stackable are in then."""
        for _ in range(2):                              # the second time only when the game missed the first click
            self.hands.move(self.cells[t.cell])
            self.inside += t.stack or 1
            self.hands.wait()
            if self._arrived(t, i, total):
                self.taken[t.cell] = False
                self.stacks.discard(t.cell)
                return
            self.inside -= t.stack or 1
            if self._empty(self.cells[t.cell]):
                raise Stop("STOPPED", f"{t.name} left your inventory but isn't in the bench. Is the bench open, and are the slot "
                                      "positions right? With the stash open, Ctrl+click puts items there: look in the stash tab "
                                      "you have open.")
        raise Stop("STOPPED", "The items stay in your inventory. Is the bench open, and are the slot positions right?")

    def _take(self, spot, n=1):
        """Out of the bench, into the inventory: an item, or a stack of `n`. Returns the cell it went to (only looked for with
        `again`)."""
        cell = self._first_free() if self.again else None
        for _ in range(2):
            self.hands.move(spot)
            self.inside -= n
            self.hands.wait()
            if self._empty(spot):
                return cell
            self.inside += n
        raise Stop("STOPPED", "An item can't be taken out of the bench. Is your inventory full? Take it out by hand, then read your "
                              "items again.")

    def _clear(self, n):
        """Takes the `n` items or pieces of stacks that are left in the slots out again."""
        for spot in self.slots:
            if n <= 0:
                break
            text = self.hands.copy(spot) or self.hands.copy(spot)
            if text:
                size = look(text).stack or 1
                n -= size
                cell = self._take(spot, size)
                if cell and self._until(self.cells[cell], bool, 2):
                    self.taken[cell] = True
                    self.stacks.add(cell)
        if n > 0:
            raise Stop("STOPPED", "Something is still in the bench. Take it out by hand, then read your items again.")

    def _reforge(self):
        """Clicks Reforge and reads the new item. '' when the button did nothing."""
        for _ in range(2):                              # a second click does nothing when the first one worked
            self.hands.press(self.btn)
            text = self._until(self.out, bool, self.LOOKS_NEW)
            if text:
                return text
        return ""

    def _welcome(self, text, cell):
        """A new item with the switch on: identified, kept when it matches the search, else ready to go in again."""
        new, spot = look(text), self.cells.get(cell)
        there = self._until(spot, bool, 2) if spot else ""
        if there:
            self.taken[cell] = True
        if new.stack is not None:                       # it may have gone onto a stack instead
            if there:
                self.stacks.add(cell)
        elif there != text:
            self.tell("log", "Couldn't find the new item in your inventory, so it isn't used again.", "warn")
            return
        elif new.why == "not identified":
            try:
                text = self.hands.identify(spot, text)
            except NoScrolls as e:
                self.again, self.note = False, f" {e} The last new items stay unidentified."
                self.tell("log", self.note.strip(), "warn")
                return
        t = look(text, cell, self.hands.raw(text))
        self.tell("item", text)
        if there:
            self.tell("cell", cell, "hit")
        if self.keep and self.keep(t.raw):
            self.stats["kept"] += 1
            self.tell("log", f"Kept: {t.name}", "good")
        elif t.stack is None:
            self.fresh.append(t)

    # ---------- the list ----------
    def _swap(self, s):
        """One row of the list. Returns its state: done, skip (changed since it was read) or refused."""
        for t in s.things:
            text = self.hands.copy(self.cells[t.cell], sure=True)
            same = self._same(t, text)
            if not same or self.keep and self.keep(self.hands.raw(text)):
                self.tell("log", f"Left out: {s.goes_in}. The item in row {t.cell[0] + 1}, column {t.cell[1] + 1} "
                                 + ("matches your search." if same else "changed since you read it."), "warn")
                return "skip"
            t.stack = look(text).stack                  # a new one may have joined it
        total = 0
        for i, t in enumerate(s.things):
            if t.stack and total + t.stack > SLOTS * t.most:        # new ones joined a stack since the list was made, so
                self.stacks.add(t.cell)                             # this one doesn't fit any more: maybe next round
                continue
            total += t.stack or 1
            self._put(t, i, total)
        for n in range(min(s.times, total // SLOTS)):
            text = self._reforge()
            if not text:
                self._clear(total)
                if n:
                    raise Stop("STOPPED", "Reforge stopped working halfway through a stack. The rest of it is back in your "
                                          "inventory.")
                self.refused.add(s.things[0].key)
                self.tell("log", f"The bench doesn't take {s.goes_in}: they're back in your inventory.", "warn")
                return "refused"
            total -= SLOTS
            self.inside += 1 - SLOTS
            self.stats["swaps"] += 1
            self.stats["used"] += SLOTS
            self.stats["new"] += 1
            self.tell("stats", dict(self.stats))
            self.tell("item", text)
            cell = self._take(self.out)
            if self.again:
                self._welcome(text, cell)
        self._clear(total)                              # what's left of a stack comes back out
        return "done"

    def _next_round(self):
        """The threes that the new items make, with what had no third before."""
        things = self.fresh + self.spare
        for cell in sorted(self.stacks):
            text = self.hands.copy(self.cells[cell], sure=True)
            t = look(text, cell, self.hands.raw(text)) if text else None
            if t and t.stack is not None:
                things.append(t)
        swaps, _left = plan(things, self.keep)
        swaps = [s for s in swaps if s.on and s.things[0].key not in self.refused]
        used = {t.cell for s in swaps for t in s.things}
        self.fresh, self.spare = [], [t for t in things if t.stack is None and t.cell not in used]
        return swaps

    def work(self, swaps):
        """Works the rows off. Returns (status word, what to tell the player)."""
        for spot, where in zip([*self.slots, self.out], self.WHERE + ("slot for the new item",)):
            if self.hands.copy(spot):
                raise Stop("BENCH NOT EMPTY", f"There's something in the {where}. Take it out, then press Start again.")
        while swaps:
            for s in swaps:
                self.hands.pause()
                if s.things[0].key in self.refused:
                    self.tell("row", s, "refused")
                    continue
                self.tell("row", s, "work")
                self.tell("log", f"{s.goes_in}  →  {s.comes_out}", "row")
                state = "stopped"
                try:
                    state = self._swap(s)
                finally:
                    self.tell("row", s, state)
            swaps = self._next_round() if self.again else []
            if swaps:
                self.tell("log", f"Another round: {len(swaps)} more from the new items.", "")
                self.tell("more", swaps)
        st = self.stats
        if not st["swaps"]:
            return "NOTHING DONE", "Nothing went in: the list says why. Read your items again."
        return "DONE", (f"{st['swaps']} swap{'s' * (st['swaps'] != 1)}: {st['used']} items used, {st['new']} new"
                        + (f", {st['kept']} kept" if st["kept"] else "") + "." + self.note)

    def rehearse(self, swaps):
        """A dry run: reads the first three rows' cells and shows the mouse the way. Nothing is clicked."""
        for s in swaps[:3]:
            self.hands.pause()
            for t in s.things:
                if not self._same(t, self.hands.copy(self.cells[t.cell], sure=True)):
                    raise Stop("STOPPED", f"The item in row {t.cell[0] + 1}, column {t.cell[1] + 1} changed since you read it.")
            for spot in [*self.slots[:len(s.things)], self.btn, self.out]:
                self.hands.hover(spot)
                self.hands.wait(150)
        return "DRY RUN DONE", "Positions and reading work. Nothing was clicked."


# ---------------------------------------------------------------------------------------------------------------
# what pays off at today's prices
# ---------------------------------------------------------------------------------------------------------------
class Pay:
    """Three of `goes_in` for one `comes_out`, in Divine Orbs. of: how many different things can come out (1: always the same). loses: how
    many of those are worth less than the three (None when it's always the same). traded: how much of it changes hands, None: unknown.
    thin: it only pays off because of results that hardly anyone buys."""

    def __init__(self, goes_in, comes_out, cost, worth, of=1, loses=None, traded=None, thin=False):
        self.goes_in, self.comes_out, self.cost, self.worth = goes_in, comes_out, cost, worth
        self.gain, self.of, self.loses, self.traded, self.thin = worth - cost, of, loses, traded, thin


LITTLE = 5                    # Divine Orbs traded: less than this is "little traded"
_SMALL = ("of", "the")
_RANDOM = {"a random Greater Essence": lambda n: n.startswith("greater essence of "), "a random Perfect Essence": lambda n: n.startswith("perfect essence of "),
           "a random Soul Core": lambda n: n.startswith("soul core of "), "a random catalyst": lambda n: n.endswith(" catalyst"),
           "a random Wombgift": lambda n: n.endswith(" wombgift")}


def pays(prices, volumes=None):
    """[Pay], the best gain first, for everything that stacks and has a known recipe. prices: {lowercase name: Divine Orbs}. A thing without a price
    is left out: unknown is never free. Where the result is random, the average of all that have a price, each as likely as the next (the game doesn't
    say how likely they are); at least three of them, otherwise it isn't an average."""
    volumes = volumes or {}
    prices = {n: float(p) for n, p in prices.items() if p and float(p) > 0}
    out, groups = [], {w: [n for n in prices if has(n)] for w, has in _RANDOM.items()}
    for low, price in prices.items():
        name = " ".join(w if w in _SMALL else w[:1].upper() + w[1:] for w in low.split())
        made, cost = _made(name), 3 * price
        if made in groups:
            can = [prices[n] for n in groups[made]]
            if len(can) >= 3:
                # the rarely sold ones as if worth nothing, and those of which only their own sales aren't known
                sold = sum(prices[n] for n in groups[made] if not volumes or (volumes.get(n) or 0) >= LITTLE) / len(can)
                worth = sum(can) / len(can)
                out.append(Pay(name, made, cost, worth, len(can), sum(1 for p in can if p < cost), volumes.get(low), worth > cost >= sold))
        elif made and made.lower() in prices:
            both = [volumes.get(n) for n in (low, made.lower())]
            out.append(Pay(name, made, cost, prices[made.lower()], traded=None if None in both else min(both)))
    return sorted(out, key=lambda r: -r.gain)
