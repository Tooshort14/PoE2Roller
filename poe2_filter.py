"""
Loot filter add-on (no GUI): a copy of the player's own PoE2 item filter with the bases they craft on highlighted first. The first block that fits an
item decides, so ours is on top. Their filter is never changed: the copy is "<name> + RollsOfExile.filter", chosen in the game under Options > Game >
Item Filter.
"""
import os

import poe2_desktop as DK

GAME = os.path.join("My Games", "Path of Exile 2")
MARK_START = "# ---- Rolls of Exile: bases to craft (made by the program, rewritten each time) ----"
MARK_END = "# ---- end of Rolls of Exile ----"
SUFFIX = " + RollsOfExile"
ALONE = "RollsOfExile"                   # a filter with only our block
# before the rename (PoE2 Roller, until 0.15.0): its copies and blocks are recognised and replaced
OLD_MARKS = ("# ---- PoE2 Roller: bases to craft (made by the program, rewritten each time) ----",
             "# ---- end of PoE2 Roller ----")
OLD_SUFFIX = " + PoE2Roller"


def folders():
    """Where the game can keep its filters and settings: what is there on Linux and Mac, then in Documents, which Windows can have on another drive, in
    OneDrive or under a name in another language."""
    return list(dict.fromkeys(DK.game_settings() + [os.path.join(d, GAME) for d in DK.documents()]))


def filter_folder():
    """The game's folder for filters, or None when it isn't there."""
    return next((f for f in folders() if os.path.isdir(f)), None)


def the_folder():
    folder = filter_folder()
    if not folder:
        raise OSError("the game's folder wasn't found: Documents, My Games, Path of Exile 2")
    return folder


def _files(folder):
    """{name: file} of the filters in a folder."""
    try:
        return {f[:-7]: f for f in os.listdir(folder) if f.lower().endswith(".filter")} if folder else {}
    except OSError:
        return {}


def list_filters(folder=None):
    """The player's own filters, without our copies."""
    return sorted((n for n in _files(folder or filter_folder()) if SUFFIX not in n and OLD_SUFFIX not in n and n != ALONE), key=str.lower)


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


def strip_block(data):
    """The filter (bytes) without an earlier block of ours (also the one from before the rename)."""
    for start, end in ((MARK_START, MARK_END), OLD_MARKS):
        a = data.find(start.encode())
        if a >= 0:
            b = data.find(end.encode(), a)
            data = data[:a] + (data[b + len(end):].lstrip(b"\r\n") if b >= 0 else b"")
    return data


def make(base_filter, bases, min_ilvl=1, folder=None):
    """(file name, content) of the copy; base_filter "": a filter with only our block. Nothing is written. The player's text goes in byte for byte, whatever
    letters are in it: up to 0.23.0 a filter that wasn't saved as UTF-8 was refused."""
    original = b""
    if base_filter:
        folder = folder or the_folder()
        with open(os.path.join(folder, _files(folder).get(base_filter, base_filter + ".filter")), "rb") as f:
            original = f.read()
        if original[:2] in (b"\xff\xfe", b"\xfe\xff"):          # UTF-16 (Notepad's "Unicode"): one file can't have two kinds of letters
            original = original.decode("utf-16").encode("utf-8")
        original = strip_block(original[3:] if original.startswith(b"\xef\xbb\xbf") else original)
    return (base_filter + SUFFIX if base_filter else ALONE) + ".filter", block(bases, min_ilvl).encode("utf-8") + b"\n" + original


def save(path, data):
    """Writes the copy. Raises when there is a file already that this app didn't make, such as the player's own filter."""
    if os.path.exists(path):
        with open(path, "rb") as f:
            there = f.read()
        if MARK_START.encode() not in there and OLD_MARKS[0].encode() not in there:
            raise OSError(f"there is a file \"{os.path.basename(path)}\" already that this app didn't make. Rename that one first, so it isn't lost")
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return path


def write(base_filter, bases, min_ilvl=1, folder=None):
    """make() and save() into the game's folder. Returns the path."""
    folder = folder or the_folder()
    name, data = make(base_filter, bases, min_ilvl, folder)
    return save(os.path.join(folder, name), data)
