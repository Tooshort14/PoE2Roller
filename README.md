# Rolls of Exile

Your crafting buddy for Path of Exile 2 (Windows, beta).

*Formerly PoE2 Roller. Same app, new name: if you already have it, it updates itself as usual and keeps your
settings.*

## Download

**[Download the latest version](https://github.com/Tooshort14/RollsOfExile/releases/latest)**

[Pictures of both editions](SCREENSHOTS.md)

There are two editions, both completely free. Pick one:

- **RollsOfExile** has everything, including the pages that click in the game for you (Chaos spam, Transmute &
  Augment, Waystone roller, Forgemaster's Bench, Stash scanner, chat keys, reprice key).
  Automating the game goes against GGG's rules: that part is your own risk.
- **RollsOfExile-Safe** has no automation at all. It never clicks, presses a key or moves your mouse: you copy
  an item with Ctrl+Alt+C and it reads that. Planner, odds, Vaal, Item and Price check, regex, prices, shop
  watch and map tracker all work the same. Replies and prices go on your clipboard to paste yourself.
  The Safe edition asks where to save the copy of your loot filter, and puts nothing into the game's folder by itself.
  Only in Safe: the live helper needs no second key, says the result out loud and checks your next orb (see below).

**Is it safe?** Both editions have a page that says what the app does, which websites it contacts and what it tells them, and
that checks your copy against the files on GitHub. There is no login, and it never reads the game's memory. Every release
page shows a virus scan, and each file has its SHA-256 number next to it. The Safe download doesn't contain the part that clicks.

Each edition updates itself to the same edition.

- **Windows, easiest:** take **RollsOfExile.exe** (or **RollsOfExile-Safe.exe**) and double-click it. Nothing to install, no Python needed.
  If Windows says "Windows protected your PC", click **More info**, then **Run anyway**.
- **Windows, from the script:** take **RollsOfExile-x.y.z.zip** (or **RollsOfExile-Safe-x.y.z.zip**), unzip it anywhere and double-click
  `Start_RollsOfExile.bat` (it sets up Python by itself). Use this if your antivirus blocks the exe.
- **Mac (new, untested):** take the zip, install Python from python.org, then double-click
  `Start_RollsOfExile.command`. See README_FIRST.txt for the permissions macOS asks for.

New here? Click **Setup wizard** on the Chaos spam tab: it walks you through every screen position.
The app tells you when a new version is out and updates itself with one click. Your settings are kept.
If it closes after an update and doesn't come back, start it yourself. Is it still the old version? Then download the new one here once: up to
0.23.0 that happened in folders with signs like ( ) & % or letters like ü in their name.
For a while each release also has the same files under the old PoE2Roller names, so older copies can update
themselves; they are identical (same SHA-256). New downloads: take the RollsOfExile files.

## What it does

- **Chaos spam**: rolls Chaos Orbs until your chosen T1/T2 stats land, with cost estimates from live
  poe.ninja prices. It reads the item after every orb and never uses another before the last roll shows.
  It can keep the orb in hand with Shift, which is faster (off until you turn it on).
  **Fast mode** is up to 6 times faster, at the speed you pick with a slider: 1 to 6 orbs a second, or no limit (about 7, measured on one PC).
  It starts at 3. The game's own stash search shows
  the hit, and the app reads the item only then. It never uses another orb before the new roll is on the screen. The item has to be in your stash. Off until you
  turn it on: clicking that fast is easier for GGG to notice, so the ban risk is higher.
  A hit shows a luck card (how lucky it was against the estimate) to copy to Discord.
- **Transmute & Augment**: crafts magic bases in your inventory, a stash tab or a quad tab.
- **Craft planner**: pick the stats you want and get the craft step by step: the cheapest, safest and simplest
  routes with chances and costs (estimates). The **live helper** reads your item once each time you press F6
  and tells you the next orb. **Safe edition:** Ctrl+Alt+C is enough. It says the result out loud ("No.", "Got maximum
  Life, tier 1.", "Stop, that's it."), and when you copy the orb or omen you're about to use, it says whether it's the
  right one. **Copy search text** gives you a text for your stash's search box: the item then lights up in the game when
  a stat you need lands, so you can roll without copying. When the craft is
  done it shows a **luck card** you can copy to Discord. **Loot filter** makes your base stand out on the ground.
  With your build loaded it plans every item of every stage. An item you wore earlier can be crafted on for a later
  stage: then only the extra work counts in what to save up.
- **Custom route** (full edition): build your own route of orbs, essences and omens; **Run route** clicks
  through it on your item, stopping the moment your stats land.
- **Search regex**: stash search text for waystones, tablets and gear stats, with saved searches.
- **Waystone roller**: rolls waystones or tablets until they have the mods you want.
- **Forgemaster's Bench** (full edition): mark your items, and it lists every three you can swap for a new one:
  waystones, tablets, rings, amulets, jewels, charms, runes, essences and more. You leave out what you want to keep,
  then it works the list off. Items that match your own search text never go in. It can also identify the new items
  and use them again until no three are left.
- **My regex** (Chaos spam, Transmute & Augment, Waystone roller): paste a search you already use in the game, from
  poe2.re for example, and the run stops when an item matches it. The app lists the stats it recognizes in it, with
  their odds and what the roll should cost (an estimate).
- **Stash scanner**: hovers every cell of your inventory or a stash tab and lists each item's tiers, marking
  keepers, with price check (one item or all keepers), a stash search text that lights the keepers up in the
  game, and copy-to-spreadsheet. It only moves the mouse: nothing is clicked. It also names the few items most worth
  crafting on, and one click asks the trade site what finishing the best three costs and what they sell for (estimates).
- **Stash sweep** (Safe edition): the same by hand. Copy the items of a tab one by one, and one search lights up the
  ones worth keeping.
- **Item check**: press F6 on an item to see every mod's tier (on uniques: how well each mod rolled), or F7 to also open its trade search (**Price check**).
  **What can still roll** lists every mod that can land in the open slots, each orb's chance to finish your
  planner stats, and the best next orb. On a waystone or tablet, **Waystone check** marks your no-go mods
  (from Search regex) and says run it or reroll it.
- **Vaal**: what a Vaal Orb can do to an item, with every corruption enchantment it can add and the chance of each.
- **Build**: paste your Path of Building 2 code. Copy an item, and it says how much damage and survivability you would
  gain or lose with it (worked out by Path of Building's own engine, which comes with the app). The little arrow shows
  which stats do it: what comes, what changes and what goes, each with what it brings. It also shows what
  each line on your gear is worth to you, and which stats to look for on a new one.
- **Upgrades**: load the build you follow and your own character (the file Path of Building 2 saves after an import from the game). It says which
  piece of gear to replace next and which stats to go for, and never forgets what your build has to have: the last 6 Strength for a gem, capped
  resistances, Spirit. Want 82% fire resistance? Set your own goals. One click tries items from the trade site on your build (the site only allows 30 questions
  in ten minutes, your browser included: the app waits and goes on by itself), another prices the craft, and two bars show how far it still is to the guide (all estimates).
  The arrow beside an item shows which stats bring the plus or the minus. One you don't want to lose? Click **Keep it**, and it only looks for items that have it, too.
  **Budget plan**: type how much you want to spend, in Divine, Chaos or Exalted Orbs, and it says what to buy and in which order, one item for sale right now for each place, tried on your
  build together.
- **Prices**: what anything is worth: currency, omens, essences and runes from poe.ninja, uniques and rares from
  the trade site (with how many different sellers the price comes from, rough under 3, and a warning when the
  cheapest look price-fixed), shown at the mouse. **3-to-1 that pays today** lists which swaps on the Forgemaster's Bench
  are worth more than the three that go in (estimates).
- **Net worth** (full edition): add your Stash scanner scans and track your wealth over the league.
- **Sales**: everyone who whispers to buy from you, with replies (Safe edition: copied for you to paste).
- **My shop**: watches what you sell with Ange: undercut, not selling, sold. It only reads the trade site.
- **Map tracker**: times every map from the game's log: how long, how many deaths, maps per hour.
- **Hotkeys**: chat keys (hideout, invite, trade, thanks...), one chat command per key press (full edition), and
  the craft odds key in both editions.
- **Share codes**: copy a craft route or a search as one line to paste on Discord or Reddit.
- **Craft log**: every orb a run uses is logged (CSV), and the Settings tab compares what your crafts really
  cost with the estimate.
- **Alerts**: a sound, a Windows notification or a Discord message when a roll hits (or a run stops).
- **Report a problem** (Settings): copies a report with the version, settings and log and opens a GitHub issue.

The game can be in any of its ten languages: the app reads your items with the game's own words. A run stops when an
item has a line it doesn't know. Search texts for the stash come in the language of your game, too.

Hotkeys: F9 start, F10 pause, F8 stop, F6 item check, F7 price check. Moving the mouse into a screen corner stops a run.
Try **Dry run** on the Settings tab first: the mouse moves but nothing is clicked. If the game misses clicks on your PC,
every wait of a run can be changed there too.
The planner's simulation, search regex, stash scanner, item check and price check never click in the game.

## Please note

Automating the game goes against Grinding Gear Games' rules and can get an account banned. Use this at
your own risk.
The Safe edition is the lowest-risk way to use it, not a promise: it reads the trade site like every price
checker does, and Grinding Gear Games never confirms that any tool is allowed.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

Found a bug? Open an [issue](https://github.com/Tooshort14/RollsOfExile/issues) with what you did, what you
expected, and the text from the **Copy log** button.

## Thanks to

- [Path of Building 2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2) (MIT): its engine does the damage and survivability numbers.
- [Exiled Exchange 2](https://github.com/Kvan7/Exiled-Exchange-2) (MIT): the game's words in its other languages.
- [Craft of Exile](https://www.craftofexile.com) and its community: the roll weights. [poe.ninja](https://poe.ninja): the exchange prices.

## Developers

Run from source with `python poe2_roller.py` (Python 3.9+, `pip install -r requirements.txt`).
Read `CLAUDE.md`, `claude/roller-handoff.md` and `claude/ui-style.md` first. Tests are in `tests/`.
