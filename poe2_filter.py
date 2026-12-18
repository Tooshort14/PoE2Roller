"""
Loot filter add-on: a copy of the user's PoE2 item filter with the bases they craft on highlighted first.
The original filter is never changed; the copy is "<name> + PoE2Roller.filter" in the same folder, chosen in the
game under Options > Game > Item Filter.
"""
import os

FOLDERS = (os.path.join(os.path.expanduser("~"), "Documents", "My Games", "Path of Exile 2"),
           os.path.join(os.path.expanduser("~"), "OneDrive", "Documents", "My Games", "Path of Exile 2"))
MARK_START = "# ---- PoE2 Roller: bases to craft (made by the program, rewritten each time) ----"
MARK_END = "# ---- end of PoE2 Roller ----"
SUFFIX = " + PoE2Roller"


def filter_folder():
    for f in FOLDERS:
        if os.path.isdir(f):
            return f
    return FOLDERS[0]


def list_filters(folder=None):
    folder = folder or filter_folder()
    try:
        return sorted(f[:-7] for f in os.listdir(folder) if f.endswith(".filter") and SUFFIX not in f)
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
    """The filter text without an earlier PoE2 Roller block."""
    if MARK_START not in text:
        return text
    a = text.index(MARK_START)
    b = text.find(MARK_END, a)
    return text[:a] + (text[b + len(MARK_END):].lstrip("\n") if b >= 0 else "")


def write(base_filter, bases, min_ilvl=1, folder=None):
    """Write '<base_filter> + PoE2Roller.filter'. Returns its path. base_filter '' = only our block."""
    folder = folder or filter_folder()
    original = ""
    if base_filter:
        with open(os.path.join(folder, base_filter + ".filter"), encoding="utf-8-sig") as f:
            original = strip_block(f.read())
    name = (base_filter or "PoE2Roller") + (SUFFIX if base_filter else "")
    path = os.path.join(folder, name + ".filter")
    with open(path, "w", encoding="utf-8") as f:
        f.write(block(bases, min_ilvl) + "\n" + original)
    return path
