# PoE2 Roller

A Windows crafting helper for Path of Exile 2 (beta).

## Download

**[Download the latest version](https://github.com/Tooshort14/PoE2Roller/releases/latest)**: take
**PoE2Roller-x.y.z.zip** from the release (not the other files).

1. Unzip it anywhere (not inside the zip).
2. Double-click `Start_PoE2Roller.bat`. The first launch sets up Python and its libraries by itself.
3. If Windows says "Windows protected your PC", click **More info**, then **Run anyway**.

The app tells you when a new version is out and updates itself with one click. Your settings are kept.

## What it does

- **Chaos spam**: rolls Chaos Orbs until your chosen T1/T2 stats land, with cost estimates from live
  poe.ninja prices.
- **Transmute & Augment**: crafts magic bases in your inventory, a stash tab or a quad tab.
- **Craft planner**: plan a route with orbs, essences and omens, including fractured items, and see the
  chance and cost of each step.
- **Search regex**: stash search text for waystones, tablets and gear stats, with saved searches.
- **Waystone roller**: rolls waystones or tablets until they have the mods you want.
- **Item check**: press F6 on an item to see every mod's tier.

Hotkeys: F9 start, F10 pause, F8 stop, F6 item check. Moving the mouse into a screen corner stops a run.
Try **Dry run** on the Settings tab first: the mouse moves but nothing is clicked.

## Please note

Automating the game goes against Grinding Gear Games' rules and can get an account banned. Use this at
your own risk.

Found a bug? Open an [issue](https://github.com/Tooshort14/PoE2Roller/issues) with what you did, what you
expected, and the text from the **Copy log** button.

## Developers

Run from source with `python poe2_roller.py` (Python 3.9+, `pip install -r requirements.txt`).
Read `CLAUDE.md`, `claude/roller-handoff.md` and `claude/ui-style.md` first. Tests are in `tests/`.
