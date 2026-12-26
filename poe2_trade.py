"""Price check: turn a copied item into a search on the official PoE2 trade site.

The trade site's own stat list (api/trade2/data/stats) maps each mod line ("+# to maximum Life") to a filter
id. It is downloaded once and cached for a week next to the config. A search opens in the browser as
https://www.pathofexile.com/trade2/search/poe2/<league>?q=<query>. Nothing is bought or listed; it only
opens a search page."""
import copy
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import poe2_affixes as AX

STATS_URL = "https://www.pathofexile.com/api/trade2/data/stats"
SEARCH_URL = "https://www.pathofexile.com/trade2/search/poe2/{league}?q={q}"
CACHE_DAYS = 7
UA = "RollsOfExile (crafting helper; price check opens one search page)"
# The site has some stats twice: "(Local)" is the item's own (a bow's attack speed), the other one the character's (attack speed on gloves).
LOCAL_CLASSES = {"Body Armours", "Boots", "Gloves", "Helmets", "Shields", "Tower Shields", "Crest Shields", "Targes", "Bucklers", "Foci"}
WEAPON_CLASSES = {"Bows", "Claws", "Crossbows", "Daggers", "Flails", "One Hand Axes", "One Hand Maces", "One Hand Swords", "Quarterstaves", "Sceptres",
                  "Spears", "Staves", "Talismans", "Traps", "Two Hand Axes", "Two Hand Maces", "Two Hand Swords", "Wands"}
ARMOUR_OWN = re.compile(r"armour|evasion|energy shield|block chance", re.I)      # armour's own lines: not its attack speed or accuracy
TYPE_FOR_FLAG = {"fractured": "fractured", "desecrated": "desecrated", "crafted": "crafted", "rune": "rune",
                 "implicit": "implicit", "enchant": "enchant"}


OWN_MARK = {"Jewels": "jewel", "Charms": "charm", "Life Flasks": "flask", "Mana Flasks": "flask"}          # a few stats are there once more for these: "(Jewel)"
_MARK = re.compile(r"\s*\((local|global|jewel|charm|flask)\)$", re.I)


def own_lines(cls):
    """Which lines of this kind of item are its own for find_all(): "weapon", "armour" (its defences and block), "jewel", "charm", "flask" (the few the site marks) or ""
    (none: jewellery, quivers)."""
    return "weapon" if cls in WEAPON_CLASSES else "armour" if cls in LOCAL_CLASSES else OWN_MARK.get(cls, "")


def _norm(text):
    """Mod text without numbers, sign or the site's mark: the trade list writes "# to maximum Life" for "+12 to ..."."""
    return re.sub(r"[+-](?=#)", "", _MARK.sub("", AX.template(text)))


