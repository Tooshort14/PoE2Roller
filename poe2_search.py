"""
The app's search texts in the language of the game (no GUI). The stash search goes by the words on the item, so a Korean game needs Korean ones.

poe2_tools makes them for English: there the words that tell a stat from the others stand behind its number. In Korean, Japanese, Spanish, Portuguese
or Thai they often stand before it. So here any piece before the number and any piece behind it are tried, and the shortest pair wins that nothing else
on an item of that type has: no other stat, nothing that only an essence, a Vaal Orb or the Well of Souls brings, and no line of a base. The words are
the game's own (poe2_lang_mods: every mod's lines, as its files have them). A piece keeps the letters as the item has them: nobody has tried whether
the search box takes small letters for large ones outside of a-z.

The player's own text (My regex) goes the other way: the app knows the game's mods in English, so poe2_regex asks about English lines, and Asked looks
whether the text finds what the game writes there.
"""
import copy
import os
import re
import unicodedata

import poe2_affixes as AX
import poe2_lang as LN
import poe2_regex as RX
import poe2_tools as TL
import poe2_voice as VO

LM = LN.LM                                                     # poe2_lang_mods
_NUM = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)|(-?\d+(?:\.\d+)?)")
NO_SPACES = ("日本語", "繁體中文", "ไทย")                         # words aren't kept apart there: a piece can start anywhere
FULL = 60                                                      # letters: longer lines are only tried in pieces of up to PIECE
PIECE = 14
SIDES = ("prefix", "suffix")


def plain(text):
    """Words as a regex. Odd spaces (French has narrow ones) become a dot."""
    return re.sub(r"[\u00a0\u202f\u2009]", ".", re.sub(r"([.^$*+?{}\[\]\\|()])", r"\\\1", text))


def _low(text):
    return text.casefold()


def _mark(text, i):
    """Is the sign there one that stands on the letter before it (Thai)? A piece never starts with one or leaves one behind."""
    return i < len(text) and unicodedata.category(text[i]).startswith("M")


def _key(line):
    """A line's words, with a # for each number."""
    return _low(_NUM.sub("#", line))


def _has(line, a, b, start):
    """Does the line have piece a (start: right at its start) and somewhere behind it piece b?"""
    if start:
        return line.startswith(a) and b in line[len(a):]
    _before, found, rest = line.partition(a)
    return bool(found) and b in rest


class _Place:
    """A number of a mod's line: the words before and behind it, with a # for the line's other numbers."""

    def __init__(self, line, m):
        self.low, self.high = (m.group(1), m.group(2)) if m.group(1) else (m.group(3),) * 2
        self.rolls = bool(m.group(1))
        self.before, self.after = _NUM.sub("#", line[:m.start()]), _NUM.sub("#", line[m.end():])
        self.key = (_low(self.before), _low(self.after))

    def reaches(self, least):
        """Can this number be found by a search for `least` or more? "6.41" can by one for 41: its last digits look like it."""
        return "." in self.low + self.high or max(abs(float(self.low)), abs(float(self.high))) >= least


class _Other:
    """What else a text finds, beside the stats in the app's lists (Family has label() too)."""
    affix = family = ""

    def __init__(self, text):
        self.text = text

    def label(self):
        return self.text


def _rolled(line):
    """A mod's line as an item has it, at its highest roll: "(5-9)" -> "9(5-9)"."""
    return _NUM.sub(lambda m: f"{m.group(2)}{m.group(0)}" if m.group(1) else m.group(0), line)


def places(line):
    return [_Place(line, m) for m in _NUM.finditer(line)]


def native(folder, language, extra, pool, vaal=None, essences=None, learned=None):
    """The Native for a language of the game, or None when a file with its words isn't there. folder: the app's data."""
    words = LN.words(folder, language, learned)
    return Native(language, words, extra, pool, vaal, essences) if words and words.names else None


