Rolls of Exile (beta)
=====================
Your crafting buddy for PoE2. Formerly PoE2 Roller: same app, new name.

A crafting helper for Path of Exile 2 (Windows; Mac support is new and untested, see ON A MAC).


TWO EDITIONS
------------
RollsOfExile has everything, including pages that click in the game for you (your own risk: automating
the game goes against GGG's rules). RollsOfExile-Safe has no automation: it never clicks, presses a key or
moves your mouse. Copy an item in the game with Ctrl+Alt+C and it reads that. Each one updates to itself.


GETTING STARTED
---------------
Easiest on Windows: download RollsOfExile.exe (or RollsOfExile-Safe.exe) from the release page instead and
double-click it (no Python needed). This folder is the script version, for when an antivirus blocks the exe:

1. Unzip this folder anywhere (do not run it from inside the zip).
2. Double-click  Start_RollsOfExile.bat

The first time, it may download Python (about 26 MB) and a few small libraries. That needs an
internet connection and takes a minute or two. After that it opens straight away.

If it says the libraries could not be downloaded, your network or antivirus is blocking the
download. Turn off any VPN or try a phone hotspot, then run it again: it carries on where it
stopped. Or allow pypi.org and files.pythonhosted.org in your antivirus: that's where Python's
libraries come from. RollsOfExile.exe from the release page needs no downloads at all.

If Windows says "Windows protected your PC", click "More info" and then "Run anyway".

In the game: use Windowed Fullscreen.

New here? On the Chaos spam tab, click "Setup wizard": it walks you through every screen position.


ON A MAC
--------
1. Install Python 3.9 or newer from python.org (the macOS installer; Homebrew's Python usually
   lacks tkinter, which the window needs).
2. Double-click  Start_RollsOfExile.command  (if macOS blocks it: right-click > Open > Open).
3. macOS asks for permissions the first time something is clicked or a hotkey is pressed: allow
   Terminal (or Python) in System Settings > Privacy & Security > Accessibility AND Input Monitoring,
   then start the program again.
4. The F-keys (F6, F7, F8, F9, F10) may need the Fn key unless "Use F1, F2, etc. keys as standard
   function keys" is on (System Settings > Keyboard).
The item copy is Cmd+Option+C on a Mac.


THE TABS
--------
Chaos spam
  Picks the stats you want (T1, or T1 or T2), then right-clicks your Chaos Orbs and left-clicks
  the item until the stats land or a limit is hit. Shows the expected cost from live poe.ninja
  prices. Set the orb and item positions with the Pick buttons first.
  "Keep the orb in hand (hold Shift)" right-clicks the orb once instead of every time, which is
  faster. Leave it off if you have a skill on Shift.
  "My regex" (also on Transmute & Augment and the Waystone roller): paste a search you already use in
  the game and it rolls until the item matches that. It lists the stats it recognizes and the odds.

Transmute & Augment
  Turns normal bases magic (one item, your inventory, a stash tab or a quad tab) until one has
  your stats. Up to 4 stacks of each orb for stash crafting.

Craft planner
  Pick the stats you want: it finds the cheapest, safest and simplest routes, with chances and
  costs (estimates), and writes the craft step by step. "Live helper" reads your item once each
  time you press F6 and says the next orb. Safe edition: Ctrl+Alt+C on the item is enough, the
  result is said out loud, an orb or omen you copy is checked before you use it, and "Copy search
  text" lets the item light up in your stash when a stat you need lands. A finished craft shows a luck card you can copy to Discord. "Loot filter" makes a
  copy of your filter that shows the base you craft on in big text (the Safe edition asks where to save it).

Custom route (full edition)
  Build your own route (Transmute, Augment, Regal, Exalt, Chaos, Annul, Essence, Desecrate, with
  omens) and see the chance and cost of each step. "Run route" clicks through it on one item or
  every base in the cells you pick, stopping as soon as your stats land. Desecrate and Forgemark
  steps pause the run: do them, then press Resume (F10).

Search regex
  Builds stash search text for waystones, tablets or gear stats. Click a mod to want it, again
  to avoid it. Shows each waystone mod's bonuses (waystones, rarity, pack size...). Save your
  searches by name.

Waystone roller
  Rolls waystones or tablets with Chaos Orbs until they have the mods you picked on the Search
  regex tab and none you avoid.

Forgemaster's Bench (full edition)
  Puts three of the same in the bench and takes the new one out. Open the bench in the game, mark the
  inventory cells that hold your items and press "Read items": it lists every three and what comes
  out. Nothing is clicked yet. Click a row to leave it out, then press Start. Items that match your
  KEEP search never go in. "Use new items again" identifies each new item with a Scroll of Wisdom,
  keeps what matches your search and puts the rest back in until no three are left.

Stash scanner
  Pick the top-left and bottom-right cells of your inventory or stash tab, choose the cells, press
  Scan: it hovers each cell (no clicks) and lists every item with its T1/T2 count. Keepers (rare or
  magic with enough T1 mods) show in green. Double-click one to see it on Item check. "Search text"
  copies a stash search that lights the keepers up in the game; "Price check keepers" opens a trade
  search for each (up to 10).

Item check
  Hover an item in the game and press F6: shows the tier of every mod (T1 = best), and the open
  prefix and suffix slots. On a unique it shows how well each mod rolled (100% = top of its range).
  F7 does the same and opens a trade search for it (uniques are searched by name).
  "What can still roll" lists every mod that can land in the open slots, each orb's chance to
  finish your Craft planner stats and the best next orb. On a waystone or tablet, "Waystone check"
  marks your no-go mods (set on the Search regex tab) and says run it or reroll it.

Vaal
  What a Vaal Orb can do to an item: every corruption enchantment it can get and the chance of each.

Build
  Paste your Path of Building 2 code: Item check then compares items with the gear your build wears.

Prices
  What anything is worth: currency, omens, essences and runes from poe.ninja; uniques and rares from
  the trade site, with how many different sellers the price comes from (one price per seller; under 3
  sellers it's marked rough, and a warning shows when the cheapest look price-fixed).

Net worth (full edition)
  Add your Stash scanner scans and track your wealth over the league.

Sales
  Everyone who whispers to buy from you, with replies (Safe edition: copied for you to paste).

My shop
  Watches what you sell with Ange: undercut, not selling, sold. It only reads the trade site.

Map tracker
  Times every map from the game's log: how long, how many deaths, maps per hour.

Hotkeys
  Chat keys (hideout, invite, trade, thanks...): one chat command per key press (full edition). The
  craft odds key works in both editions.

Settings
  Clicking and reading: every wait of a run, in milliseconds. If the game misses clicks or items can't
  be read, try larger numbers. A run starts with the first number of "Wait after each click"; when the
  game misses a click it tries again and waits longer, up to the second number, and the log says which
  wait worked. "Normal waits" puts them all back.
  Craft log: every orb a run uses goes into craft_rolls.csv / craft_runs.csv in the program's data
  folder; the table shows what your crafts really cost per finished item next to the estimate.
  Alerts: a sound, a Windows notification and/or a Discord message (paste a webhook URL) when a roll
  hits, or also when a run stops by itself. "Test alert" shows one.
  Report a problem: copies a report (version, settings, log; never your webhook) and opens a new
  GitHub issue: describe what happened and paste the report.

UPDATES
  When a new version is out, a bar appears at the top of the window: press Update and the program
  updates itself and restarts. Your settings are kept. (Turn the check off on the Settings tab.)

Hotkeys (work from the game): F9 start, F10 pause, F8 stop, F6 item check, F7 price check (opens the trade site).
Moving the mouse into a screen corner stops a run at once.

Tip: try a run with "Dry run" on (Settings tab) first: the mouse moves but nothing is clicked.
Odds and costs are estimates. The game hides the real roll weights; the program uses Craft of Exile's
community estimates (craftofexile.com), and treats every tier as equally likely where they have none
(a best case: real costs can be much higher). The craft log shows how your own crafts compare.


PLEASE NOTE
-----------
Automating the game goes against Grinding Gear Games' rules and can get an account banned.
Use this at your own risk.
The Safe edition is the lowest-risk way to use it, not a promise: it reads the trade site like every
price checker does, and Grinding Gear Games never confirms that any tool is allowed.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

This is a beta. Please report bugs with "Report a problem" on the Settings tab (or on GitHub: what
you did, what you expected, and the "Copy log" text).