def load_stats(cache_path, fetch=True, now=None):
    """The trade stat list as {"entries": [{"id", "text", "type"}...]}: from the cache if under a week old,
    else downloaded (and cached). Raises on no cache and no download."""
    now = now or time.time()
    cached = None
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if now - cached.get("fetched", 0) < CACHE_DAYS * 86400 or not fetch:
            return cached
    except Exception:
        pass
    if not fetch:
        raise ValueError("No trade stat list yet.")
    try:
        req = urllib.request.Request(STATS_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = json.loads(r.read().decode("utf-8"))
        data = parse_stats(raw)
        data["fetched"] = now
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return data
    except Exception:
        if cached:
            return cached                     # old list beats none
        raise


def parse_stats(raw):
    """The trade API answer ({"result": [{"id": "explicit", "entries": [...]}]}) as a flat entry list."""
    out = []
    for group in raw.get("result", []):
        for e in group.get("entries", []):
            if e.get("id") and e.get("text"):
                out.append({"id": e["id"], "text": e["text"], "type": e.get("type") or group.get("id", "")})
    return {"entries": out}


class StatIndex:
    def __init__(self, data):
        self.by = {}                              # (type, template) -> [entries]
        for e in data.get("entries", []):
            self.by.setdefault((e["type"], _norm(e["text"])), []).append(e)

    def find_all(self, line, kind="explicit", local=False):
        """Every filter id that can stand for one mod line ([] if none). local: what own_lines() says, or True: prefer
        a "(Local)" stat. The live list has some texts twice with no "(Local)" mark (e.g. local and global
        "#% increased Critical Hit Chance"); then all of them come back and the search takes any one."""
        t = _norm(line)
        cands = [(c["id"], (_MARK.search(c["text"]) or ["", ""])[1].lower()) for c in self.by.get((kind, t)) or self.by.get(("explicit", t)) or ()]
        own = local if local in OWN_MARK.values() else "local" if local and (local != "armour" or ARMOUR_OWN.search(line)) else None
        return ([i for i, mark in cands if mark == own] or [i for i, mark in cands if mark in ("", "global")]
                or [i for i, mark in cands if mark != "local"] or [i for i, _mark in cands])

    def other_words(self, line, kind="explicit", local=False):
        """(ids, sign) for a line the site only has in other words: "15% reduced ..." is -15 of "#% increased ..." there (sign -1; its own items say so,
        25 Dec 2026), "Loads 2 additional bolts" stands under "Loads an additional bolt". ([], 1): it doesn't have it."""
        less = self.find_all(re.sub(r"\breduced\b", "increased", line, count=1), kind, local) if re.search(r"\breduced\b", line) else []
        one = re.sub(r"\bUses\b", "Use", re.sub(r"\b\d+ additional (\w+)s\b", r"an additional \1", line))
        return (less, -1) if less else (self.find_all(one, kind, local) if one != line else [], 1)

    def find(self, line, kind="explicit", local=False):
        """The first filter id for one mod line, or None."""
        ids = self.find_all(line, kind, local)
        return ids[0] if ids else None


def line_value(line):
    """The rolled number of a line: '175(170-179)% ...' -> 175; 'Adds 10(8-12) to 20(18-22) ...' -> 15 (the trade
    site compares the average for two-number lines). None if the line has no number."""
    t = re.sub(r"\(-?[\d.]+-[\d.]+\)", "", line)
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", t)]
    if not nums:
        return None
    return sum(nums[:2]) / len(nums[:2]) if len(nums) >= 2 and " to " in t else nums[0]


def build_query(text, index, pct=90, category_weapon=False):
    """(query dict, used lines, skipped lines) for the copied item text. Each stat becomes an "and" filter with
    min = pct% of what the item's mods give of it together (rounded down; nothing or less: no minimum). used: one line
    for each stat. category_weapon: it's a weapon, also when its kind isn't in WEAPON_CLASSES yet."""
    info = AX.parse_item(text)
    local = own_lines(info.get("item_class")) or ("weapon" if category_weapon else "")
    filters, either, used, skipped = [], [], [], []
    lines = []
    unique = (info.get("rarity") or "").lower() == "unique"
    if info.get("advanced") and info.get("blocks"):
        for b in info["blocks"]:
            flag = next((TYPE_FOR_FLAG[f] for f in str(b.get("flags", "")).lower().split() if f in TYPE_FOR_FLAG),
                        "explicit")
            lines += [(l, flag) for l in b["lines"]]
    elif info.get("other"):                       # uniques (and implicits) with Advanced Mod Descriptions on
        for b in info["other"]:
            kind = "implicit" if b["affix"].lower() == "implicit" else "explicit"
            lines += [(re.sub(r"\s*[—–-]\s*Unscalable Value$", "", l), kind) for l in b["lines"]]
    else:                                         # copied without details: the mark behind a line says what it is
        bare = lambda l: re.sub(r"\s*\((?:" + "|".join(TYPE_FOR_FLAG) + r")\)\s*$", "", l, flags=re.I)
        for l in _mod_lines(info, lambda l: index.find_all(bare(l), "explicit", local)):
            flag = (re.search(r"\(([a-z]+)\)\s*$", l.lower()) or ["", ""])[1]
            if flag not in ("implicit", "rune", "enchant"):      # the base's own line and what's in the sockets aren't mods; enchantments come below
                lines.append((bare(l), TYPE_FOR_FLAG.get(flag, "explicit")))
    have = {l for l, _k in lines}
    for raw in (text or "").replace("\r", "").split("\n"):        # enchantments (Vaal corruption and others)
        s = raw.strip()
        if re.search(r"\(enchant\)\s*$", s, re.I):
            s = re.sub(r"\s*\(enchant\)\s*$", "", s, flags=re.I)
            if s not in have:
                lines.append((s, "enchant"))
    asked = {}                                    # a stat on two mods is one line there, with the sum; a fractured or desecrated one has its own (771 real listings, 25 Dec 2026)
    for line, kind in lines:
        ids = tuple(index.find_all(line, "fractured" if "(fractured)" in line.lower() else kind, local))
        if ids:
            asked.setdefault(ids, []).append(line)
        else:
            skipped.append(line)
    for ids, same in asked.items():
        v = sum(line_value(l) or 0 for l in same)
        least = int(v * pct / 100) if v >= 1 else round(v * pct / 100, 2)
        group = [{"id": sid, "disabled": False, **({"value": {"min": least}} if v > 0 else {})} for sid in ids]
        if len(group) == 1:
            filters += group
        else:                                     # same text, several ids: any one of them (trade "count" group)
            either.append({"type": "count", "value": {"min": 1}, "filters": group})
        used.append(same[0])
    q = {"query": {"status": {"option": "online"}, "stats": [{"type": "and", "filters": filters}] + either},
         "sort": {"price": "asc"}}
    base = _base_type(info, text)
    if base:
        q["query"]["type"] = base
    if unique and info.get("name"):
        q["query"]["name"] = info["name"]           # the unique itself, by name
    return q, used, skipped


def _base_type(info, text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if (info.get("rarity") or "").lower() in ("rare", "unique") and len(lines) >= 4 and not lines[3].startswith("--"):
        return lines[3]
    if (info.get("rarity") or "").lower() == "normal" and len(lines) >= 3:
        return lines[2]
    return None                                  # magic names wrap the base in affixes; search by stats only


def _mod_lines(info, known=lambda l: False):
    """Without advanced headers: lines after the last section that look like mods: they have a number, or the trade site's list has them (known)."""
    out = []
    for l in info.get("lines", []):
        if ":" in l or l.startswith("{") or not re.search(r"\d", l) and not known(l):
            continue
        out.append(l)
    return out


def search_url(query, league):
    return SEARCH_URL.format(league=urllib.parse.quote(league or "Standard"),
                             q=urllib.parse.quote(json.dumps(query, separators=(",", ":"))))


# ---------------------------------------------------------------------------------------------------------------
# market prices (Craft planner: is crafting worth it?)
# ---------------------------------------------------------------------------------------------------------------
TRADE_API = "https://www.pathofexile.com/api/trade2"
TRADE_UA = "RollsOfExile/{ver} (+https://github.com/Tooshort14/RollsOfExile)"
# trade currency ids -> lowercase poe.ninja names (prices in Divine Orbs in the app's orb_prices)
TRADE_CURRENCY = {"regal": "regal orb", "alch": "orb of alchemy", "annul": "orb of annulment", "vaal": "vaal orb",
                  "aug": "orb of augmentation", "transmute": "orb of transmutation", "mirror": "mirror of kalandra",
                  "chance": "orb of chance", "gcp": "gemcutter's prism", "artificers": "artificer's orb"}


class RateLimited(Exception):
    pass


class TooComplex(Exception):
    """The site won't take a search with so many parts from somebody who isn't logged in."""


def tier_line(mod_text):
    """A tier's text at its lowest roll: '(170-179)% increased ...' -> '170% increased ...'; hybrid mods
    ('a / b') -> two lines."""
    return [re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", part).strip() for part in mod_text.split(" / ")]


def finished_item_text(cls, base, ilvl, lines):
    """Item text for a made-up rare with these mod lines, so build_query can turn it into a trade search."""
    return (f"Item Class: {cls}\nRarity: Rare\nMarket Check\n{base}\n--------\nItem Level: {ilvl}\n--------\n"
            + "\n".join(lines) + "\n")


def finished_query(cls, base, ilvl, target_lines, need, index, local):
    """Trade query for the finished item: the base, and each chosen stat at the lowest accepted tier's lowest
    roll. need < number of stats: any `need` of them (a "count" group). A stat with two lines counts once there:
    only one of them is asked for."""
    if need < len(target_lines):
        own = own_lines(cls) or ("weapon" if local else "")
        target_lines = [[next((l for l in g if index.find_all(l, "explicit", own)), g[0])] for g in target_lines]
    lines = [l for group in target_lines for l in group]
    q, used, skipped = build_query(finished_item_text(cls, base, ilvl, lines), index, 100, local)
    if need < len(target_lines):
        flat = list(q["query"]["stats"][0]["filters"])
        for g in q["query"]["stats"][1:]:         # a stat the site has twice with the same words: an item has one of the two
            flat += g["filters"]
        q["query"]["stats"] = [{"type": "count", "value": {"min": need}, "filters": flat}]
    q["query"].setdefault("filters", {})["type_filters"] = {"filters": {"rarity": {"option": "nonunique"}}}
    q["query"]["status"] = {"option": MARKET_STATUS}
    return q, used, skipped


# market checks count instant-buyout listings: almost everything for sale sits in an offline merchant tab, so
# "online" finds next to nothing (live check 2026-12-18: 0 white Biostatic Rings online)
MARKET_STATUS = "securable"
MIN_SELLERS = 3           # fewer different sellers than this: a price is shown as rough, never as a market price


def one_per_seller(query):
    """A copy of a trade query with the site's "collapse listings by account" switch on, so each seller shows once
    (their cheapest copy, as searches sort by price). Exiled Exchange 2 uses the same switch. The app still keeps
    one price per seller itself (TradeClient.prices), so a seller with ten copies is one price either way."""
    q = json.loads(json.dumps(query))
    tf = q.setdefault("query", {}).setdefault("filters", {}).setdefault("trade_filters", {})
    tf.setdefault("filters", {})["collapse"] = {"option": "true"}
    return q


_COMMON = re.compile(r"chaos|exalted|divine")


def looks_price_fixed(prices, full=8):
    """Exiled Exchange 2's check: the cheapest listings fill the page, but few are priced in Chaos, Exalted or
    Divine (or under 30 Augmentation, Regal or Transmutation Orbs). Sellers who list in odd currencies they won't
    really trade at can make an item look cheap (price fixing). False for a short page."""
    if len(prices) < full:
        return False
    common = 0
    for p in prices:
        cur = str((p or {}).get("currency") or "").lower()
        try:
            amt = float((p or {}).get("amount") or 0)
        except (TypeError, ValueError):
            amt = 0
        if _COMMON.search(cur) or (cur in ("aug", "regal", "transmute") and amt < 30):
            common += 1
    return common * 3 < len(prices)


def base_query(base, ilvl):
    """Trade query for a plain (normal) base of at least this item level."""
    return {"query": {"status": {"option": MARKET_STATUS}, "type": base,
                      "filters": {"type_filters": {"filters": {"rarity": {"option": "normal"}}},
                                  "misc_filters": {"filters": {"ilvl": {"min": int(ilvl)}}}}},
            "sort": {"price": "asc"}}


def to_chaos(price, cpd, epc, orb_prices):
    """A listing's price in Chaos Orbs, or None for a currency we have no rate for. cpd: Chaos per Divine,
    epc: Exalted per Chaos, orb_prices: {lowercase name: Divine}."""
    try:
        amount, cur = float(price["amount"]), str(price["currency"]).lower()
    except (KeyError, TypeError, ValueError):
        return None
    if cur == "chaos":
        return amount
    if cur == "divine" and cpd:
        return amount * cpd
    if cur == "exalted" and epc:
        return amount / epc
    name = TRADE_CURRENCY.get(cur)
    if name and orb_prices.get(name) and cpd:
        return amount * float(orb_prices[name]) * cpd
    return None


def price_summary(values):
    """{n, min, low (average of the 5 cheapest), median} of chaos prices, or None."""
    v = sorted(x for x in values if x is not None and x >= 0)
    if not v:
        return None
    return {"n": len(v), "min": round(v[0], 4), "low": round(sum(v[:5]) / len(v[:5]), 4), "median": round(v[len(v) // 2], 4)}       # 1 Exalted Orb is 0.03 Chaos


_MARKUP = re.compile(r"\[([^\]|]*)\|?([^\]]*)\]")


def mod_line(mod):
    """(plain text, affix name or None) of one listed mod: a string, or the PoE2 site's dict whose description has
    '[Armour|Armour]' links (the text after the bar is what the game shows)."""
    if isinstance(mod, dict):
        text = _MARKUP.sub(lambda m: m.group(2) or m.group(1), mod.get("description") or "")
        names = [x.get("name") for x in mod.get("mods") or [] if isinstance(x, dict) and x.get("name")]
        return text, (names[0] if names else None)
    return str(mod or ""), None


def seller_summary(rows):
    """{n, sellers, min, low} from [(price in one currency or None, seller)]: each seller's cheapest copy only, so
    one seller with ten copies is one price; low = the average of the 5 cheapest sellers. None when nothing has a
    price."""
    best = {}
    for v, who in rows:
        if v is None or v < 0:
            continue
        if who not in best or v < best[who]:
            best[who] = v
    if not best:
        return None
    v = sorted(best.values())
    return {"n": sum(1 for x, _w in rows if x is not None and x >= 0), "sellers": len(v), "min": v[0],
            "low": sum(v[:5]) / len(v[:5])}


# The trade site has a second limit that its counters (X-Rate-Limit-*) don't show: more than 30 requests of any kind in 10 minutes, and every request is answered
# with 429 and "Retry-After: 600". Worked out on 25 Dec 2026 from 228 requests with four lockouts, while the counters were at half of their limits: with windows
# of 600 s, counted Cloudflare's way (this window, and of the one before the share that is still in reach), all four were above 30 and everything else at 30 or
# less. No other length fits. The app stays below it: the rest is for the player's own browser, which counts, too.
WINDOW, LIMIT, AT_MOST = 600, 30, 26


def how_long(secs):
    secs = round(secs)
    return f"{secs} s" if secs < 90 else f"{secs // 60} min {secs % 60} s"


class Brake:
    """What the app has asked the trade site for. The site counts per internet address, so all pages share one."""
    def __init__(self):
        self.last, self.until, self.at, self.pause, self.lock, self.known = 0.0, {}, [], 0.0, threading.RLock(), {}

    def full(self, now):
        """What the site would count with one more request at this time. Its windows can start any time, and of the one before it counts the share that
        is still in reach (Cloudflare's way), so this is the worst of all of them."""
        near = [t for t in self.at if now - t < 2 * WINDOW]
        return 1 + max(sum(t >= start for t in near) + sum(start - WINDOW <= t < start for t in near) * (1 - (now - start) / WINDOW)
                       for start in [now] + [t if now - t < WINDOW else t + WINDOW for t in near])

    def wait(self, now, most=AT_MOST):
        """Seconds until there is room for one more."""
        early, late = 0.0, 0.0 if self.full(now) <= most else 2.0 * WINDOW
        while late - early > 0.5:                                   # it only gets less while nothing is asked
            half = (early + late) / 2
            early, late = (early, half) if self.full(now + half) <= most else (half, late)
        return late

    def free(self, now):
        """How many it can ask for right away."""
        return max(0, int(AT_MOST + 1 - self.full(now) + 1e-6))

    def sent(self, now):
        self.last, self.at = now, [t for t in self.at if now - t < 2 * WINDOW] + [now]

    def opened(self, now):
        """A search was opened in the player's browser: that page asks twice, from the same address."""
        self.at = [t for t in self.at if now - t < 2 * WINDOW] + [now, now]

    def risky(self, now):
        """Whether one more page in the browser could lock him out."""
        return self.full(now) + 1 > LIMIT

    def times(self, now, wall):
        """When it asked, by the clock on the wall: for the settings, because the site doesn't forget when the app is started again."""
        return [round(wall - (now - t), 1) for t in self.at if now - t < 2 * WINDOW]

    def recall(self, times, now, wall):
        old = [now - (wall - t) for t in times if isinstance(t, (int, float)) and 0 <= wall - t < 2 * WINDOW] if isinstance(times, list) else []
        self.at = sorted(old + self.at)

    def hold(self, kind, until):
        self.until[kind] = max(self.until.get(kind, 0), until)


BRAKE = Brake()


def _too_many(secs):
    return RateLimited("too many requests: try again in " + (f"{int(-(-secs // 60))} minutes" if secs > 90 else "a minute"))


class TradeClient:
    """The trade site's API, gently: one request at a time, at least `gap` seconds apart, so many in ten minutes (Brake), and
    it follows the site's rate-limit headers (X-Rate-Limit-*, Retry-After). RateLimited: 429, or the site or the brake wants it to wait for long
    (the brake: longer than `patience`)."""
    def __init__(self, version, gap=1.5, opener=None, sleep=None, clock=None, brake=None, patience=90):
        self.ua = TRADE_UA.format(ver=version)
        self.gap = gap
        self.opener = opener or urllib.request.urlopen
        self.sleep = sleep or time.sleep
        self.clock = clock or time.monotonic
        self.brake = brake or (Brake() if opener else BRAKE)
        self.patience, self.stop, self.most = patience, None, AT_MOST

    def patient(self, stop=None, room=0):
        """The same one for a long list: it rather waits for minutes than gives up, until stop() says so. room: how many requests it leaves for others, so
        that one price can still be checked while it runs."""
        other = copy.copy(self)
        other.patience, other.stop, other.most = 2 * WINDOW, stop, AT_MOST - room
        return other

    def book(self, n):
        """For a check that needs up to n answers to say anything: RateLimited at once when there isn't room for all of them within `patience`."""
        w = self.brake.wait(self.clock(), self.most - n + 1)
        if w > self.patience:
            raise _too_many(w)

    def _known(self, what, query, league, ask):
        """An answer about prices. The same question within ten minutes isn't asked again, whichever page asks: requests are scarce."""
        key, now, known = json.dumps([what, league, query], sort_keys=True), self.clock(), self.brake.known
        if key not in known or now - known[key][0] > WINDOW:
            answer = ask()
            for old in [k for k, (t, _a) in list(known.items()) if now - t > WINDOW]:
                known.pop(old, None)
            known[key] = (self.clock(), answer)
        return known[key][1]

    def _limits(self, headers, kind):
        """Wait before the next request of this kind if any window is nearly used up: searches and fetches are counted apart."""
        for rule_h, state_h in (("X-Rate-Limit-Ip", "X-Rate-Limit-Ip-State"),
                                ("X-Rate-Limit-Account", "X-Rate-Limit-Account-State")):
            rules, states = headers.get(rule_h), headers.get(state_h)
            if not rules or not states:
                continue
            for rule, state in zip(rules.split(","), states.split(",")):
                try:
                    hits_max, period, _ = (int(x) for x in rule.split(":"))
                    hits, _, banned = (int(x) for x in state.split(":"))
                except ValueError:
                    continue
                if banned:
                    self.brake.hold(kind, self.clock() + banned)
                elif hits >= hits_max - 1:
                    self.brake.hold(kind, self.clock() + period)

    def _req(self, url, body=None):
        b, kind = self.brake, "fetch" if "/fetch/" in url else "search"
        while True:
            with b.lock:                         # one request at a time. Nobody holds it while he waits: a price check of one item is told at once
                now = self.clock()
                own, site = b.wait(now, self.most), max(b.until.get(kind, 0), b.until.get("all", 0)) - now
                if own > self.patience or site > 90:
                    raise _too_many(max(own, site))
                wait = max(own, site, b.last + self.gap - now)
                if wait <= 0:
                    return self._send(url, body, kind)
            b.pause, over = now + wait, False    # a page can say how long
            while self.stop and not over and self.clock() < now + wait - 1:
                self.sleep(1)
                over = self.stop()
            if not over:
                self.sleep(max(0, now + wait - self.clock()))
            b.pause = 0.0
            if over:
                raise RateLimited("stopped")

    def _send(self, url, body, kind):
        b = self.brake
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                     headers={"User-Agent": self.ua, "Content-Type": "application/json",
                                              "Accept": "application/json"})
        b.sent(self.clock())
        try:
            with self.opener(req, timeout=20) as r:
                self._limits(r.headers, kind)
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            self._limits(e.headers or {}, kind)
            if e.code == 429:
                try:
                    secs = int((e.headers or {}).get("Retry-After", 60))
                except ValueError:
                    secs = 60
                b.hold("all", self.clock() + secs)
                raise _too_many(secs)
            if e.code == 400 and b"too complex" in (e.read() or b"").lower():
                raise TooComplex("Query is too complex.") from None
            raise

    def listings(self, query, league, n=10):
        """(total listings, [(price dict or None, seller account)] of the cheapest n sellers, each one's cheapest copy): a market price needs to
        know how many sellers it comes from."""
        return self._known(["listings", n], query, league, lambda: self._listings(query, league, n))

    def _listings(self, query, league, n):
        lg = urllib.parse.quote(league)
        res = self._req(f"{TRADE_API}/search/poe2/{lg}", one_per_seller(query))
        ids = (res.get("result") or [])[:n]
        out = []
        for i in range(0, len(ids), 10):                 # the fetch call takes 10 items at a time
            got = self._req(f"{TRADE_API}/fetch/{','.join(ids[i:i + 10])}?query={res.get('id', '')}&realm=poe2")
            for it in got.get("result") or []:
                lst = (it or {}).get("listing") or {}
                out.append((lst.get("price"), ((lst.get("account") or {}).get("name") or "?")))
        return res.get("total", len(ids)), out

    def items(self, query, league, n=20):
        """(total listings, [(price dict or None, seller, [(stat line, affix name or None)])] of the first n):
        Appraise reads which stats the listed items carry (explicit, fractured and essence lines). The PoE2 site
        sends each line as {"description": "+43 to maximum [Life|Life]", "mods": [{"name": "Fecund", ...}]}."""
        return self._known(["items", n], query, league, lambda: self._items(query, league, n))

    def _items(self, query, league, n):
        lg = urllib.parse.quote(league)
        res = self._req(f"{TRADE_API}/search/poe2/{lg}", query)
        ids = (res.get("result") or [])[:n]
        out = []
        for i in range(0, len(ids), 10):
            got = self._req(f"{TRADE_API}/fetch/{','.join(ids[i:i + 10])}?query={res.get('id', '')}&realm=poe2")
            for it in got.get("result") or []:
                lst, item = (it or {}).get("listing") or {}, (it or {}).get("item") or {}
                lines = [mod_line(l) for k in ("explicitMods", "fracturedMods", "craftedMods")
                         for l in item.get(k) or []]
                out.append((lst.get("price"), (lst.get("account") or {}).get("name") or "?", lines))
        return res.get("total", len(ids)), out

    def search(self, query, league):
        """(total listings, the ids of the first 50: the site gives no more, the search's own id for fetch)"""
        res = self._req(f"{TRADE_API}/search/poe2/{urllib.parse.quote(league)}", query)
        ids = res.get("result") or []
        return res.get("total", len(ids)), ids, res.get("id", "")

    def fetch(self, ids, search):
        """The site's own answer for up to ten listings of a search."""
        got = self._req(f"{TRADE_API}/fetch/{','.join(ids[:10])}?query={search}&realm=poe2")
        return [it for it in got.get("result") or [] if it]

    def entries(self, query, league, n=20):
        """(total listings, the site's own answer for the first n): the Upgrades page puts whole items on the player's build."""
        total, ids, which = self.search(query, league)
        ids = ids[:n]
        return total, [it for i in range(0, len(ids), 10) for it in self.fetch(ids[i:i + 10], which)]

    def prices(self, query, league, n=10):
        """(total listings, [price dicts]): the cheapest copy of each of the first n sellers, so a summary of them
        counts sellers, not listings (one seller with ten copies isn't a market price). The search asks the site for
        one listing per seller, and repeats of a seller are dropped here too. A listing with no account name counts
        as its own seller."""
        return self._known(["prices", n], query, league, lambda: self._prices(query, league, n))

    def _prices(self, query, league, n):
        lg = urllib.parse.quote(league)
        res = self._req(f"{TRADE_API}/search/poe2/{lg}", one_per_seller(query))
        ids = (res.get("result") or [])[:n]
        if not ids:
            return res.get("total", 0), []
        got = self._req(f"{TRADE_API}/fetch/{','.join(ids)}?query={res.get('id', '')}&realm=poe2")
        out, seen = [], set()
        for it in got.get("result") or []:
            lst = (it or {}).get("listing") or {}
            who = (lst.get("account") or {}).get("name")
            if who:
                if who in seen:
                    continue
                seen.add(who)
            p = lst.get("price")
            if p:
                out.append(p)
        return res.get("total", len(ids)), out