class Native:
    """Search texts in one language, with the same functions as poe2_tools has for English. words: poe2_lang.Words. The app's mods: extra
    (poe2_affixes.ModExtra), pool (poe2_affixes.ModPool), vaal (poe2_vaal.Corruption), essences (poe2_guide.load_essences)."""

    def __init__(self, language, words, extra, pool, vaal=None, essences=None):
        self.language, self.words, self.extra, self.pool, self.enchants, self.essences = language, words, extra, pool, vaal, essences or {}
        turned = lambda t: re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda k: "(%s-%s)" % tuple(sorted(k.groups(), key=float)), t)
        self.names = {i: [m[0], turned(m[1]), ""] for i, m in words.names.items()}              # as poe2_affixes.ModExtra.names
        self._texts, self._mods, self._spots, self._best, self._called, self._above, self._twins, self._seen, self._rows = {}, {}, {}, {}, {}, {}, {}, {}, {}
        turn = lambda d: {there: here for here, there in d.items()}                                # English to this language
        self.kinds, self.flags, self.tags, self._fixed, self._classes = map(turn, (words.d["kinds"], words.d["flags"], words.d["tags"], words.d["lines"], words.types))
        self._label = {**turn(words.d["labels"]), **turn(words.d["top"])}                             # "Rarity:" and "Item Rarity:" can be the same word here
        self._rarity = turn(words.d["rarity"])
        self._labels = [p for label in words.d["labels"] for p in places(label + " 5")]          # "방어도: 5": every such item has those lines
        self.maps = {kind: Maps(self, kind, rows) for kind, rows in extra.maps.items()}

    def lines(self, mod):
        return self.names.get(mod, ("", ""))[1].split(" / ")

    def _places(self, mod):
        if mod not in self._spots:
            self._spots[mod] = [p for line in self.lines(mod) for p in places(line)]
        return self._spots[mod]

    def _tiers(self, cls):
        """The numbers in the lines above the mods of an item type: '{ 접두어 속성 부여 "건강한" (등급: 5) }'."""
        if cls not in self._above:
            heads = {self.head(i, side, "", 5) for i in self.on(cls) for side in SIDES if self.words.names[i][2] == side}
            self._above[cls] = [p for head in heads for line in head.split("\n") for p in places(line)]
        return self._above[cls]

    def _shown(self, mod):
        """[(a line of the mod at its highest roll, its words)]."""
        if mod not in self._best:
            self._best[mod] = [(_rolled(line), _key(line)) for line in self.lines(mod)]
        return self._best[mod]

    def called(self, mod):
        """What the app's pages call a mod: its English line with a # for each number."""
        if mod not in self._called:
            self._called[mod] = _NUM.sub("#", self.words.names.get(mod, ("",) * 4)[3])
        return self._called[mod]

    def on(self, cls):
        """{mod id: does an orb bring it?} of all that can be on an item of this type. False: what only the Well of Souls, a Bloodmark, a Vaal Orb or an
        essence brings, and the lines its bases have themselves."""
        if cls not in self._mods:
            P, X = self.pool, self.extra
            ids = lambda pools: {r[1] for p in {id(p): p for p in pools}.values() for side in SIDES for r in p.get(side, ())}
            rolls = ids([*P.data.get(cls, {}).values(), *P.rune_pools.get(cls, {}).values()])
            more = ids(X.des_pools.get(cls, {}).values()) | set(self.enchants.pool(cls)[0] if self.enchants else ())
            more |= {r[1] for key in set(X.blood_bases.get(cls, {}).values()) for r in X.blood_pools.get(key, ())}
            more |= {r[1] for e in self.essences.values() for r in (e.get("classes") or {}).get(cls, ())}
            own = P.own_mods(cls)
            more |= {i for i, m in self.words.names.items() if m[2] == "implicit" and m[3] in own}
            self._mods[cls] = {i: i in rolls for i in sorted(rolls | more) if i in self.names}
        return self._mods[cls]

    # ---------- pieces of a line ----------
    def _pieces(self, text, least=2, number=False):
        """[(what it costs, a piece of the text)]: whole words where the language has spaces, else any letters in a row. The text has a # for each number.
        number: also with the number behind or before it ("피해 #" isn't in "피해가 #", "# de Dextérité" isn't in "# de Force et de Dextérité")."""
        out, parts = {}, text.split("#")
        for n, part in enumerate(parts):
            if self.language in NO_SPACES:
                starts, stops = range(len(part)), range(1, len(part) + 1)
            else:
                starts, stops = ([getattr(m, end)() for m in re.finditer(r"\S+", part)] for end in ("start", "end"))
            spans = [("", i, j, "") for i in starts for j in stops if least <= j - i <= (PIECE if self.language in NO_SPACES else FULL)]
            if number and n < len(parts) - 1:
                spans += [("", i, len(part), "#") for i in starts if least <= len(part) - i <= FULL]
            if number and n:
                spans += [("#", 0, j, "") for j in stops if least <= j <= FULL]
            for front, i, j, back in spans:
                piece = part[i:j]
                if (front or not piece.startswith(" ")) and (back or not piece.endswith(" ")) and '"' not in piece and re.search(r"\w", piece) \
                        and not _mark(part, i) and not _mark(part, j):
                    out.setdefault(front + piece + back, len(self._written(front + piece + back)))
        return sorted((cost, piece) for piece, cost in out.items())

    @staticmethod
    def _written(piece, digit="\\d"):
        """A piece as a regex. On an item a number can end with its range: "12(10-15) de Dextérité"."""
        return "[\\d)]" * (piece.startswith("#") and piece != "#") + plain(piece.strip("#")) + digit * piece.endswith("#")

    # ---------- gear ----------
    def stat_regex(self, fam, tiers, families=()):
        """The search text for a stat at these tiers, or None when it has no number."""
        key = (fam.cls, fam.affix, fam.family, tuple(tiers))
        if key not in self._texts:
            self._texts[key] = self._stat_regex(fam, tiers)
        return self._texts[key]

    def _mine(self, fam):
        """The mods of a stat, all its tiers."""
        return {r["Mod ID"] for r in fam.rows(fam.tier_names())} | set(self.pool.tiers_of(fam))

    def _stat_regex(self, fam, tiers):
        rows = fam.rows(tiers)
        if not rows:
            return None
        english, own = [self.extra.names.get(r["Mod ID"], ("", r["Mod"]))[1].split(" / ") for r in rows], self._mine(fam)
        below = [(self.lines(i), self.extra.names[i][1].split(" / ")) for i in own - {r["Mod ID"] for r in rows} if i in self.extra.names]        # the other tiers
        others = [(p, rolls) for i, rolls in self.on(fam.cls).items() if i not in own for p in self._places(i)] + [(p, True) for p in self._labels + self._tiers(fam.cls)]
        best = None
        for li in range(len(english[0])):
            slot = 1 if "# to #" in AX.template(english[0][li]) else 0               # "Adds 1 to 202 Lightning Damage": the second number tells tiers apart
            mine = [self._place(self.lines(r["Mod ID"]), e, li, slot) for r, e in zip(rows, english)]
            if not all(mine) or len({AX.template(e[li]) for e in english if li < len(e)}) != 1:
                continue
            got = self._regex([m[0] for m in mine], others + [(x, True) for m in mine for x in m[1]])
            least = min(abs(float(x)) for m in mine for x in (m[0].low, m[0].high))
            lower = [self._place(lines, e, li, slot) for lines, e in below]                    # "Removes 15% ... when used" is the same at every tier
            got = (sum(1 for x in lower if x and x[0].reaches(least)), *got)
            if best is None or got < best:
                best = got
        return best[-1] if best else None

    @staticmethod
    def _place(lines, english, li, slot):
        """(the number the search asks for, the other numbers of that line) on a mod's own lines, by the English line and its number."""
        numbers = places(english[li]) if li < len(english) else []
        if len(numbers) <= slot:
            return None
        want = numbers[slot]
        for line in ([lines[li]] if len(lines) == len(english) else []) + lines:
            here = places(line)
            for p in here:
                if (p.low.lstrip("-"), p.high.lstrip("-")) == (want.low.lstrip("-"), want.high.lstrip("-")) and (len(here) <= slot or slot == 0 or p is here[slot]):
                    return p, [x for x in here if x is not p]
        return None

    def _regex(self, mine, others):
        """((how many stats that an orb brings it finds as well, how many lines at all), its length, the regex) for one line of a stat. mine: its number in
        each tier. others: [(a number of another line, or another one of this line, does an orb bring it?)]."""
        rolls, minus = all(p.rolls for p in mine), all(p.low.startswith("-") for p in mine)
        decimal = any("." in p.low + p.high for p in mine)
        lowest = min(min(abs(float(p.low)), abs(float(p.high))) for p in mine)
        number = "-" * minus + TL.num_ge_dec(lowest).replace("\\.", "[.,]") + ("[\\d.,]*" if decimal and rolls else "") + ("\\(" if rolls else "")
        rest = {}
        for p, orb in others:
            if (p.rolls or not rolls) and (orb or p.reaches(lowest)):              # "4(" is never a number without a range
                rest[p.key] = rest.get(p.key, False) or orb
        often = sum(1 << n for n, orb in enumerate(rest.values()) if orb)
        sure = rolls and not decimal                                    # else what stands in front of the number has to keep out the middle of another one
        text, after = mine[0].before, mine[0].after

        def cheapest(options, whole):
            """{which other numbers it finds as well: (cost, regex)}. options: [(cost, regex, test)]. whole: the test for all the words there are: nothing finds
            fewer, so there the search is over."""
            hits = lambda test: sum(1 << n for n, k in enumerate(rest) if test(k))
            out, least = {}, hits(whole)
            for cost, rx, test in sorted(options, key=lambda x: x[:2]):
                also = hits(test)
                out.setdefault(also, (cost, rx))
                if also == least:
                    break
            return out
        heads = [(0, "", lambda k: True)] if sure else []
        if not text:
            heads.append((1, "^", lambda k: not k[0]))
        else:
            for k in range(1, len(text.split("#")[-1]) + 1):
                end = text[-k:]
                cut = self.language not in NO_SPACES and k < len(text) and re.match(r"\w", end) and re.match(r"\w", text[-k - 1])
                if not end.startswith(" ") and '"' not in end and not _mark(end, 0) and all(p.before.endswith(end) for p in mine):
                    heads.append((len(plain(end)) + 1.5 * bool(cut), plain(end), lambda k, low=_low(end): k[0].endswith(low)))
            if "#" not in text and all(p.before == text for p in mine):
                heads.append((len(plain(text)) + 1, "^" + plain(text), lambda k: k[0] == _low(text)))
            near = "" if sure else plain(text[-1:]) if text[-1:].strip() else "\\s"
            if sure or all(p.before.endswith(text[-1:]) for p in mine):
                for cost, piece in self._pieces(text):
                    if all(piece in p.before for p in mine):
                        heads.append((cost + 2 + len(near), plain(piece) + ".*" + near, lambda k, low=_low(piece): low in k[0]))
        tails = [(0, "", lambda k: True)] + [(cost + 2, ".*" + plain(piece), lambda k, low=_low(piece): low in k[1])
                                             for cost, piece in self._pieces(after) if all(piece in p.after for p in mine)]
        left, right = cheapest(heads, lambda k: k[0] == _low(text)), cheapest(tails, lambda k: _low(after) in k[1])
        count = lambda bits: bin(bits).count("1")
        got = min((count(a & b & often), count(a & b), ca + cb, ra, rb) for a, (ca, ra) in left.items() for b, (cb, rb) in right.items())
        return got[:2], got[2], got[3] + number + got[4]

    def also_finds(self, rx, fam, families):
        """The other stats of the item type that this text can light up, too, and what only an essence, the Well of Souls or a base brings, where the words
        aren't the stat's own."""
        own, find = self._mine(fam), re.compile(rx, re.I).search
        out = [f for f in families if f is not fam and any(find(line) for r in f.rows(AX.TIERS) for line, _words in self._shown(r["Mod ID"]))]
        known = [*own, *(r["Mod ID"] for f in out for r in f.rows(AX.TIERS))]
        said, named = {words for i in known for _line, words in self._shown(i)}, set(map(self.called, known))
        for i in self.on(fam.cls):
            if i not in own and self.called(i) not in named and any(words not in said and find(line) for line, words in self._shown(i)):
                named.add(self.called(i))
                out.append(_Other(self.called(i)))
        return out

    # ---------- a line by its words ----------
    def vaal(self, wanted, cls):
        """(the search text for some Vaal enchantments of an item type, by their words; [what else it finds]). wanted: mod ids."""
        others = {words: (i, line) for i in self.on(cls) for line, words in self._shown(i)}
        above = [n for i in self.on(cls) for n in self.names[i][0].split("|") if n]           # the line above a mod is searched, too: its name and the words behind it
        others.update({_key(x): ("", x) for x in [*self.words.d["labels"], *self.words.d["lines"], *(t + "," for t in self.words.d["tags"]), *above]})
        out, also, named = [], {}, {"", *map(self.called, wanted)}
        for i in wanted:
            mine = {words for _line, words in self._shown(i)}
            rest = [x for x in others if x not in mine]
            _n, _cost, rx = min(self.snippet([x], rest) for x in self.lines(i))
            out.append(rx)
            find = re.compile(rx, re.I).search
            also.update({self.called(mod): 1 for mod, line in map(others.get, rest) if self.called(mod) not in named and find(line)})
        return TL.join_groups(["|".join(dict.fromkeys(out))]), list(also)

    def snippet(self, forms, others):
        """(how many of the others it finds as well, its length, the shortest regex that finds a line by its words). forms: how the line can be, at each
        tier. others: lines it must not find, in small letters and with a # for each number."""
        digit = "-?\\d" if any(m.group(0).lstrip("(").startswith("-") for f in forms for m in _NUM.finditer(f)) else "\\d"
        forms, best = [_NUM.sub("#", f) for f in forms], (len(others) + 1, 0, "")
        first, _number, last = forms[0].partition("#")
        for least in (3 if self.language in ("日本語", "繁體中文") else 4, 2, 1, 0):          # "힘 +#" is all there is of Strength
            if least:
                pieces = self._pieces(forms[0], least, number=True)
                ways = [(c, x, "", False) for c, x in pieces] + [(c + 1, x, "", True) for c, x in pieces if forms[0].startswith(x) and x[0] != "#"]
            else:                                      # one isn't enough: "물리 피해.*증가" for "물리 피해 #% 증가" beside "물리 피해 #~# 추가"
                pieces = self._pieces(first)
                heads = [(c, x, False) for c, x in pieces] + [(c + 1, x, True) for c, x in pieces + [(len(plain(first)) + 2, first + "#")] if forms[0].startswith(x)]
                ways = [(ca + cb + 2, a, b, start) for ca, a, start in heads for cb, b in self._pieces(last)]
            for cost, a, b, start in sorted(ways):
                if all(_has(f, a, b, start) for f in forms):
                    low = _low(a), _low(b), start
                    hits = sum(_has(o, *low) for o in others)
                    if hits < best[0]:
                        best = hits, cost, "^" * start + self._written(a, digit) + (".*" + self._written(b)) * bool(b)
                    if not hits:
                        return best
        return best

    # ---------- mods by their names ----------
    def light_text(self, pool, wants):
        """poe2_voice.light_text in this language: what it can't look for and what it lights up for as well are the app's own, English words."""
        return VO.light_text({i: (m[0], m[3]) for i, m in self.words.names.items()}, pool, wants, self.around)

    @property
    def around(self):
        """What stands before and behind a mod's name in the line above it, as two regexes: '{ 접두어 속성 부여 "건강한" (등급: 1) }'."""
        if self.language == "Français":                                 # { Préfixe : « Sain » (Palier : 1) }, with odd spaces
            return r":\W\W+", r"\W\W+\("
        same = os.path.commonprefix([k[::-1] for k, v in self.words.d["kinds"].items() if v in ("Prefix Modifier", "Suffix Modifier")])[::-1]
        n = next(n for n in range(1, len(same) + 1) if not _mark(same, len(same) - n))
        return plain(same[-n:]) + " .", r". .*\(" if self.language == "Español" else r". \("          # { Mod. de prefijo "Sano" fracturado (Grado: 1) }


    # ---------- My regex: the lines of the mods and items the app has in English, as the game writes them
    def _same(self, mod, line):
        """The line a mod has here for its English one. Two of its lines there can be one here: that one goes with the first, and the other has "". One
        there can be two here: both, one below the other."""
        if mod not in self._twins:
            there, here = self.words.names.get(mod, ("",) * 4)[3].split(" / "), self.lines(mod)
            self._twins[mod] = dict(zip(there, here[:len(there) - 1] + ["\n".join(here[len(there) - 1:])]))
        twins = self._twins[mod]
        return twins[line] if line in twins else next((here for there, here in twins.items() if _key(there) == _key(line)), "")

    def rolls(self, mod, line, most=RX._MAX_ROLLS):
        """poe2_regex._rolls: the English line and its numbers, but how it can be on an item is in the game's words."""
        def span(m):
            return sorted(abs(float(x)) for x in (m.group(1), m.group(2)) if x) or [float(m.group(0))] * 2
        here, numbers = self._same(mod, line), list(RX._ANY_NUM.finditer(line))
        there, at = [(k, span(m), here[m.end():].lstrip()[:1] == "%") for k, m in enumerate(RX._ANY_NUM.finditer(here))], []
        for m in numbers:                                              # which number here is this one? None: it is a word here ("an additional Arrow")
            best = min((x for x in there if x[1] == span(m)), key=lambda x: (x[2] != (line[m.end():].lstrip()[:1] == "%"), x[0]), default=None)
            at.append(best and best[0])
            if best:
                there.remove(best)
        fixed, minus = [m.group(1) or m.group(0) for m in numbers], ["-" * (m.group(1) or "").startswith("-") for m in numbers]
        said = lambda text: _Said(text + "\n" + _POINT.sub(",", text) if _POINT.search(text) else text)
        return RX._ANY_NUM.sub("#", line), [(tuple(fixed[i] if k is None else minus[i] + combo[k].lstrip("-") for i, k in enumerate(at)), said(a), said(b))
                                            for combo, a, b in (RX._rolls(here, most)[1] if here else [((), "", "")])]

    def _line_above(self, kind, name="", tier="", tags=""):
        """{ 접두어 속성 부여 "건강한" (등급: 1) — 생명력 }, in French { Préfixe : « Sain » (Palier : 1) — Vie }"""
        french, tags = self.language == "Français", [self.tags[t] for t in tags.split(", ") if t in self.tags]
        return (f"{{ {kind}" + (f" : « {name} »" if french else f' "{name}"') * bool(name) + f" ({self.words.d['tier']}{tier})" * bool(tier)
                + f" — {', '.join(tags)}" * bool(tags) + " }")

    def head(self, mod, side, _name, tier, tags=""):
        """poe2_regex._head: the line above a mod. A name can have several forms ("Gesunder|Gesunde")."""
        return _Said("\n".join(self._line_above(self.kinds[side.title() + " Modifier"], n, tier, tags) for n in self.names.get(mod, ("",))[0].split("|")))

    def named(self, mod, _name, tags):
        """The same without the words that every mod has there."""
        return _Said(self.head(mod, "prefix", "", 1, tags).replace(self.kinds["Prefix Modifier"], ""))

    def says(self, words):
        """What the mods that say this in English say here, as a regex."""
        lines = {_NUM.sub("#", self._same(i, there)) for i, m in self.words.names.items() for there in m[3].split(" / ") if words in there.lower()}
        return "|".join(sorted({".*".join(plain(x.strip()) for x in line.split("#") if re.search(r"\w", x)) for line in lines if line})) or words

    def game_line(self, line):
        """How the game writes a line of an item that is in English: [every way the lists have for it], [] when they don't know it."""
        if line not in self._seen:
            if len(self._seen) > 50000:
                self._seen.clear()
            self._seen[line] = self._game_line(line)
        return self._seen[line]

    def _game_line(self, line):
        above = re.match(r'\{ (Fractured |Desecrated |Crafted )?(.+?)(?: "(.*?)")?(?: \(Tier: (\d+)\))?(?: — (.*?))? \}$', line)
        if above:
            flag, kind, name, tier, tags = above.groups()
            kind = (self.flags[flag.strip()] + " " if flag else "") + self.kinds.get(kind, kind)
            names = {n for i, m in self.extra.names.items() if m[0] == name and i in self.names for n in self.names[i][0].split("|")} if name else {""}
            return [self._line_above(kind, n, tier or "", tags or "") for n in sorted(names)]
        label, _colon, value = line.partition(": ")
        if label + ":" in self._label:
            here, value = self._label[label + ":"], {"Item Class": self._classes, "Rarity": self._rarity}.get(label, {}).get(value, value)
            return [f"{here} {value}"] + [f"{here[:-1]}\u202f: {value}"] * (self.language == "Français")
        name = self._fixed.get(line) or self.words.name(line)
        if name:
            return [name]
        if not self._rows:                                              # {the words of an English line: [(that line, the same one here)]}
            for i, m in self.words.names.items():
                for there in m[3].split(" / "):
                    if self._same(i, there):
                        self._rows.setdefault(LM._Line(there).key, {})[there] = self._same(i, there)
            for here, there in self.words.d["stats"].items():
                if "\n" not in there:
                    self._rows.setdefault(LM._Line(there).key, {})
                    self._rows[LM._Line(there).key].setdefault("", []).append((there, here))
        bare = RX._TAG.sub("", line)
        asked = LM._Line(bare)
        rows = self._rows.get(asked.key, {})
        known = [(LM._Line(there), here) for there, here in rows.items() if there]
        sure = [x for x in known if x[0].rolls == asked.rolls]
        out = [self._filled(asked, there, here) for there, here in sure or known]
        for there, here in rows.get("", []) if not out else []:         # only the word lists have it (a rune's line, a unique's)
            numbers = LN._in_order([n[0].lstrip("+") for n in asked.nums], there, here)
            if here.count("#") == len(numbers):
                out.append(re.sub("#", lambda m, left=iter(numbers): next(left), here))
        return [x + line[len(bare):] for one in dict.fromkeys(out) for x in dict.fromkeys((one, _POINT.sub(",", one)))]

    @staticmethod
    def _filled(asked, there, here):
        """A mod's line here with the numbers of an item's English line (asked). there: the mod's English line."""
        left, out, at = list(range(len(there.nums))), "", 0
        for whole, value, percent in LM._Line(here).nums:
            k = min((k for k in left if there.nums[k][1] == value), key=lambda k: there.nums[k][2] != percent, default=None)
            start = here.index(whole, at)
            out += here[at:start] + (whole if k is None else LM._turned(asked.nums[k][0], whole))
            at = start + len(whole)
            if k is not None:
                left.remove(k)
        return out + here[at:]

    def asked(self, search, item="", raw=None):
        """The player's own search (poe2_regex.Search), for what the app asks about English lines. item: an item in English, raw: gives the game's text of it."""
        return Asked(self, search, item, raw)

    def unheard(self, search):
        """The sides of a search text that nothing in this language has: they are in another one, as a rule."""
        things = [*self.words.items, *self.words.d["kinds"], *self.words.d["flags"], *self.words.d["tags"], *self.words.d["labels"], *self.words.d["lines"],
                  *self.words.types, self.words.d["unidentified"], self.words.d["fixed"], f"({self.words.d['tier']}1)"]
        return [a.text for t in self.asked(search).terms for a in t.alts if re.search(r"[^\W\d_]{2}", re.sub(r"\\.", " ", a.text))
                and not any(map(a.rx.rx.search, things)) and not RX._about_item(a, []) and not RX._elsewhere(a, self.extra.names)]


