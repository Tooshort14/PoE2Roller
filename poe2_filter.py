"""
Loot filter add-on: a copy of the user's PoE2 item filter with the bases they craft on highlighted first.
The original filter is never changed; the copy is "<name> + RollsOfExile.filter" in the same folder, chosen in the
game under Options > Game > Item Filter.
"""
import os

import poe2_desktop as DK

# Linux and Mac: what is there, then Windows' own two
FOLDERS = tuple(DK.game_settings()) + (
           os.path.join(os.path.expanduser("~"), "Documents", "My Games", "Path of Exile 2"),
           os.path.join(os.path.expanduser("~"), "OneDrive", "Documents", "My Games", "Path of Exile 2"))
MARK_START = "# ---- Rolls of Exile: bases to craft (made by the program, rewritten each time) ----"
MARK_END = "# ---- end of Rolls of Exile ----"
SUFFIX = " + RollsOfExile"
# before the rename (PoE2 Roller, until 0.15.0): its copies and blocks are recognised and replaced
OLD_MARKS = ("# ---- PoE2 Roller: bases to craft (made by the program, rewritten each time) ----",
             "# ---- end of PoE2 Roller ----")
OLD_SUFFIX = " + PoE2Roller"


def filter_folder():
    for f in FOLDERS:
        if os.path.isdir(f):
            return f
    return FOLDERS[0]


def list_filters(folder=None):
    folder = folder or filter_folder()
    try:
        return sorted(f[:-7] for f in os.listdir(folder)
                      if f.endswith(".filter") and SUFFIX not in f and OLD_SUFFIX not in f)
    except OSError:
        return []


def block(bases, min_ilvl=1, rarities=("Normal", "Magic")):
    """Show blocks for the bases: big text, gold border, a sound and a minimap star."""
    bases = sorted({b for b in bases if b})
    if not bases:
        return ""
    names = " ".join(f'"{b}"' for b in bases)
    lines = [MARK_START,
             "Show",
             f"    BaseType == {names}",
             f"    ItemLevel >= {int(min_ilvl)}",
             f"    Rarity {' '.join(rarities)}",
             "    SetFontSize 45",
             "    SetTextColor 255 255 255 255",
             "    SetBorderColor 200 164 92 255",
             "    SetBackgroundColor 58 44 18 255",
             "    PlayAlertSound 2 300",
             "    PlayEffect Orange",
             "    MinimapIcon 1 Orange Star",
             MARK_END, ""]
    return "\n".join(lines)


def strip_block(text):
    """The filter text without an earlier block of ours (also the one from before the rename)."""
    for start, end in ((MARK_START, MARK_END), OLD_MARKS):
        if start in text:
            a = text.index(start)
            b = text.find(end, a)
            text = text[:a] + (text[b + len(end):].lstrip("\n") if b >= 0 else "")
    return text


def write(base_filter, bases, min_ilvl=1, folder=None):
    """Write '<base_filter> + RollsOfExile.filter'. Returns its path. base_filter '' = only our block."""
    folder = folder or filter_folder()
    original = ""
    if base_filter:
        with open(os.path.join(folder, base_filter + ".filter"), encoding="utf-8-sig") as f:
            original = strip_block(f.read())
    name = (base_filter or "RollsOfExile") + (SUFFIX if base_filter else "")
    path = os.path.join(folder, name + ".filter")
    with open(path, "w", encoding="utf-8") as f:
        f.write(block(bases, min_ilvl) + "\n" + original)
    return path
