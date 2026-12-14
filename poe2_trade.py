"""Price check: turn a copied item into a search on the official PoE2 trade site.

The trade site's own stat list (api/trade2/data/stats) maps each mod line ("+# to maximum Life") to a filter
id. It is downloaded once and cached for a week next to the config. A search opens in the browser as
https://www.pathofexile.com/trade2/search/poe2/<league>?q=<query>. Nothing is bought or listed; it only
opens a search page."""
import json
import os
import re
import time
import urllib.parse
import urllib.request

import poe2_affixes as AX

STATS_URL = "https://www.pathofexile.com/api/trade2/data/stats"
SEARCH_URL = "https://www.pathofexile.com/trade2/search/poe2/{league}?q={q}"
CACHE_DAYS = 7
UA = "PoE2Roller (crafting helper; price check opens one search page)"
LOCAL_CLASSES = {"Body Armours", "Boots", "Gloves", "Helmets", "Shields", "Tower Shields", "Crest Shields", "Targes",
                 "Bucklers", "Foci", "Quivers"}   # + every weapon (Category Weapons): their own stats are "(Local)"
TYPE_FOR_FLAG = {"fractured": "fractured", "desecrated": "desecrated", "crafted": "crafted", "rune": "rune",
                 "implicit": "implicit", "enchant": "enchant"}


def _norm(text):
    """Mod text without numbers, sign or "(Local)": the trade list writes "# to maximum Life" for "+12 to ..."."""
    t = AX.template(text)
    t = re.sub(r"\s*\(local\)$", "", t)
    return re.sub(r"^[+-](?=#)", "", t)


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
        """Every filter id that can stand for one mod line ([] if none). local: prefer a "(Local)" stat (weapon/
        armour own stats). The live list has some texts twice with no "(Local)" mark (e.g. local and global
        "#% increased Critical Hit Chance"); then all of them come back and the search takes any one."""
        cands = self.by.get((kind, _norm(line))) or (self.by.get(("explicit", _norm(line))) if kind != "explicit"
                                                      else None)
        if not cands:
            return []
        loc = [c for c in cands if c["text"].lower().endswith("(local)")]
        glob = [c for c in cands if c not in loc]
        pick = (loc or glob) if local else (glob or loc)
        return [c["id"] for c in pick]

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
    """(query dict, used lines, skipped lines) for the copied item text. Each explicit mod becomes an "and"
    filter with min = pct% of the rolled value (rounded down; for negative values no minimum)."""
    info = AX.parse_item(text)
    local = category_weapon or info.get("item_class") in LOCAL_CLASSES
    filters, either, used, skipped = [], [], [], []
    lines = []
    if info.get("advanced") and info.get("blocks"):
        for b in info["blocks"]:
            flag = next((TYPE_FOR_FLAG[f] for f in str(b.get("flags", "")).lower().split() if f in TYPE_FOR_FLAG),
                        "explicit")
            lines += [(l, flag) for l in b["lines"]]
    else:
        lines = [(l, "explicit") for l in _mod_lines(info)]
    for line, kind in lines:
        if "(fractured)" in line.lower():
            kind = "fractured"
        ids = index.find_all(line, kind, local)
        if not ids:
            skipped.append(line)
            continue
        v = line_value(line)
        value = None
        if v is not None and v > 0:
            value = {"min": int(v * pct / 100) if v >= 1 else round(v * pct / 100, 2)}
        group = []
        for sid in ids:
            f = {"id": sid, "disabled": False}
            if value:
                f["value"] = dict(value)
            group.append(f)
        if len(group) == 1:
            filters.append(group[0])
        else:                                     # same text, several ids: any one of them (trade "count" group)
            either.append({"type": "count", "value": {"min": 1}, "filters": group})
        used.append(line)
    q = {"query": {"status": {"option": "online"}, "stats": [{"type": "and", "filters": filters}] + either},
         "sort": {"price": "asc"}}
    base = _base_type(info, text)
    if base:
        q["query"]["type"] = base
    return q, used, skipped


def _base_type(info, text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if (info.get("rarity") or "").lower() == "rare" and len(lines) >= 4 and not lines[3].startswith("--"):
        return lines[3]
    if (info.get("rarity") or "").lower() == "normal" and len(lines) >= 3:
        return lines[2]
    return None                                  # magic names wrap the base in affixes; search by stats only


def _mod_lines(info):
    """Without advanced headers: lines after the last section that look like mods (have a number)."""
    out = []
    for l in info.get("lines", []):
        if ":" in l or l.startswith("{") or not re.search(r"\d", l):
            continue
        out.append(l)
    return out


def search_url(query, league):
    return SEARCH_URL.format(league=urllib.parse.quote(league or "Standard"),
                             q=urllib.parse.quote(json.dumps(query, separators=(",", ":"))))