_POINT = re.compile(r"(?<=\d)\.(?=\d)")                          # 1.5: which languages of the game write 1,5 isn't sure, so both count


class _Said(str):
    """A line in the game's own words (or several, one below the other)."""


class _Eyes:
    """A regex of the player's that is asked about English lines. lines: gives what the game writes there."""

    def __init__(self, rx, lines):
        self.rx, self.lines = rx, lines

    def search(self, line):
        return any(self.rx.search(x) for x in (line.split("\n") if isinstance(line, _Said) else self.lines(line)))


class _Side(RX.Alt):
    """One side of an either/or in it."""

    def __init__(self, alt, asked):
        self.text, self.rx, self.say, self.asked = alt.text, _Eyes(alt.rx, asked.lines), asked.say, asked

    def part(self, body):
        return _Side(RX.Alt(body), self.asked)


class Asked(RX.Search):
    """The player's own search text in a game that isn't in English, for poe2_regex, which knows items and mods in English. With an item every line of it
    is known as the game wrote it; for all the others the lists are asked (say: a Native). raw: gives the game's text for an item in English."""

    def __init__(self, say, search, item="", raw=None):
        self.say, self.mine, self.text, self.raw = say, search, search.text, raw or (lambda text: text)
        self._here, self._labels = {}, {}                         # {English line: [the game's]}, {"Requires": the game's line}
        self._learn(item)
        self.terms = [self._term(t) for t in search.terms]

    def _term(self, term):
        new = copy.copy(term)
        new.rx, new.alts = _Eyes(term.rx, self.lines), [_Side(a, self) for a in term.alts]
        return new

    def part(self, words, neg):
        return self._term(RX.Term(self.say.says(words), neg))

    def matches(self, item):
        return self.mine.matches(self.raw(item) or item)

    def report(self, item):
        self._learn(item)
        return [(mine, ok, line) for mine, (_t, ok, line) in zip(self.terms, self.mine.report(self.raw(item) or item))]

    def _learn(self, item):
        """Goes through an item in English and the game's text of it side by side: line by line, and mod by mod, since a mod can have another number of
        lines here."""
        def parts(text):
            out, mod = [], False
            for l in filter(None, map(str.strip, text.replace("\r", "").split("\n"))):
                if mod and not l.startswith("{") and set(l) != {"-"}:
                    out[-1].append(l)
                else:
                    mod = l.startswith("{")
                    out.append([l])
            return out
        raw = item and self.raw(item)
        there, here = parts(item or ""), parts(LN.one_line_heads(raw or ""))
        if not raw or raw == item or len(there) != len(here):
            return
        for (one, *mine), (first, *theirs) in zip(there, here):
            self._pair(one, [first])
            for l in mine:
                known = self.say.game_line(RX.short(l)) if len(theirs) > 1 else ()
                self._pair(l, [x for x in theirs if RX.short(x) in known] or theirs)

    def _pair(self, line, here):
        for form in (lambda x: x, lambda x: RX._AUGMENTED.sub("", x), lambda x: RX._UNSCALABLE.sub("", RX._TAG.sub("", RX._AUGMENTED.sub("", x))),
                     lambda x: RX.short(RX._AUGMENTED.sub("", x)), lambda x: RX._AUGMENTED.sub("", x).replace(" (unmet)", "")):
            self._here[form(line)] = [form(x) for x in here]
        if ": " in line:
            self._labels[line.partition(": ")[0]] = RX._AUGMENTED.sub("", here[0])

    def lines(self, line):
        """What the game writes where an English item has this line."""
        if line in self._here:
            return self._here[line]
        label, colon, _rest = line.partition(": ")
        own, numbers = self._labels.get(label, "") if colon else "", _VALUE.findall(line)
        spots, cut = list(_VALUE.finditer(own)), len(numbers) > 1 and line[-1].isdigit()          # "Requires: Level 33, 40": the box ends a line at a number
        if own and numbers and (len(spots) == len(numbers) or cut and len(spots) > len(numbers)):    # that a mod changed
            out, at = "", 0                                       # the item's own line with other numbers: "Requires: Level 80, 163 Dex"
            for m, n in zip(spots, numbers):
                out, at = out + own[at:m.start()] + n, m.end()
            return [out + own[at:] * (not cut)]
        return self.say.game_line(line)


