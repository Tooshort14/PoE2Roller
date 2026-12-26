"""
Build crafter (no GUI): a Path of Building 2 build's item sets ("Campaign", "Early maps"...) and the items in each,
with every rare's mods matched to the game's mod pool (which stat family, which tier), so the Craft planner can plan
an item like it. A pobb.in link is read on the player's click only (one request).

Tiers count from the best: T1 is the best tier of a stat on that base, as Item check shows them.
"""
import collections
import itertools
import json
import math
import os
import re
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

from poe2_affixes import data_slots, template, ladders, req_text
from poe2_build import decode

UA = "RollsOfExile/{ver} (+https://github.com/Tooshort14/RollsOfExile)"
POBB_RAW = "https://pobb.in/{id}/raw"

# equipment slots in the order players read them; flasks and charms aren't crafted rares
SLOT_ORDER = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2",
              "Ring 3", "Belt")
SLOT_LABEL = {"Weapon 1": "Weapon", "Weapon 2": "Off hand", "Weapon 1 Swap": "Weapon swap", "Body Armour": "Body armour",
              "Ring 1": "Ring", "Ring 2": "Ring", "Ring 3": "Ring"}
FLAG_TAGS = ("crafted", "fractured", "desecrated", "rune", "enchant", "implicit", "custom", "mutated", "corrupted")
_TAG = re.compile(r"\{([a-z]+)(?::([^}]*))?\}", re.I)
_TRAIL = re.compile(r"\s*\((fractured|crafted|desecrated|enchant|implicit|rune|augmented)\)\s*$", re.I)
_RANGE = re.compile(r"\(([+-]?\d+(?:\.\d+)?)-([+-]?\d+(?:\.\d+)?)\)")
_NUM = re.compile(r"\d+(?:\.\d+)?")


# ------------------------------------------------------------------------------------------------- links
def build_link(text):
    """(raw URL, None) for a pobb.in link, (None, reason) for a link we don't read, (None, None) for anything else
    (a PoB code)."""
    t = (text or "").strip()
    m = re.match(r"^(?:https?://)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})/(\S+)$", t, re.I)
    if not m or " " in t or "\n" in t:
        return None, None
    host, path = m.group(1).lower(), m.group(2).strip("/")
    if host == "pobb.in" or host.endswith(".pobb.in"):
        parts = [x for x in path.split("/") if x and x not in ("raw", "u")]
        bid = re.sub(r"[^A-Za-z0-9_-]", "", parts[-1]) if parts else ""
        return (POBB_RAW.format(id=bid), None) if bid else (None, "That link has no build id in it.")
    if host.endswith("poe.ninja"):
        return None, ("poe.ninja doesn't let apps read its builds: open the build there, copy its Path of Building "
                      "code and paste that.")
    return None, (f"Links from {host} aren't read: open the build there, copy its Path of Building code or pobb.in "
                  "link, and paste that.")


def fetch_code(url, version, opener=None, timeout=15):
    """The PoB code behind a pobb.in raw link: one request, made when the player clicks."""
    req = urllib.request.Request(url, headers={"User-Agent": UA.format(ver=version)})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace").strip()


# ------------------------------------------------------------------------------------------------- items
def mod_line(raw):
    """(text with numbers, set of flags) of one PoB mod line. PoB's own tags go: '{tags:life}{range:0.5}' and
    '{crafted}'; a line made in PoB's crafting window keeps its '(min-max)' ranges and a {range:0-1} roll."""
    flags, rng = set(), None
    s = raw.strip()
    while True:
        m = _TAG.match(s)
        if not m:
            break
        k, v = m.group(1).lower(), m.group(2)
        if k == "range":
            try:
                rng = float(v)
            except (TypeError, ValueError):
                rng = None
        elif k in FLAG_TAGS:
            flags.add(k)
        s = s[m.end():]
    t = _TRAIL.search(s)
    if t:
        flags.add(t.group(1).lower())
        s = s[:t.start()]
    if _RANGE.search(s):
        r = 0.5 if rng is None else max(0.0, min(1.0, rng))

        def pick(mm):
            a, b = float(mm.group(1)), float(mm.group(2))
            v = a + (b - a) * r
            return f"{v:.0f}" if "." not in mm.group(0) else f"{v:.1f}"
        s = _RANGE.sub(pick, s)
    return s.strip(), flags


class PobItem:
    def __init__(self, slot, text):
        self.slot, self.raw = slot, text or ""
        self.rarity = self.name = self.base = ""
        self.ilvl, self.quality = None, 0
        self.implicits, self.mods, self.mod_ids = [], [], []      # mods: [(text, flags)]; ids: [(side, id)]
        self.runes = []                                             # socketed rune names ("Kolr's Hunt")
        self.levels = None                                          # (from, to) character levels: Build Planner
        self.corrupted = self.sanctified = False
        lines = [l.strip() for l in self.raw.replace("\r", "").split("\n") if l.strip()]
        if lines and lines[0].lower().startswith("rarity:"):
            self.rarity = lines[0].split(":", 1)[1].strip().lower()
            lines = lines[1:]
        if self.rarity in ("rare", "unique", "relic") and len(lines) > 1:
            self.name, self.base = lines[0], lines[1]
            rest = lines[2:]
        else:
            self.name = self.base = lines[0] if lines else ""
            rest = lines[1:]
        n_impl, body = None, []
        for l in rest:
            low = l.lower()
            if n_impl is None:
                if low.startswith("implicits:"):
                    try:
                        n_impl = int(l.split(":", 1)[1])
                    except ValueError:
                        n_impl = 0
                elif low.startswith("item level:"):
                    self.ilvl = _int(l)
                elif low.startswith("quality:"):
                    self.quality = _int(l) or 0
                elif low.startswith("rune:"):
                    self.runes.append(l.split(":", 1)[1].strip())
                elif low.startswith(("prefix:", "suffix:")):
                    side, v = l.split(":", 1)
                    v = _TAG.sub("", v).strip()
                    if v and v.lower() != "none":
                        self.mod_ids.append((side.strip().lower(), v))
                continue
            if low in ("corrupted", "twice corrupted", "sanctified", "mirrored", "split") or \
                    low.startswith(("requires", "--")):
                self.corrupted |= low.endswith("corrupted")
                self.sanctified |= low == "sanctified"
                continue
            body.append(l)
        n_impl = n_impl or 0
        for i, l in enumerate(body):
            text, flags = mod_line(l)
            if not text:
                continue
            if i < n_impl or "implicit" in flags or "enchant" in flags:
                self.implicits.append((text, flags))
            else:
                self.mods.append((text, flags))
        if not self.base:
            self.base = self.name

    @property
    def label(self):
        return SLOT_LABEL.get(self.slot, self.slot)


