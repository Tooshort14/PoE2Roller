"""Craft log: every orb a run uses (rolls.csv) and every run with its estimate and result (runs.csv), in the
program's data folder. The summary compares the real uses per finished item with the estimate, and the mod counts
are raw material for better roll weights later."""
import csv
import os
import re
import threading
import time

ROLL_FIELDS = ("time", "run", "tool", "item_class", "base", "ilvl", "currency", "changed", "mods_after", "added")
RUN_FIELDS = ("run", "started", "ended", "tool", "item_class", "base", "goal", "need", "estimate", "uses", "hits",
              "result")
HEAD = re.compile(r'\{\s*(?:Fractured\s+|Desecrated\s+)?(Prefix|Suffix)\s+Modifier\s+"([^"]*)"(?:\s*\(Tier:\s*(\d+)\))?')


def mods_of(text):
    """[(kind, name, tier)] from the Advanced Mod Descriptions headers of a copied item."""
    return [(m.group(1), m.group(2), int(m.group(3)) if m.group(3) else None) for m in HEAD.finditer(text or "")]


def _line(text, prefix):
    for ln in (text or "").splitlines():
        if ln.startswith(prefix):
            return ln[len(prefix):].strip()
    return ""


def _base(text):
    """The base type: the line after the name of a rare (or the name line of a normal/magic item)."""
    lines = [ln.strip() for ln in (text or "").splitlines()]
    try:
        i = next(i for i, ln in enumerate(lines) if ln.startswith("Rarity:"))
    except StopIteration:
        return ""
    rarity = lines[i].split(":", 1)[1].strip().lower()
    j = i + (2 if rarity in ("rare", "unique") else 1)
    return lines[j] if j < len(lines) and not lines[j].startswith("---") else ""


def _fmt(mods):
    return "; ".join(f"{k[0]}|{n}|{t if t is not None else ''}" for k, n, t in mods)


class CraftLog:
    def __init__(self, folder, enabled=True):
        self.folder = folder
        self.enabled = enabled
        self.rolls_path = os.path.join(folder, "craft_rolls.csv")
        self.runs_path = os.path.join(folder, "craft_runs.csv")
        self.lock = threading.Lock()
        self.run = None                     # the open run: dict of RUN_FIELDS

    def _append(self, path, fields, row):
        new = not os.path.exists(path)
        with self.lock:
            with open(path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                if new:
                    w.writeheader()
                w.writerow({k: row.get(k, "") for k in fields})

    def start_run(self, tool, item_class="", base="", goal="", need="", estimate=""):
        if not self.enabled:
            self.run = None
            return None
        rid = time.strftime("%Y%m%d-%H%M%S")
        self.run = {"run": rid, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "tool": tool, "item_class": item_class,
                    "base": base, "goal": goal, "need": need, "estimate": estimate, "uses": 0, "hits": 0}
        return rid

    def roll(self, tool, currency, before, after, changed=True):
        """One orb (or essence...) used: what the item looks like after it, and the mods it gained. changed: False when the game missed
        the click: the orb is still there and doesn't count as used."""
        if not self.enabled:
            return
        try:
            b, a = mods_of(before), mods_of(after)
            added = [m for m in a if m not in b]
            if self.run is not None and changed:
                self.run["uses"] += 1
            self._append(self.rolls_path, ROLL_FIELDS, {
                "time": time.strftime("%Y-%m-%d %H:%M:%S"), "run": (self.run or {}).get("run", ""), "tool": tool,
                "item_class": _line(after, "Item Class:"), "base": _base(after),
                "ilvl": _line(after, "Item Level:"), "currency": currency, "changed": int(bool(changed)),
                "mods_after": _fmt(a), "added": _fmt(added)})
        except OSError:
            pass

    def unread(self, n):
        """Orbs whose rolls weren't read (Fast mode). They count as used, but not as rolls: of those only the hits are read, and the odds seen
        would come out far too good."""
        if self.enabled and self.run is not None:
            self.run["uses"] += n

    def end_run(self, result, hits=0):
        if not self.enabled or self.run is None:
            return
        r, self.run = self.run, None
        r.update(ended=time.strftime("%Y-%m-%d %H:%M:%S"), result=result, hits=hits)
        if not r["uses"]:
            return                          # nothing was used: an item that had the stats already isn't a craft
        try:
            self._append(self.runs_path, RUN_FIELDS, r)
        except OSError:
            pass

    def runs(self):
        try:
            with open(self.runs_path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except OSError:
            return []

    def rolls(self):
        try:
            with open(self.rolls_path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except OSError:
            return []

    def clear(self):
        for p in (self.rolls_path, self.runs_path):
            try:
                os.remove(p)
            except OSError:
                pass


def summary(runs):
    """Per tool + item type + goal (with its "Stop at"): runs, hits, uses, real uses per hit and the average estimate. A run
    you stopped by hand still counts its uses: they were spent. Rows without one (older versions wrote them for items that
    had the stats already) don't count."""
    groups = {}
    for r in runs:
        goal, need = r.get("goal", ""), r.get("need", "")
        if str(r.get("uses") or "0") == "0":
            continue
        if need and " + " in goal:
            goal += f" (stop at {need})"
        key = (r.get("tool", ""), r.get("item_class", ""), goal)
        g = groups.setdefault(key, {"tool": key[0], "item_class": key[1], "goal": key[2], "runs": 0, "hits": 0,
                                    "uses": 0, "est": []})
        g["runs"] += 1
        try:
            g["hits"] += int(float(r.get("hits") or 0))
            g["uses"] += int(float(r.get("uses") or 0))
        except ValueError:
            pass
        try:
            if r.get("estimate"):
                g["est"].append(float(r["estimate"]))
        except ValueError:
            pass
    out = []
    for g in groups.values():
        g["per_hit"] = round(g["uses"] / g["hits"], 1) if g["hits"] else None
        g["estimate"] = round(sum(g["est"]) / len(g["est"]), 1) if g["est"] else None
        g["ratio"] = round(g["per_hit"] / g["estimate"], 2) if g["per_hit"] and g["estimate"] else None
        del g["est"]
        out.append(g)
    return sorted(out, key=lambda g: (-g["runs"], g["tool"]))


def mod_counts(rolls, item_class=None, currency=None):
    """How often each mod was gained: {(item_class, kind, name, tier): n}."""
    out = {}
    for r in rolls:
        if item_class and r.get("item_class") != item_class:
            continue
        if currency and r.get("currency") != currency:
            continue
        for part in (r.get("added") or "").split("; "):
            if not part:
                continue
            k, n, t = (part.split("|") + ["", ""])[:3]
            key = (r.get("item_class", ""), {"P": "Prefix", "S": "Suffix"}.get(k, k), n, t)
            out[key] = out.get(key, 0) + 1
    return out