_VALUE = re.compile(r"\d+(?:[.,]\d+)?")


class Maps(TL.MapMods):
    """The waystone or tablet mods in another language, and the texts that find them."""

    def __init__(self, say, kind, rows):
        self.say, d, here = say, say.words.d, []
        bonus = {line for m in say.words.names.values() for line, there in zip(m[1].split(" / "), m[3].split(" / ")) if AX._MAP_BONUS.match(there)}
        for r in rows:
            name, text = say.names[r["id"]][:2]
            here.append(dict(r, name=name, text=" / ".join(x for x in text.split(" / ") if x not in bonus)))
        super().__init__(here)
        labels = {v: k for k, v in d["labels"].items()}
        self.labels = {k: labels[v + ":"] for k, v in TL.HEADER_LABELS.items() if v + ":" in labels}
        # what else such an item says: its labels, its own lines, the words above a mod, its base. What a waystone's mods give on top: most of them don't show it
        other = [*d["labels"], *d["top"], *d["lines"], *d["rarity"], *d["kinds"], *d["flags"], d["unidentified"], d["fixed"], d["tier"], *say.words.types]
        other += [n for n, there in d["items"].items() if (there.startswith("Waystone (Tier") if kind == "Waystones" else there.endswith(" Tablet"))]
        other += [x for m in say.words.names.values() if m[2] == "implicit" and "uses remaining" in m[3] for x in m[1].split(" / ")] if kind == "Tablet" else []
        self.common = list(map(_key, [*other, *(bonus if kind == "Waystones" else ())]))

    def snippet(self, key):
        """The shortest text that finds this mod and no other one, no name of another one and no line of the item itself."""
        if key not in self._snips:
            f = self.by_key[key]
            others = [_key(line) for o in self.fams if o["key"] != key and not (o["templates"] & f["templates"]) for t in o["tiers"] for line in t["text"].split(" / ")]
            others += self.common + [_low(n) for o in self.fams if o["key"] != key for t in o["tiers"] for n in t["name"].split("|")]
            texts = [t["text"].split(" / ") for t in f["tiers"]]
            self._snips[key] = min(self.say.snippet([t[i] for t in texts if i < len(t)], others) for i in range(len(texts[0])))[2]
        return self._snips[key]

    def also(self, keys):
        """The other mods that the texts for these ones find, too: two mods can have the same words here ("1 more Strongbox", "1-2 more")."""
        find = [re.compile(self.snippet(k), re.I).search for k in keys]
        return [f["key"] for f in self.fams if f["key"] not in keys and any(x(_rolled(line)) for x in find for t in f["tiers"] for line in t["text"].split(" / "))]

    def total(self, key, least):
        """The text for a total at the top of a waystone: "아이템 희귀도: \\+(45|...)%"."""
        return plain(self.labels[key]) + r" \+" + TL.num_ge(least) + "%"