def _int(line):
    m = _NUM.search(line)
    return int(float(m.group(0))) if m else None


class Stage:
    """code: the Path of Building code it is from ("": a build file, which has no numbers), own: its name in there."""
    def __init__(self, title, items, code="", own=""):
        self.title, self.items, self.code, self.own = title, items, code, own


class PobBuild:
    """The build's class, level and stages (one per item set), each with its equipped items in slot order."""

    def __init__(self, code):
        root = ET.fromstring(decode(code))
        b = root.find("Build")
        self.level = int(float((b.get("level") if b is not None else 0) or 0))
        self.cls = (b.get("ascendClassName") or b.get("className") or "") if b is not None else ""
        if self.cls in ("None", "nil"):
            self.cls = b.get("className") or ""
        items = root.find("Items")
        texts = {}
        self.stages, self.active = [], 0
        if items is None:
            return
        for it in items.findall("Item"):
            texts[it.get("id")] = it.text or ""
        jewels = self._jewels(root, texts)
        sets = items.findall("ItemSet")
        if not sets:
            sets = [items]
        active = items.get("activeItemSet")
        for n, s in enumerate(sets, 1):
            title = re.sub(r"\s*\{[^}]*\}\s*", " ", s.get("title") or "").strip()     # "Early maps {2}": loadout tag
            title = title or ("Default" if len(sets) == 1 else f"Set {s.get('id') or n}")
            slots = {sl.get("name"): sl.get("itemId") for sl in s.findall("Slot")}
            got = []
            for name in SLOT_ORDER:
                iid = slots.get(name)
                if iid and iid != "0" and iid in texts:
                    got.append(PobItem(name, texts[iid]))
            got += [PobItem("Jewel", t) for t in jewels.get(title, jewels.get("", []))]
            if got:
                if s.get("id") == active:
                    self.active = len(self.stages)
                self.stages.append(Stage(title, got, code, title))

    @staticmethod
    def _jewels(root, texts):
        """{tree spec title: [jewel item texts]}: jewels sit in the passive tree, so a stage gets the jewels of the
        tree with the same title, else those of the active tree ('')."""
        out = {}
        tree = root.find("Tree")
        if tree is None:
            return out
        specs = tree.findall("Spec")
        act = tree.get("activeSpec")
        for i, sp in enumerate(specs, 1):
            js = []
            for so in sp.iter("Socket"):
                iid = so.get("itemId")
                if iid and iid != "0" and iid in texts:
                    js.append(texts[iid])
            if not js:
                continue
            out.setdefault(re.sub(r"\s*\{[^}]*\}\s*", " ", sp.get("title") or "").strip(), js)
            if str(i) == str(act or 1):
                out[""] = js
        return out

    def add(self, other, title=""):
        """Add another build's stages after these (a guide site exports one stage per code). A one-stage build
        takes the title; several keep theirs after it ("Bossing · Set 2"). A used title gets a number."""
        names = {st.title for st in self.stages}
        added = []
        for st in other.stages:
            t = (title if len(other.stages) == 1 else f"{title} · {st.title}" if title else st.title).strip()
            t = t or f"Stage {len(self.stages) + 1}"
            base, n = t, 2
            while t in names:
                t, n = f"{base} ({n})", n + 1
            names.add(t)
            self.stages.append(Stage(t, st.items, st.code, st.own))
            added.append(t)
        return added

    def stage(self, title):
        return next((s for s in self.stages if s.title == title), self.stages[self.active] if self.stages else None)


# ------------------------------------------------------------------------------------------------- build files
# The game's Build Planner files (.build, JSON: Documents/My Games/Path of Exile 2/BuildPlanner) and Mobalytics'
# "Download Build File" (a .zip with one .build per stage of the guide). A rare is its base on the first line and
# numbered stat lines ("1. +180 to maximum Life"); a unique is its name; level_interval says when it is worn.
# Weapon1 + Offhand1 are the main weapon set; Weapon2 is the second set (weapon swap)
PLANNER_SLOTS = {"Weapon1": "Weapon 1", "Offhand1": "Weapon 2", "Weapon2": "Weapon 1 Swap", "Helm1": "Helmet",
                 "BodyArmour1": "Body Armour", "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet",
                 "Belt1": "Belt", "Ring1": "Ring 1", "Ring2": "Ring 2", "Ring3": "Ring 3"}


def planner_item(slot):
    """A PobItem from one Build Planner inventory slot, or None (flasks, charms, unknown slots, empty)."""
    name = PLANNER_SLOTS.get(slot.get("inventory_id", ""))
    if not name:
        return None
    if slot.get("unique_name"):
        u = slot["unique_name"].strip()
        item = PobItem(name, f"Rarity: UNIQUE\n{u}\n{u}\nImplicits: 0")
    else:
        lines = [l.strip() for l in (slot.get("additional_text") or "").replace("\r", "").split("\n") if l.strip()]
        if not lines:
            return None
        mods = [re.sub(r"^\d+\.\s*", "", l) for l in lines[1:]]
        item = PobItem(name, "Rarity: RARE\n{0}\n{0}\nImplicits: 0\n{1}".format(lines[0], "\n".join(mods)))
    lv = slot.get("level_interval")
    item.levels = tuple(int(x) for x in lv[:2]) if isinstance(lv, (list, tuple)) and len(lv) >= 2 else None
    return item


