# PoE2 Roller

A Windows crafting helper for Path of Exile 2 (beta).

## Download

**[Download the latest version](https://github.com/Tooshort14/PoE2Roller/releases/latest)**

- **Windows, easiest:** take **PoE2Roller.exe** and double-click it. Nothing to install, no Python needed.
  If Windows says "Windows protected your PC", click **More info**, then **Run anyway**.
- **Windows, from the script:** take **PoE2Roller-x.y.z.zip**, unzip it anywhere and double-click
  `Start_PoE2Roller.bat` (it sets up Python by itself). Use this if your antivirus blocks the exe.
- **Mac (new, untested):** take the zip, install Python from python.org, then double-click
  `Start_PoE2Roller.command`. See README_FIRST.txt for the permissions macOS asks for.

New here? Click **Setup wizard** on the Chaos spam tab: it walks you through every screen position.
The app tells you when a new version is out and updates itself with one click. Your settings are kept.

## What it does

- **Chaos spam**: rolls Chaos Orbs until your chosen T1/T2 stats land, with cost estimates from live
  poe.ninja prices. It reads the item after every orb and never uses another before the last roll shows.
- **Transmute & Augment**: crafts magic bases in your inventory, a stash tab or a quad tab.
- **Craft planner**: plan a route with orbs, essences, omens and the league's Forgemark reforging, including
  fractured items, see the chance and cost of each step, and whether crafting beats buying. Ready-made
  routes to start from. **Run route** then clicks through it on your item: each step only when it fits the
  item, stopping the moment your stats land. Desecrate and Forgemark steps pause for you to do by hand.
- **Search regex**: stash search text for waystones, tablets and gear stats, with saved searches.
- **Waystone roller**: rolls waystones or tablets until they have the mods you want.
- **Stash scanner**: hovers every cell of your inventory or a stash tab and lists each item's tiers, marking
  keepers, with price check and copy-to-spreadsheet. It only moves the mouse: nothing is clicked.
- **Item check**: press F6 on an item to see every mod's tier, and **Price check** it on the trade site.
- **Share codes**: copy a craft route or a search as one line to paste on Discord or Reddit.

Hotkeys: F9 start, F10 pause, F8 stop, F6 item check. Moving the mouse into a screen corner stops a run.
Try **Dry run** on the Settings tab first: the mouse moves but nothing is clicked.
The planner's simulation, search regex, stash scanner, item check and price check never click in the game.

## Please note

Automating the game goes against Grinding Gear Games' rules and can get an account banned. Use this at
your own risk.

Found a bug? Open an [issue](https://github.com/Tooshort14/PoE2Roller/issues) with what you did, what you
expected, and the text from the **Copy log** button.

## Developers

Run from source with `python poe2_roller.py` (Python 3.9+, `pip install -r requirements.txt`).
Read `CLAUDE.md`, `claude/roller-handoff.md` and `claude/ui-style.md` first. Tests are in `tests/`.
