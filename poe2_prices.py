"""
Prices for Rolls of Exile: a cached price book from poe.ninja's PoE2 exchange (currency, omens, essences,
runes, fragments...), price formatting, stack sizes and net-worth snapshots.

Values are kept in Divine Orbs; rates turn them into Chaos and Exalted. Nothing here touches the game.
"""
import csv
import json
import os
import re
import time

import poe2_affixes as AX

# poe.ninja exchange categories to ask for. Ones it doesn't know are skipped (only Currency must work).
EXCHANGE_TYPES = ("Currency", "Fragments", "Runes", "Essences", "Ritual", "Abyss", "Delirium", "Breach",
                  "Expedition", "UncutGems", "SoulCores", "Idols", "Talismans", "LineageSupportGems")
MAX_AGE = 30 * 60          # refresh prices older than this


def stack_size(text):
    """'Stack Size: 1,234/40' -> 1234 (1 when the item doesn't stack)."""
    m = re.search(r"Stack Size:\s*([\d,.\s]+)\s*/", text or "")
    if not m:
        return 1
    try:
        return max(1, int(re.sub(r"[^\d]", "", m.group(1))))
    except ValueError:
        return 1


def fmt_div(div, cpd=None, epc=None):
    """A price in plain words: Divine Orbs from 1 up, else Exalted (or Chaos without an Exalted rate)."""
    if div is None:
        return "?"
    if div >= 1 or not cpd:
        return f"{div:,.1f} Div" if div < 100 else f"{div:,.0f} Div"
    chaos = div * cpd
    if epc:
        ex = chaos * epc
        return f"{ex:,.1f} Ex" if ex < 10 else f"{ex:,.0f} Ex"
    return f"{chaos:,.1f} Chaos"


def chaos_to_div(chaos, cpd):
    return chaos / cpd if (chaos is not None and cpd) else None


class PriceBook:
    """poe.ninja prices for one league, cached in a file so the first lookup after start is instant."""

    def __init__(self, cache_path=None, fetch_prices=None, fetch_rates=None, clock=None):
        self.cache_path = cache_path
        self.fetch_prices = fetch_prices or (lambda lg: AX.fetch_prices(lg, EXCHANGE_TYPES, self._seen))
        self.volumes, self._seen = {}, {}        # {name: how much is traded, in Divine Orbs}, where the site says it
        self.fetch_rates = fetch_rates or AX.fetch_rates
        self.clock = clock or time.time
        self.league, self.prices, self.cpd, self.epc, self.when = "", {}, None, None, 0.0
        self.turn = 0                            # goes up when the player goes to another league: answers for the one before don't count
        self._load()

    def _load(self):
        if not self.cache_path or not os.path.exists(self.cache_path):
            return
        try:
            with open(self.cache_path, encoding="utf-8") as f:
                d = json.load(f)
            self.league, self.prices = d.get("league", ""), d.get("prices", {}) or {}
            self.volumes = d.get("volumes", {}) or {}
            self.cpd, self.epc, self.when = d.get("cpd"), d.get("epc"), float(d.get("when", 0))
        except Exception:
            pass

    def _save(self):
        if not self.cache_path:
            return
        try:
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump({"league": self.league, "prices": self.prices, "volumes": self.volumes, "cpd": self.cpd, "epc": self.epc,
                           "when": self.when}, f)
        except Exception:
            pass

    def fresh(self, league):
        return self.league == league and self.prices and self.clock() - self.when < MAX_AGE

    def fetch(self, league):
        """(prices, Chaos per Divine, Exalted per Chaos, what is traded) from poe.ninja, for put(). Raises on failure."""
        seen = self._seen = {}
        prices = self.fetch_prices(league)
        return (prices, *self.fetch_rates(league), seen)

    def put(self, league, prices, cpd, epc, volumes):
        """These are the prices from now on."""
        self.league, self.prices, self.cpd, self.epc, self.volumes, self.when = league, prices, cpd, epc, volumes, self.clock()
        self._save()

    def refresh(self, league, force=False):
        """Fetch prices for the league unless the cached ones are fresh. Raises on failure."""
        if not force and self.fresh(league):
            return False
        turn = self.turn
        got = self.fetch(league)
        if turn != self.turn:
            return False
        self.put(league, *got)
        return True

    def lookup(self, name):
        """Price of one item by name, in Divine Orbs, or None."""
        n = (name or "").strip().lower()
        if not n:
            return None
        if n in self.prices:
            return float(self.prices[n])
        alt = n.replace("'", "")
        for k, v in self.prices.items():
            if k.replace("'", "") == alt:
                return float(v)
        return None

    def price_text(self, text):
        """For copied item text of something sold on the exchange: (name, each Div, stack, total Div) or None."""
        info = AX.parse_item(text)
        rar = (info.get("rarity") or "").lower()
        names = [info.get("name"), _base_line(text)]
        if rar in ("unique", "rare", "magic"):
            return None
        for nm in names:
            v = self.lookup(nm)
            if v is not None:
                n = stack_size(text)
                return nm, v, n, v * n
        return None

    def age_text(self):
        if not self.when:
            return "never"
        m = int((self.clock() - self.when) // 60)
        return "just now" if m < 1 else f"{m} min ago" if m < 120 else f"{m // 60} h ago"


def _base_line(text):
    """The item's name line for currency-like items (the line after 'Rarity:')."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    for i, l in enumerate(lines):
        if l.startswith("Rarity:") and i + 1 < len(lines):
            return lines[i + 1]
    return ""


# ---- net worth snapshots ----
NW_FIELDS = ("time", "league", "divine", "items", "priced", "currency_div", "unique_div", "other_div")


def nw_save(folder, snap):
    path = os.path.join(folder, "networth.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=NW_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: snap.get(k, "") for k in NW_FIELDS})
    return path


def nw_history(folder, league=None):
    path = os.path.join(folder, "networth.csv")
    if not os.path.exists(path):
        return []
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if league and r.get("league") != league:
                continue
            try:
                r["divine"] = float(r.get("divine") or 0)
            except ValueError:
                continue
            out.append(r)
    return out


def nw_total(items, book, unique_div=None):
    """Value scanned items: [{"text":...}] -> snapshot dict. Exchange items by poe.ninja; uniques from
    unique_div {name: Div, or None when it has no price: unknown, not 0} when given; the rest unpriced."""
    unique_div = unique_div or {}
    snap = {"divine": 0.0, "items": 0, "priced": 0, "currency_div": 0.0, "unique_div": 0.0, "other_div": 0.0, "unknown": 0,
            "lines": []}
    for it in items:
        text = it.get("text") or ""
        if not text.strip():
            continue
        snap["items"] += 1
        p = book.price_text(text)
        if p:
            nm, each, n, tot = p
            snap["currency_div"] += tot
            snap["lines"].append((nm, n, tot, "exchange"))
            snap["priced"] += 1
            continue
        info = AX.parse_item(text)
        if (info.get("rarity") or "").lower() == "unique" and info.get("name") in unique_div:
            v = unique_div[info["name"]]
            if v is None:
                snap["unknown"] += 1
                snap["lines"].append((info["name"], 1, None, "unknown"))
                continue
            snap["unique_div"] += v
            snap["lines"].append((info["name"], 1, v, "unique"))
            snap["priced"] += 1
    snap["divine"] = round(snap["currency_div"] + snap["unique_div"] + snap["other_div"], 3)
    snap["lines"].sort(key=lambda x: -(x[2] or 0))
    return snap