def _stage_title(name, guide):
    """'ACT 4 - Endgame - [1.0] ED Contagion Lic' -> 'ACT 4 - Endgame' (the game cuts names at 40 letters)."""
    n = (name or "").strip()
    if " - [" in n:
        n = n[:n.rindex(" - [")]
    elif guide and " - " in n and guide[:12] in n:
        n = n[:n.rindex(" - ")]
    return n.strip() or "Stage"


class PlannerBuild(PobBuild):
    """Stages from Build Planner files: [(file name, bytes)] in order. guide = the guide's name for the header."""

    def __init__(self, files, guide=""):                       # pylint: disable=super-init-not-called
        self.level, self.cls, self.stages, self.active = 0, guide or "", [], 0
        self.link = ""
        names = set()
        for fname, raw in files:
            data = json.loads(raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw)
            self.link = self.link or data.get("link", "")
            items = [it for it in (planner_item(s) for s in data.get("inventory_slots", []) or []) if it]
            order = list(SLOT_ORDER[:2]) + ["Weapon 1 Swap"] + list(SLOT_ORDER[2:])
            items.sort(key=lambda it: order.index(it.slot) if it.slot in order else len(order))
            if not items:
                continue
            t = base = _stage_title(data.get("name") or os.path.splitext(fname)[0], guide)
            k = 2
            while t in names:
                t, k = f"{base} ({k})", k + 1
            names.add(t)
            self.stages.append(Stage(t, items))
        if not self.cls:
            self.cls = (self.link.rstrip("/").rsplit("/", 1)[-1].replace("-", " ") if self.link else "Build file")


def load_build_file(path):
    """A PlannerBuild from Mobalytics' .zip (every stage in it) or from one .build file (with the other .build files
    in its folder that come from the same guide, oldest file name order). Raises OSError / ValueError."""
    if not os.path.isfile(path):
        raise OSError(f"No such file: {path}")
    stem = os.path.splitext(os.path.basename(path))[0]
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            files = [(n, z.read(n)) for n in z.namelist() if n.lower().endswith(".build")]
        if not files:
            raise ValueError("That zip has no .build files in it.")
        return PlannerBuild(files, stem)
    raw = open(path, "rb").read()
    first = json.loads(raw.decode("utf-8-sig"))
    link = first.get("link", "")
    files = []
    folder = os.path.dirname(path)
    for n in sorted(os.listdir(folder)):
        p = os.path.join(folder, n)
        if not n.lower().endswith(".build") or not os.path.isfile(p):
            continue
        if os.path.abspath(p) == os.path.abspath(path):
            files.append((n, raw))
            continue
        try:
            other = open(p, "rb").read()
            if link and json.loads(other.decode("utf-8-sig")).get("link") == link:
                files.append((n, other))
        except (OSError, ValueError):
            continue
    title = first.get("name", stem)
    guide = title[title.index(" - [") + 3:] if " - [" in title else ""
    return PlannerBuild(files, guide)


# ------------------------------------------------------------------------------------------------- mods -> tiers
class Fam:
    """One stat family on one base: its tiers best first, each (mod id, item level, weight, [(template, [(lowest, highest) of each number])])."""

    def __init__(self, side, family, rows, names, desecrated=False):
        self.side, self.family, self.desecrated = side, family, desecrated
        self.tiers = []
        for fam, mid, lvl, w, groups in sorted(rows, key=lambda r: -r[2]):
            text = (names.get(mid) or ["", ""])[1]
            parts = []
            for p in text.split(" / "):
                parts.append((template(p), data_slots(p)))
            self.tiers.append((mid, lvl, w, parts))
        self.groups = set(itertools.chain.from_iterable(r[4] for r in rows))
        self.temps = frozenset(t for t, _sl in (self.tiers[0][3] if self.tiers else []))

    def ranges(self, temp, tier):
        """[(lowest, highest)] of each number of one of its lines at a tier (T1 = 1)."""
        return next((sl for t, sl in self.tiers[tier - 1][3] if t == temp), [])

    def span(self, temp):
        """The same over all its tiers."""
        rows = [r for r in (self.ranges(temp, i) for i in range(1, len(self.tiers) + 1)) if r]
        return [(min(r[j][0] for r in rows), max(r[j][1] for r in rows)) for j in range(min(map(len, rows)))] if rows else []

    def tier_of(self, temp, vals):
        """(tier number, above the best tier's highest roll) for the numbers of one of its lines. Each number gives the best tier whose lowest roll it reaches, and the
        line takes the worst of them: "Adds 1 to 94" is the tier that starts at 94 or less, though 1 would do for the best one."""
        tier = 1
        for j, v in enumerate(vals):
            tier = max(tier, next((i for i in range(1, len(self.tiers) + 1) for r in [self.ranges(temp, i)] if j < len(r) and v >= r[j][0] - 1e-6), len(self.tiers)))
        return tier, tier == 1 and any(v > hi + 1e-6 for v, (_lo, hi) in zip(vals, self.ranges(temp, 1)))

    def level(self, tier):
        return self.tiers[tier - 1][1] if 0 < tier <= len(self.tiers) else 0

    def depth_at(self, floor, ilvl):
        """How many of the best `floor` tiers an item of this level can roll (the Craft planner's depth)."""
        return sum(1 for _m, lvl, w, _p in self.tiers[:max(1, floor)] if lvl <= ilvl and w > 0)


class Match:
    """other: the same numbers can come from something else, too: other tiers of this stat that fit, 0 = it isn't there at all."""

    def __init__(self, fam, tier, lines, above=False, flags=(), other=()):
        self.fam, self.tier, self.lines, self.above, self.other = fam, tier, lines, above, list(other)
        self.flags = set(flags)

    @property
    def side(self):
        return self.fam.side

    @property
    def family(self):
        return self.fam.family


