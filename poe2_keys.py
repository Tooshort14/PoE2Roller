"""
The game's own key settings (Options > Input), read from its settings file and never changed. Needed for one thing: to copy an item the app
presses Ctrl+Alt+C, and with "Keep the orb in hand" it holds Shift meanwhile. A skill or the dodge on one of these keys is used then, and that
closes the stash. The game lists such a key among fifty others, and "Shift + Control" is easy to miss for someone who looks for Shift: so the
app names it (a player's report, then tried in the game, 1.0.1, 23 Dec 2026: docs/crafting_mechanics.md).
"""
import ctypes, os
import poe2_filter as FL

FILE = "poe2_production_Config.ini"
# In the file a key is "17 1": the key's number in Windows, then 1 = with Shift, 2 = with Ctrl. The game keeps only one of them for each
# setting, Shift before Ctrl. Tried one by one in the game: nothing is set off by the Alt of Ctrl+Alt+C (the dodge on Alt, on Shift + Alt),
# and its C copies when the mouse is on an item, whatever is on C, Shift + C or Ctrl + C.
HELD = {"16": "Shift", "17 1": "Shift + Control"}               # what holding Shift and copying sets off
COPY = {"17": "Control"}                                        # what a copy without Shift does
# as the game's options call them
NAMES = {"use_dodge_roll": "Dodge/Sprint", "use_dodge_roll_no_sprint": "Dodge Only", "chat": "Chat", "open_map": "Overlay Map",
         "open_options": "Options", "open_character_panel": "Character Screen", "open_social_panel": "Social Screen",
         "open_ladder_panel": "Ladder Screen", "open_inventory_panel": "Inventory", "open_challenges_panel": "Challenges & Achievements",
         "open_cosmetics_inventory": "Cosmetics", "open_mtx_stash": "Microtransaction List", "open_poe2_events_panel": "Events",
         "open_expedition_panel": "Open Runeshape Tome", "open_world_panel": "World Screen", "open_passive_skills_panel": "Passive Skill Tree",
         "open_atlas_passives_screen": "Atlas Skill Tree", "open_microtransaction_panel": "Microtransaction Shop",
         "open_market_panel": "Market Panel", "open_skill_panel": "Skills Panel", "open_faction_influence_panel": "Faction Influence Panel",
         "generic_league_key": "League Interface", "generic_league_panel_key": "League Panel", "close_panels": "Close All User Interface",
         "use_portal_scroll": "Create a Portal"}


def copy_taken():
    """Has another program taken Ctrl+Alt+C for all of Windows (a system-wide shortcut)? Then the game never gets it, and nothing is copied (Claude's own app
    did that on the owner's PC, 24 Dec 2026). Nothing is pressed: Windows is asked for the key, says no when somebody has it, and gets it back at once."""
    try:
        u = ctypes.WinDLL("user32", use_last_error=True)
        for n, mods in enumerate((3, 7)):                       # Ctrl + Alt, and Shift with them: an orb is held with Shift
            if u.RegisterHotKey(None, 0x5EA1 + n, mods, 0x43):
                u.UnregisterHotKey(None, 0x5EA1 + n)
            elif ctypes.get_last_error() == 1409:               # "already registered"
                return True
    except Exception:                                           # not on Windows
        pass
    return False


def folders():
    """Where the game keeps its settings: "Documents" can be on another drive or in OneDrive."""
    found = []
    try:
        buf = ctypes.create_unicode_buffer(260)
        if not ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) and buf.value:
            found.append(os.path.join(buf.value, "My Games", "Path of Exile 2"))
    except Exception:                                 # not on Windows
        pass
    return found + [f for f in FL.FOLDERS if f not in found]


def settings_file():
    """The game's settings file, the one written last if there are several. "" without one."""
    files = [p for p in (os.path.join(f, FILE) for f in folders()) if os.path.isfile(p)]
    return max(files, key=os.path.getmtime, default="")


def _keys(text):
    """[(setting, key)] of the list in use: the game has one for walking with WASD and one for walking with the mouse."""
    lists, mode, part = {"ACTION_KEYS": [], "WASD_ACTION_KEYS": []}, {}, ""
    for line in text.splitlines():
        name, _, value = (x.strip() for x in line.partition("="))
        if name.startswith("["):
            part = name.strip("[]")
        elif part in lists:
            lists[part].append((name, value))
        elif part == "GENERAL":
            mode[name] = value.lower()
    mode = mode.get("last_selected_KBM_input_mode") or mode.get("user_input_mode")
    if not mode:
        return lists["ACTION_KEYS"] + lists["WASD_ACTION_KEYS"]
    return lists["WASD_ACTION_KEYS" if mode == "wasd" else "ACTION_KEYS"]


def _closes(name):
    """Does this setting use a skill, move the character or open something? The others only show or mark things."""
    return name in NAMES or name.startswith(("use_", "open_")) and not name.startswith(("use_gamepad_", "use_flask_"))


def _name(name):
    for start, words in (("use_bound_skill", "Use Bound Skill "), ("use_temporary_skill", "Use Temp Bound Skill ")):
        if name.startswith(start):
            return words + name[len(start):]
    return NAMES.get(name) or name.replace("_", " ")


def slots(found):
    """Of what in_the_way found, the skill slots: only those can be empty, and then they do nothing."""
    return [f for f in found if f[0].startswith(("Use Bound Skill", "Use Temp Bound Skill"))]


def in_the_way(shift, text=None):
    """[(setting, key)] in the game's words, for example ("Dodge/Sprint", "Shift"): what the app's copy keys set off. shift: the copy with
    Shift held. Only what the file says: a skill slot can be empty, and without the file nothing is known. text: instead of the file."""
    if text is None:
        try:
            with open(settings_file(), encoding="utf-8-sig", errors="replace") as f:
                text = f.read()
        except OSError:
            return []
    keys, out = HELD if shift else COPY, []
    for name, key in _keys(text):
        if key in keys and _closes(name) and (_name(name), keys[key]) not in out:
            out.append((_name(name), keys[key]))
    return out


def fill_keys(mapping):
    """Gives the letters a key in pyautogui's list (changed in place) and returns the ones that had none. pyautogui asks Windows once, at the
    start, which key prints "c". With a Russian, Greek or Hebrew keyboard no key does: it then pressed Alt, Ctrl and Shift instead, and no item
    was ever copied. The game goes by the key itself, which has the same number on every keyboard: the capital letter's."""
    missing = [c for c in "abcdefghijklmnopqrstuvwxyz" if (mapping or {}).get(c) is not None and mapping[c] & 0xFF == 0xFF]
    for c in missing:
        mapping[c] = ord(c.upper())
    return missing


def words(found):
    """"Dodge/Sprint is on Shift and Chat is on Shift + Control"."""
    parts = [f"{name} is on {key}" for name, key in found]
    return " and ".join([", ".join(parts[:-1]), parts[-1]] if parts[1:] else parts)
