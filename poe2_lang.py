"""
Non-English game clients: copied item text is translated to English before the program reads it.

The trade site publishes its data in every client language with the same ids (checked 2026-12-17: English,
French and German stat lists have the same 9,376 ids; base names line up by position inside each category):
  stats   (api/trade2/data/stats)   localized mod text -> stat id -> English mod text
  items   (api/trade2/data/items)   localized base name -> English base name (category lists of equal length)
  filters (api/trade2/data/filters) rarity words and the "Item Level" label
The item's name line stays as it is (stash searches in the game use the client's language).
Advanced Mod Descriptions headers aren't translated: tiers are found from the numbers instead.
"""
import json
import os
import re
import urllib.request

HOSTS = {"English": "www.pathofexile.com", "Français": "fr.pathofexile.com", "Deutsch": "de.pathofexile.com",
         "Português": "br.pathofexile.com", "Русский": "ru.pathofexile.com", "Español": "es.pathofexile.com",
         "日本語": "jp.pathofexile.com", "ไทย": "th.pathofexile.com"}
_NUM = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
SEP = "--------"
# how the second line of a copied item starts in each language of the game
RARITY = {"English": "Rarity:", "Русский": "Редкость:", "Français": "Rareté:", "Deutsch": "Seltenheit:", "Español": "Rareza:",
          "Português": "Raridade:", "日本語": "レアリティ:", "한국어": "아이템 희귀도:", "繁體中文": "稀有度:", "ไทย": "ความหายาก:"}


def item_language(text):
    """The game's language in a copied item's text, by the name it has there. "" when the text is no item (or a language not listed)."""
    if SEP not in (text or ""):
        return ""
    top = [ln.strip() for ln in text.splitlines() if ln.strip()][:5]
    return next((lang for lang, word in RARITY.items() if any(ln.startswith(word) for ln in top)), "")


def _template(line):
    return _NUM.sub("#", line.strip()).replace("+#", "#")


def fetch(host, what, ua):
    req = urllib.request.Request(f"https://{host}/api/trade2/data/{what}", headers={"User-Agent": ua,
                                                                                    "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def build_maps(en, xx):
    """en / xx: {"stats", "items", "filters"} trade data in English and in the client's language -> maps."""
    def stat_ids(d):
        out = {}
        for g in d["result"]:
            for e in g["entries"]:
                out.setdefault(e["id"].split(".", 1)[-1], e["text"])
        return out
    es, xs = stat_ids(en["stats"]), stat_ids(xx["stats"])
    stats = {}
    for sid, xt in xs.items():
        if sid in es:
            stats.setdefault(_template(xt), _template(es[sid]))
    # Base names can't be paired: each language sorts its lists differently (checked 2026-12-17), so item
    # types and bases are learned from the user once each (Translator.learned).
    bases = {}
    def filt(d):
        out = {}
        for grp in d["result"]:
            for f in grp.get("filters", []):
                out[f["id"]] = f
        return out
    ef, xf = filt(en["filters"]), filt(xx["filters"])
    rar = {}
    for a, b in zip((ef.get("rarity", {}).get("option") or {}).get("options", []),
                    (xf.get("rarity", {}).get("option") or {}).get("options", [])):
        if a.get("id") and a["id"] == b.get("id"):
            rar[b["text"]] = a["text"]
    ilvl = (xf.get("ilvl") or {}).get("text") or ""
    return {"stats": stats, "bases": bases, "rarity": rar, "ilvl": ilvl}


class Translator:
    def __init__(self, maps, learned=None):
        self.m = maps or {}
        self.learned = learned if learned is not None else {}   # localized item type / base -> English

    def stat(self, line):
        """A localized mod line in English (its numbers kept, in order), or None if unknown."""
        nums = _NUM.findall(line)
        en = self.m.get("stats", {}).get(_template(line))
        if en is None:
            return None
        parts = en.split("#")
        if len(parts) - 1 != len(nums):
            return None
        out = parts[0]
        for n, p in zip(nums, parts[1:]):
            out += n.replace(",", ".") + p
        return out

    def translate(self, text):
        """Localized copied item text -> English item text. English text comes back unchanged."""
        if not text or text.lstrip().startswith("Item Class:") or not self.m:
            return text
        lines = (text or "").replace("\r\n", "\n").split("\n")
        out, section = [], 0
        ilvl = self.m.get("ilvl", "")
        for i, l in enumerate(lines):
            s = l.strip()
            if s == SEP:
                section += 1
                out.append(SEP)
                continue
            if section == 0:
                if i == 0 and ":" in s:
                    v = s.split(":", 1)[1].strip()
                    out.append("Item Class: " + self.learned.get(v, v))
                elif i == 1 and ":" in s:
                    word = s.split(":", 1)[1].strip()
                    out.append("Rarity: " + self.m.get("rarity", {}).get(word, word))
                else:
                    out.append(self.learned.get(s) or self.m.get("bases", {}).get(s, s))
                continue
            if ilvl and s.startswith(ilvl):
                out.append("Item Level:" + s[len(ilvl):].split(":", 1)[-1])
                continue
            if s.startswith("{"):
                continue
            t = self.stat(s)
            out.append(t if t is not None else s)
        return "\n".join(out)


def load(folder, language, ua, fetch_fn=fetch, learned=None):
    """The translator for a client language, cached as lang_<host>.json in folder (fetched once)."""
    if language in ("", "English") or language not in HOSTS:
        return None
    host = HOSTS[language]
    path = os.path.join(folder, f"lang_{host.split('.')[0]}.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return Translator(json.load(f), learned)
        except Exception:
            pass
    en = {w: fetch_fn(HOSTS["English"], w, ua) for w in ("stats", "items", "filters")}
    xx = {w: fetch_fn(host, w, ua) for w in ("stats", "items", "filters")}
    maps = build_maps(en, xx)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(maps, f, ensure_ascii=False)
    return Translator(maps, learned)