def families(pool_one, names, des_one=None):
    """[Fam] of one base's pool (and its Desecration pool)."""
    out = []
    for src, des in ((pool_one or {}, False), (des_one or {}, True)):
        for side in ("prefix", "suffix"):
            by = {}
            for r in src.get(side, []):
                by.setdefault(r[0], []).append(r)
            out += [Fam(side, f, rows, names, des) for f, rows in by.items()]
    return [f for f in out if f.tiers and f.temps]


def match_item(item, pool_one, names, des_one=None, slots=(3, 3)):
    """(matches, leftover lines) for one item's explicit mods. slots: (prefixes, suffixes) it can hold. Mod ids PoB saved for a crafted item win. Else the likeliest
    set of mods and tiers that gives exactly these numbers (_likeliest: '+46 to maximum Life' beside '25% increased Evasion and Energy Shield' is a life mod on top of
    the hybrid one, which has less life at that tier). Lines that no set gives, as on a guide's item from an older patch, go to the smallest set of stats that can
    come near them (_nearest)."""
    fams = families(pool_one, names, des_one)
    lines = []
    for text, flags in item.mods:
        if "rune" in flags:
            continue
        lines.append((template(text), tuple(float(x) for x in _NUM.findall(text)), text, flags))
    if item.mod_ids:
        by_id = {}
        for f in fams:
            for i, t in enumerate(f.tiers):
                by_id[t[0]] = (f, i + 1)
        got = [by_id[mid] for _s, mid in item.mod_ids if mid in by_id]
        if got and len(got) == len(item.mod_ids):
            out, used = [], set()
            for f, tier in got:
                ls = [l for l in lines if l[0] in f.temps]
                used |= {l[2] for l in ls}
                out.append(Match(f, tier, [l[2] for l in ls], False, set().union(*[l[3] for l in ls]) if ls else ()))
            return out, [l[2] for l in lines if l[2] not in used]
    temps = {}
    for t, v, text, flags in lines:
        temps.setdefault(t, []).append((v, text, flags))
    want_des = any("desecrated" in fl for _t, _v, _x, fl in lines)
    cands = [f for f in fams if f.temps <= set(temps) and (not f.desecrated or want_des)]
    parts, exact, rest = _apart(cands, temps), [], []
    for part in parts:
        sets = _sets([f for f in cands if f.temps <= part], {t: temps[t] for t in part}, slots, fams)
        (exact if sets else rest).append(sets or part)
    near = [f for f in cands if any(f.temps <= part for part in rest)]
    out = _nearest(near, {t: temps[t] for part in rest for t in part}, slots) if near else []
    left = tuple(n - sum(1 for m in out if m.side == side) for side, n in zip(("prefix", "suffix"), slots))
    got = _likeliest(exact, left)
    if got is None:                                       # more mods than it can hold: all lines at once, as few as it takes
        out, got = _nearest(cands, temps, slots), []
    for f, tier, other in got:
        mine = [temps[t][0] for t in f.temps]
        out.append(Match(f, tier, [text for _v, text, _fl in mine], False, set().union(*[fl for _v, _x, fl in mine]), other))
    out.sort(key=lambda m: (m.side != "prefix", min(item_index(item, l) for l in m.lines) if m.lines else 99))
    used = {l for m in out for l in m.lines}
    return out, [l[2] for l in lines if l[2] not in used]


def _apart(cands, temps):
    """The lines in groups that have no mod in common: each can be worked out for itself."""
    group = {t: {t} for t in temps}
    for f in cands:
        both = set().union(*[group[t] for t in f.temps])
        for t in both:
            group[t] = both
    return [set(g) for g in {frozenset(g) for g in group.values()}]


def _sets(cands, temps, slots, fams):
    """[(chance, {stat: tier})]: every set of mods that gives exactly these lines, at most `slots` prefixes and suffixes and one of each mod group. How likely one is:
    how often each of its mods is rolled, and in how many ways its rolls can add up to these numbers. [] when nothing fits, or a pattern is there twice."""
    if any(len(x) > 1 for x in temps.values()):
        return []
    want = {t: x[0][0] for t, x in temps.items()}
    total = {(side, des): sum(t[2] for f in fams if (f.side, f.desecrated) == (side, des) for t in f.tiers) or 1 for side in ("prefix", "suffix") for des in (False, True)}
    rows = []
    for f in cands:
        for i, (_mid, _lvl, w, _parts) in enumerate(f.tiers, 1):
            r = {t: f.ranges(t, i) for t in f.temps}
            if all(len(r[t]) == len(want[t]) and all(lo <= x + 1e-6 for (lo, _hi), x in zip(r[t], want[t])) for t in r):
                rows.append((f, i, r, (w or 1) / total[f.side, f.desecrated]))
    cap, order, out, seen = dict(zip(("prefix", "suffix"), slots)), sorted(want), [], set()

    def fits(got):
        return all(sum(g[2][t][j][0] for g in got if t in g[2]) - 1e-6 <= x <= sum(g[2][t][j][1] for g in got if t in g[2]) + 1e-6
                   for t in order for j, x in enumerate(want[t]))

    def add(got):
        me = frozenset((id(g[0]), g[1]) for g in got)
        if me in seen:
            return
        seen.add(me)
        first = next((t for t in order if not any(t in g[2] for g in got)), None)
        if first is None and fits(got):
            chance = math.prod(g[3] for g in got) * math.factorial(len(got))
            for t in order:
                for j, x in enumerate(want[t]):
                    chance *= _odds([g[2][t][j] for g in got if t in g[2]], x)
            out.append((chance, {g[0]: g[1] for g in got}))
        for r in rows:
            f = r[0]
            if first is not None and first not in r[2] or sum(g[0].side == f.side for g in got) >= cap[f.side]:
                continue
            if any(g[0] is f or g[0].family == f.family and g[0].side == f.side or g[0].groups & f.groups for g in got):
                continue
            if any(sum(g[2][t][j][0] for g in got if t in g[2]) + lo > want[t][j] + 1e-6 for t, v in r[2].items() for j, (lo, _hi) in enumerate(v)):
                continue
            add(got + [r])
    add([])
    return out


def _likeliest(parts, slots, sure=0.9):
    """[(stat, tier, what else it can be)] of the likeliest set for all the groups of lines together (_sets), None when they can't be on one item. A tier that is right in
    less than `sure` of the cases says what else fits (Match.other)."""
    side_of = lambda pick: (sum(f.side == "prefix" for f in pick), sum(f.side == "suffix" for f in pick))
    fit = lambda a, b: a[0] + b[0] <= slots[0] and a[1] + b[1] <= slots[1]
    best = {(0, 0): (1.0, [])}
    for part in parts:
        now = {}
        for at, (p, picks) in best.items():
            for chance, pick in part:
                n = side_of(pick)
                if fit(at, n):
                    k = at[0] + n[0], at[1] + n[1]
                    if k not in now or p * chance > now[k][0]:
                        now[k] = p * chance, picks + [pick]
        best = now
    if not best:
        return None
    picks, out = max(best.values(), key=lambda x: x[0])[1], []
    for i, (part, pick) in enumerate(zip(parts, picks)):
        others = {(0, 0): 1.0}                            # how likely each number of prefixes and suffixes is on the other lines
        for j, p in enumerate(parts):
            if j != i:
                now = {}
                for at, x in others.items():
                    for chance, q in p:
                        n = side_of(q)
                        if fit(at, n):
                            k = at[0] + n[0], at[1] + n[1]
                            now[k] = now.get(k, 0) + x * chance
                others = now
        odds = [(chance * sum(x for at, x in others.items() if fit(at, side_of(q))), q) for chance, q in part]
        whole = sum(x for x, _q in odds) or 1
        for f, tier in pick.items():
            tiers = {}
            for x, q in odds:
                tiers[q.get(f, 0)] = tiers.get(q.get(f, 0), 0) + x / whole
            out.append((f, tier, sorted(t for t, x in tiers.items() if t != tier and x >= 0.03) if tiers[tier] < sure else []))
    return out


def _nearest(cands, temps, slots):
    """[Match]: the smallest set of stats that explains most of these lines with values they can roll, or nearly."""
    best = None
    for n in range(1, min(len(cands), sum(slots)) + 1):
        for combo in itertools.combinations(cands, n):
            got = _assign(combo, temps, slots)
            if got is None:
                continue
            score = (got[0], got[3], n, got[2])         # every line explained, none over what it can roll, with the fewest mods
            if best is None or score < best[0]:
                best = (score, combo, got[1])
        if best and best[0][:2] == (0, 0) or best and best[0][0] == 0 and n >= best[0][2] + best[0][1]:          # one more mod for each line that's over may explain it
            break
    if not best:
        return []
    combo, assign = best[1], best[2]
    tiers = _tiers(combo, assign)
    return [Match(f, tiers[f][0], [assign[f][t][1] for t in f.temps], tiers[f][1], set().union(*[assign[f][t][2] for t in f.temps])) for f in combo]


def _ways(ranges, x):
    """In how many ways whole numbers in these ranges add up to x."""
    (a, b), rest = ranges[0], ranges[1:]
    if not rest:
        return int(a <= x <= b)
    if len(rest) == 1:
        c, d = rest[0]
        return max(0, min(b, x - c) - max(a, x - d) + 1)
    return sum(_ways(rest, x - v) for v in range(a, b + 1))


def _odds(ranges, x):
    """The chance that mods which roll a number in each of these ranges add up to exactly x."""
    k = 1 if all(float(v).is_integer() for r in ranges for v in (*r, x)) else 100
    whole = [(round(a * k), round(b * k)) for a, b in ranges]
    return _ways(whole, round(x * k)) / math.prod(b - a + 1 for a, b in whole)


def _tiers(combo, assign):
    """{family: (tier, above its best tier's top)}. Of all its tiers the likeliest one, by weight and roll, that can roll every number: the ranges of two tiers often
    overlap. Stats that add up in one line (the game shows the sum) are worked out together. When nothing fits, a stat of its own takes the worst tier that its numbers
    reach, stats that add up the closest ones."""
    group = {f: {f} for f in combo}
    for f in combo:
        for _v, _x, _fl, others in assign[f].values():
            joined = group[f].union(*[group[g] for g in others])
            for h in joined:
                group[h] = joined
    out = {}
    for f in combo:
        if f in out:
            continue
        fams, lines, best = [g for g in combo if g in group[f]], {}, None
        for g in fams:
            for t, (v, _x, _fl, _o) in assign[g].items():
                lines.setdefault(t, (v, []))[1].append(g)
        for pick in itertools.product(*[range(1, len(g.tiers) + 1) for g in fams]):
            tier, off, odds = dict(zip(fams, pick)), 0.0, math.prod(g.tiers[i - 1][2] or 1 for g, i in zip(fams, pick))
            for t, (v, on) in lines.items():
                for x, *rs in zip(v, *[g.ranges(t, tier[g]) for g in on]):
                    off += max(sum(a for a, _b in rs) - x, x - sum(b for _a, b in rs), 0.0) / max(1.0, x)
                    odds *= 0 if off else _odds(rs, x)
            if best is None or (round(off, 9), -odds) < best[0]:
                best = (round(off, 9), -odds), tier
        if best[0][0] and len(fams) == 1:
            got = [f.tier_of(t, v) for t, (v, _x, _fl, _o) in assign[f].items()]
            tier = max(t for t, _above in got)
            out[f] = tier, tier == 1 and any(above for _t, above in got)
            continue
        for g in fams:
            out[g] = best[1][g], best[1][g] == 1 and any(x > sum(b for _a, b in rs) + 1e-6 for t, (v, on) in lines.items() if g in on for x, *rs in zip(v, *[h.ranges(t, best[1][h]) for h in on]))
    return out


def _assign(combo, temps, slots):
    """None if these families can't all be on one item (each family once, at most `slots` prefixes and suffixes, every number within what they can roll), else (lines left
    unexplained, {family: {template: (numbers, text, flags, [other families adding to the same line])}}, lines under the lowest roll, lines over the highest). Several lines
    with one pattern go one family each, the biggest numbers to the family that rolls highest; one line with several families is their sum. A little over the top is allowed
    (a sanctified item: x1.22); a number under the lowest tier (a guide written for an older patch, or typed by hand) counts as that stat's lowest tier."""
    if any(sum(1 for f in combo if f.side == side) > n for side, n in zip(("prefix", "suffix"), slots)):
        return None
    if len({(f.side, f.family) for f in combo}) < len(combo):
        return None
    miss, below, above, out = 0, 0, 0, {f: {} for f in combo}
    for t, vals in temps.items():
        on = [f for f in combo if t in f.temps]
        if len(vals) > 1 and len(on) > len(vals):
            return None
        vals = sorted(vals, key=lambda x: -sum(x[0]))
        each = [(sorted(on, key=lambda f: -sum(hi for _lo, hi in f.span(t))), vals[0])] if len(vals) == 1 and on else \
            [([f], x) for f, x in zip(sorted(on, key=lambda f: -sum(hi for _lo, hi in f.span(t))), vals)]
        miss += len(vals) - len(each)
        for fs, (v, text, fl) in each:
            spans = list(zip(v, *[f.span(t) for f in fs]))
            if any(x > sum(hi for _lo, hi in rs) * 1.25 + 1e-6 for x, *rs in spans):
                return None
            below += any(x < sum(lo for lo, _hi in rs) - 1e-6 for x, *rs in spans)
            above += any(x > sum(hi for _lo, hi in rs) + 1e-6 for x, *rs in spans)
            for f in fs:
                out[f][t] = (v, text, fl, [g for g in fs if g is not f])
    return miss, out, below, above


def item_index(item, text):
    return next((i for i, (t, _f) in enumerate(item.mods) if t == text), 99)


def auto_ilvl(matches, floors, base_level=1):
    """(item level, the match that needs it): the lowest item level that can roll every floor tier, and never below
    the level the base drops at (an Imperial Greathelm is item level 80 at least). why None = the base decides."""
    best, why = max(1, base_level or 1), None
    for m in matches:
        lvl = m.fam.level(floors.get((m.side, m.family), m.tier))
        if lvl > best:
            best, why = lvl, m
    return best, why


# ------------------------------------------------------------------------- stats box (the game's hover box)
VIEWS = ("low", "best", "range", "build")
VIEW_LABEL = {"low": "Lowest rolls", "best": "Best rolls", "range": "Ranges", "build": "The build's item"}
QUALITY_NOTE = "Defences at 0% quality. Every number here is an estimate from the game's data."
_FLAT_DEF = {"ar": re.compile(r"^\+?(\d+(?:\.\d+)?) to Armour$"),
             "ev": re.compile(r"^\+?(\d+(?:\.\d+)?) to Evasion Rating$"),
             "es": re.compile(r"^\+?(\d+(?:\.\d+)?) to maximum Energy Shield$")}
_INC_DEF = re.compile(r"^(\d+(?:\.\d+)?)% increased (.+)$")
_DEF_WORD = {"Armour": "ar", "Evasion": "ev", "Evasion Rating": "ev", "Energy Shield": "es"}
DEF_LABEL = (("ar", "Armour"), ("ev", "Evasion Rating"), ("es", "Energy Shield"))


def base_stats_path():
    """data/PoE2_base_stats.json next to the program (inside the .exe: its unpacked folder)."""
    import sys
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "data", "PoE2_base_stats.json")


def load_base_stats(path=None):
    """{base name: {"lvl", "def": {"ar"/"ev"/"es": base value}, "req": [level, str, dex, int], "imp": [text]}}:
    data/PoE2_base_stats.json (built by tools/build_base_stats.py). {} when it's missing."""
    try:
        with open(path or base_stats_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _g(v):
    return f"{v:g}"


def _fill(text, pick):
    """Mod text with each '(lo-hi)' replaced by pick(index, lo, hi)."""
    n = itertools.count()
    return _RANGE.sub(lambda m: pick(next(n), float(m.group(1)), float(m.group(2))), text)


def tier_lines(fam, floor, ilvl, names, view):
    """One planner stat's lines as the game writes them: 'low' = the worst accepted tier's lowest roll, 'best' = the
    best tier this item level can roll at its highest, 'range' = from one to the other."""
    k = max(1, min(int(floor or 1), len(fam.tiers)))
    allowed = [t for t in fam.tiers[:k] if t[1] <= ilvl and t[2] > 0]
    worst, best = (allowed[-1], allowed[0]) if allowed else (fam.tiers[k - 1], fam.tiers[k - 1])
    wt, bt = (names.get(worst[0]) or ["", ""])[1], (names.get(best[0]) or ["", ""])[1]
    return text_lines(wt, bt, view)


def text_lines(wt, bt, view):
    """Game lines from a worst and a best mod text with '(lo-hi)' ranges, for a view (see tier_lines)."""
    if view == "best":
        text = _fill(bt, lambda i, lo, hi: _g(hi))
    elif view == "range":
        his = [float(m.group(2)) for m in _RANGE.finditer(bt)]
        text = _fill(wt, lambda i, lo, hi: f"({_g(lo)}-{_g(his[i] if i < len(his) else hi)})"
                     if (his[i] if i < len(his) else hi) != lo else _g(lo))
    else:
        text = _fill(wt, lambda i, lo, hi: _g(lo))
    return [p.strip() for p in text.split(" / ") if p.strip()]


def defences(base_def, lines):
    """{"ar"/"ev"/"es": (value, changed by a mod)} for a base's own defences with these mod lines:
    (base + flat) x (1 + increased%), at 0% quality, rounded. Only defences the base has count (they're local)."""
    flat, inc = {k: 0.0 for k in base_def}, {k: 0.0 for k in base_def}
    for line in lines:
        line = line.strip()
        for k, rx in _FLAT_DEF.items():
            m = rx.match(line)
            if m and k in flat:
                flat[k] += float(m.group(1))
        m = _INC_DEF.match(line)
        if m:
            words = re.split(r", | and ", m.group(2))
            keys = [_DEF_WORD.get(w) for w in words]
            if words and all(keys):
                for k in keys:
                    if k in inc:
                        inc[k] += float(m.group(1))
    return {k: (int((v + flat[k]) * (1 + inc[k] / 100) + 0.5), bool(flat[k] or inc[k])) for k, v in base_def.items()}


def stats_box(base, cls, base_stats, rows, ilvl, view, names, item=None, title=None):
    """What the game's hover box would show for this item. rows: [("tier", Fam, floor)] for stats with tiers,
    [("text", game text with ranges, kind)] for others (kind "essence", "desecrated"...). view: VIEWS; "build"
    shows the build's own item. Returns {title, base, cls, view, props [(label, value, changed)], req, ilvl,
    implicits [(text, kind)], mods [(text, kind)], quality_note}; mod kind is "mod" for a normal stat."""
    info = base_stats.get(base) or {}
    implicits, mods = [], []
    if view == "build" and item is not None:
        for text, flags in item.implicits:
            implicits.append((text, "rune" if "rune" in flags else "enchant" if "enchant" in flags else "implicit"))
        for text, flags in item.mods:
            kind = next((k for k in ("crafted", "fractured", "desecrated", "rune", "corrupted") if k in flags), "mod")
            if kind == "rune":                   # a socketed rune's line sits above the mods, as in the game
                implicits.append((text, "rune"))
            else:
                mods.append((text, "essence" if kind == "crafted" else kind))
        title, ilvl = title or item.name, item.ilvl or ilvl
    else:
        implicits = [(t, "implicit") for t in info.get("imp", [])]
        for row in rows:
            if row[0] == "tier":
                mods += [(t, "mod") for t in tier_lines(row[1], row[2], ilvl, names, view)]
            else:                                   # ("text", worst text, kind[, best text])
                mods += [(t, row[2]) for t in text_lines(row[1], row[3] if len(row) > 3 else row[1], view)]
    props = []
    if info.get("def"):
        lines = [t for t, _k in implicits + mods]
        if view == "range" and not (view == "build" and item is not None):
            lo = defences(info["def"], [_fill(t, lambda i, a, b: _g(a)) for t in lines])
            hi = defences(info["def"], [_fill(t, lambda i, a, b: _g(b)) for t in lines])
            for k, label in DEF_LABEL:
                if k in lo:
                    v = str(lo[k][0]) if lo[k][0] == hi[k][0] else f"{lo[k][0]}-{hi[k][0]}"
                    props.append((label, v, lo[k][1] or hi[k][1]))
        else:
            got = defences(info["def"], lines)
            props = [(label, str(got[k][0]), got[k][1]) for k, label in DEF_LABEL if k in got]
    return {"title": title or "", "base": base, "cls": cls, "view": view, "props": props,
            "req": req_text(info.get("req")), "ilvl": ilvl, "implicits": implicits, "mods": mods,
            "quality_note": QUALITY_NOTE if props else ""}


# ------------------------------------------------------------------------- craft or buy, and the save-up total
MIN_SELLERS = 3        # fewer sellers than this isn't a market price (CLAUDE.md: one seller isn't a market)
SANCTIFY = ("needs Sanctify (Omen of Sanctification + Divine Orb: every mod x0.78-1.22, then the item is locked), "
            "a gamble: the plan aims for T1")


def craft_known(p):
    """A craft estimate with every currency and the base priced."""
    return bool(p) and p.get("craft") is not None and not p.get("unknown")


def buy_known(p):
    return bool(p) and p.get("buy") is not None and p.get("sellers", 0) >= MIN_SELLERS


COUNTING = "25 Dec 2026"          # part of every saved price: a new date when prices are worked out another way, and the old ones are asked for again


def upgrade_known(p):
    """Crafting on the item of an earlier stage, with everything it takes priced."""
    up = (p or {}).get("up")
    return bool(up) and up.get("cost") is not None and not up.get("unknown")


def item_choice(p):
    """("craft", "buy" or "upgrade", cost in Divine Orbs) for the cheapest known way to get one item, or (None, None). A craft
    with an unpriced part costs at least its priced part, so a market price below that still wins."""
    ways = [(p["craft"], "craft")] if craft_known(p) else []
    if buy_known(p) and (ways or p.get("craft") is None or p["buy"] <= p["craft"]):
        ways.append((p["buy"], "buy"))
    if upgrade_known(p):
        ways.append((p["up"]["cost"], "upgrade"))
    if not ways:
        return None, None
    cost, how = min(ways)
    return how, cost


def save_up(rows):
    """What a stage costs. rows: [(label, price dict or None, done)]; a price dict has craft and bad (9 in 10
    crafts cost less) in Divine Orbs, unknown (unpriced currencies or base), uses {currency: count}, buy and
    sellers. Done items are left out. An item with no known price is listed in unknown and never counted as 0.
    An upgrade of an earlier stage's item (up) counts only the extra work: that item is paid in its own stage.
    Returns {mix, mix_bad, buy_in_mix, currencies, craft_all: (div, unknown labels), buy_all, unknown, done, upgrades: [(label, stage)]}."""
    out = {"mix": 0.0, "mix_bad": 0.0, "buy_in_mix": 0.0, "currencies": {}, "unknown": [], "done": [], "swingy": [], "upgrades": []}
    ca, cu, ba, bu = 0.0, [], 0.0, []
    for label, p, done in rows:
        if done:
            out["done"].append(label)
            continue
        if craft_known(p):
            ca += p["craft"]
        else:
            cu.append(label)
        if buy_known(p):
            ba += p["buy"]
        else:
            bu.append(label)
        how, cost = item_choice(p)
        if how is None:
            out["unknown"].append(label)
        elif how == "buy":
            out["mix"] += cost
            out["mix_bad"] += cost
            out["buy_in_mix"] += cost
        else:
            way = p["up"] if how == "upgrade" else p
            if how == "upgrade":
                out["upgrades"].append((label, way["stage"]))
            out["mix"] += cost
            if way.get("bad") is None:           # no 9-in-10 cost: too swingy to bound, said so, never the average
                out["swingy"].append(label)
            else:
                out["mix_bad"] += way["bad"]
            for n, c in (way.get("uses") or {}).items():
                out["currencies"][n] = out["currencies"].get(n, 0) + c
    out["craft_all"], out["buy_all"] = (ca, cu), (ba, bu)
    return out


def corrupted_implicit(item, base_implicits):
    """True when a corrupted item's implicit isn't the base's own (a corruption added or changed it)."""
    if not item.corrupted:
        return False
    own = {template(t) for t in base_implicits or []}
    return any("corrupted" in f or template(t) not in own for t, f in item.implicits
               if "rune" not in f and "enchant" not in f)


def warnings(item, matches, leftovers, implicit_corrupted=False, slots=(3, 3)):
    """Plain warnings for one build item: what crafting can't promise, and stat sets no rare can hold."""
    out = []
    if implicit_corrupted:
        out.append("Its implicit comes from a corruption: it can't be guaranteed.")
    high = [m for m in matches if m.above]
    if high:
        out.append(f"{len(high)} stat{'s' if len(high) != 1 else ''} rolled above the best tier: that "
                   + SANCTIFY + ".")
    if item.sanctified:
        out.append("The build's item is sanctified: its numbers can be higher than crafting gives.")
    for side, cap in zip(("prefix", "suffix"), slots):
        n = sum(1 for m in matches if m.side == side)
        if n > cap:
            out.append(f"{n} {side}es: a rare holds {cap}. These can't all be on one item: untick one.")
    groups = {}
    for m in matches:
        for g in m.fam.groups:
            groups.setdefault(g, []).append(m)
    if any(len({id(x.fam) for x in ms}) > 1 for ms in groups.values()):
        out.append("Two of these stats share a mod group, so only one can roll: untick one.")
    return out + ([open_tiers(matches)] if open_tiers(matches) else [])


def open_tiers(matches):
    """What the numbers on the item leave open, in words: "" when every tier is clear. Two mods can add up to one line, and the game shows only the sum."""
    out, on = [], collections.Counter(l for m in matches for l in m.lines)
    for m in matches:
        if m.other:
            own, shared = [l for l in m.lines if on[l] == 1], [l for l in m.lines if on[l] > 1]
            name = " and ".join([f'"{l}"' for l in own] + [f'a part of "{l}"' for l in shared])
            tiers = [f"T{t}" for t in m.other if t]
            fit = " or ".join(filter(None, [", ".join(tiers[:-1]), "".join(tiers[-1:])])) + (" fits too" if len(tiers) == 1 else " fit too") if tiers else ""
            out.append(f"{name}: T{m.tier} ({', '.join(filter(None, [fit, 'it can also come from other stats' if 0 in m.other else '']))})")
    return "The numbers don't say for sure which tiers these are, so the likeliest are taken: " + "; ".join(out) + "." if out else ""


def upgrade_map(stages, wants):
    """Which item of an earlier stage can be kept and crafted on for a later one: {id(later item): (earlier stage's title, earlier item)}.
    stages: [(title, [items])] in order; wants(item): the stats the planner knows on it, a set. It has to be the same base (crafting never
    changes that), a rare that isn't corrupted, and enough of it has to stay: half its stats, or all of them. One item becomes at most one
    other. The latest stage before counts first (that is the item the player has by then), then the most shared stats."""
    out, used = {}, set()
    for i, (_title, items) in enumerate(stages):
        pairs = []
        for back, (title, old) in enumerate(reversed(stages[:i])):
            for e in old:
                if e.rarity != "rare" or getattr(e, "corrupted", False) or id(e) in used:
                    continue
                for it in items:
                    if it.rarity == "rare" and it.base == e.base:
                        have, both = wants(e), wants(it) & wants(e)
                        if both and 2 * len(both) >= len(have) and (len(both) >= 2 or both == have):
                            pairs.append((back, -len(both), len(pairs), it, title, e))
        for _back, _n, _k, it, title, e in sorted(pairs, key=lambda x: x[:3]):
            if id(it) not in out and id(e) not in used:
                out[id(it)] = (title, e)
                used.add(id(e))
    return out


def upgrade_cost(r, worth, name, base="base"):
    """What crafting an earlier item on costs, from a route search that started with it (its base price: worth, what one of them costs in
    Divine Orbs, None when unknown). The item itself is paid in its own stage, so it is taken off once; when the craft goes wrong another one
    is needed, and that counts. base: the item's name in the search (poe2_guide.BASE). {cost, bad (9 in 10 cost less, None: too swingy), unknown, uses, again: how many more of them on average}."""
    if r is None or not r.done:
        return {"cost": None, "bad": None, "unknown": [], "uses": {}, "again": 0}
    again = max(0.0, r.per_item(base) - 1)
    bad = r.pct_cost(0.9)
    uses = {n: r.per_item(n) for n, c in r.uses.items() if c and n != base}
    unknown = sorted(n for n in r.cost_unknown if n != base)
    if again:
        uses[f"{name} (another one)"] = again
        if worth is None:
            unknown.append(f"another {name}")
    return {"cost": max(0.0, r.mean_cost() - (worth or 0.0)), "bad": max(0.0, bad - (worth or 0.0)) if bad != float("inf") else None,
            "unknown": unknown, "uses": uses, "again": again}


def later_stage_note(build, stage_title, item):
    """'Late maps has the same base and stats' when a later stage wants this item again (one craft covers both)."""
    titles = [s.title for s in build.stages]
    if stage_title not in titles:
        return ""
    fams = {template(t) for t, _f in item.mods}
    for st in build.stages[titles.index(stage_title) + 1:]:
        for other in st.items:
            if other.base == item.base and other.rarity == item.rarity == "rare" and \
                    {template(t) for t, _f in other.mods} == fams and fams:
                return f"{st.title} wants the same base and stats: one craft can cover both."
    return ""
