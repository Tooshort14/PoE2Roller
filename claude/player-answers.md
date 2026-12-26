# What players ask, and the tested answer

For the `player-helper` agent: look here first, then write the reply in the player's own language. The likeliest questions come first.

- Every answer is true for **0.24.0**; what was different before says "up to 0.23.0". Look first which version is out (`releases/latest`): until 0.24.0 is, "since 0.24.0" is "in the next update". Never give a date.
- Line numbers are 0.23.0's (`git show v0.23.0:poe2_roller.py`; another file is named). "Notes" is `claude/project-notes.md`.
- "Played through" means: tried in the app's own code with a stand-in for the game. Nothing here was tried on the player's PC.
- At most 30 entries, no names. When a version comes out, check the entries marked **Up to 0.23.0** first.

## Runs that don't start or can't read

### 1. "Could not read the item"
1. Open the stash or inventory in the game so that the item shows. (Since 0.23.0 the app puts the game in front by itself.)
2. **Test positions**: does the mouse land on the orb and on the item? If not: **Pick** again.
3. **Test read** says what it can read. Nothing is used.
4. A skill or the dodge on Ctrl closes the stash when the app copies. Give it another key in the game (Options > Input). The message names the key when the app finds it.
5. Slow PC: Settings > CLICKING AND READING, larger numbers for **Hold the copy keys** (50) and **Wait for item text** (150).

The app gets around these by itself: another program that took Ctrl+Alt+C (since 0.22.0, the log says so), a Russian, Greek or Hebrew keyboard (since 0.20.1).
*Lines 250, 15313 to 15357; poe2_keys.py 28 and 95.*

### 2. "My inventory is full, but it finds nothing" (NO ITEMS, "The marked cells look empty")
1. Update to 0.23.0: before that the app itself could be in front, and every cell looked empty.
2. Inventory or the right tab open in the game, then try again. Are the marked cells the right ones? **Test positions**; for the Stash scanner: Settings > SCREEN CALIBRATION > **Show positions**.
3. Was the game started as administrator? Then it gets no keys from the app. Start the game the normal way, or the app as administrator, too.

**No sure answer after that:** the cause on the first player's PC was never found. Ask for **Report a problem** right after a try.
*Lines 262, 2926, 6528, 9701; notes "Full cells that look empty". Not tried in the game.*

### 3. "NO POSITIONS, but I did set them"
- **Waystone roller:** "Alchemy normal ones first" is on from the start and needs a position of its own. **Fill all positions** leaves that one out up to 0.24.0 (0.24.1 fills it, too). **Pick** it (Alchemy, or Alchemy 1), or take the tick off.
- **The game is on a second screen left of the main one, or above it:** positions there are below 0, and the app takes that for "not set". In Windows: Settings > System > Display, click the
  game's screen, tick **Make this my main display**, then **Pick** again.

*Played through, both. **Up to 0.23.0.** Since 0.24.0 it names the position that's missing, and a game on a left or upper screen works. Lines 9050 to 9064, 6220 to 6276, 14774.
The Windows step wasn't tried on a PC.*

### 4. "It clicks next to the orb" (new resolution, other UI scale, another screen)
1. Close the app and start it again: it reads the screen's size at the start.
2. Settings > SCREEN CALIBRATION: **Game UI scale %** as in the game, then **Fill all positions**. (Forgemaster's Bench has its own: **Fill from screen size**.)
3. Inventory and Currency tab open in the game, then **Show positions**: dots for 5 seconds.
4. **Pick** what is off. The Item on Chaos spam and the bench's Scrolls of Wisdom always have to be picked, up to 0.24.0 Alchemy, too. Or **Setup wizard** on Chaos spam: it asks for one after the other.

It was measured on one screen (3440 x 1440) and is worked out for the others, for a game that fills the main screen. In a window: pick by hand.
*Lines 13680 to 13705, 6216 to 6276; poe2_calib.py, top.*

### 5. "F6, F7 or F9 do nothing in the game"
- Laptop: try Fn + the key. During a run F6 and F7 do nothing.
- Works on the desktop but not in the game: the game was started as administrator (entry 2, step 3).
- Safe: copy the item with Ctrl+Alt+C first, then press F6 or F7. Full: just put the mouse on it.
- F9 starts the crafting page you looked at last in the app, also when another page is open now.
- Other keys for F6 to F10? **Not in 0.23.0.** The Hotkeys page only sets the chat keys and the craft odds key (F11). Tell the lead: it's a wish.

*Lines 590, 1901, 7563, 15067.*

### 6. "No popup at the mouse"
1. Item check: is **Show a popup at the mouse** ticked?
2. Is the live helper open? F6 goes there then. Close it.
3. In the game, use Windowed Fullscreen. Over real full screen the popup can stay hidden.

It closes with a click or after 9 seconds. A game in another language: it comes up to a second later. On a mod with two lines it showed only the first one up to 0.23.0.
*Lines 3066, 7746, 16706 to 16714; README_FIRST.txt 32.*

### 7. "The live helper doesn't react"
- **Full:** put the mouse on your item and press F6, or copy it and click **Read my item**. Up to 0.23.0 its line "Then press Ctrl+Alt+C on the item again" stood there, too: that is only right for Safe.
- **Safe:** Ctrl+Alt+C on the item is enough, with the game in front. A key press that a macro program sends doesn't count.
- It's behind the game: Settings > WINDOW > **Always on top**, then close the helper and open it again.
- No voice (Safe): Settings > VOICE > **Test voice**.

*Lines 15013 to 15028, 18045, 18276.*

## Runs that stop, miss clicks or cost orbs

### 8. "Why did it stop?"
The big word under LIVE STATUS and the line below it say so:
- **MATCH FOUND**: done. "Nothing was used" means the item had your stats already.
- **TOO FEW MODS**: a Chaos Orb swaps one mod for another. Add mods first (Exalted Orb). **BLOCKED**: a fractured mod keeps your stat out.
- **NOT RARE, WRONG ITEM, CORRUPTED**: as it says, nothing was used.
- **NO CHAOS ORB, OUT OF ORBS**: nothing (or something else) lies under the orb's position.
- **ABORTED**: the mouse got into a corner of the screen. That's the emergency stop.
- **CHECK THE REGEX**: the app doesn't know a part of your search. Is it right? Press Start again.
- "Used the maximum": raise **Max Chaos Orbs** (100 at first).

*Lines 15447 to 15508, 15570 to 15690.*

### 9. "It misses clicks" ("The item did not change 3 times in a row")
1. Settings > CLICKING AND READING > **Wait after each click**: larger numbers, for example 200 to 600 (normal: 120 to 360).
2. It picks the item up? **Wait before each click** from 30 to 80.
3. After a run with missed clicks the log says which wait worked. **Normal waits** puts everything back.

It can also be an orb that doesn't work on this item: a rare tablet holds 2, 3 or 4 mods, depending on the Atlas passives.
*Since 0.19.0. Lines 13634 to 13661, 15171 to 15194, 15657. The larger numbers are a suggestion, not measured.*

### 10. "An orb hangs on my mouse" or "It picked my item up"
The orb: right-click its stack, it goes back. The item: put it back yourself, then larger waits (entry 9). The last orb isn't counted.
Up to 0.18.0 this was a bug after every missed click. Fixed in 0.19.0: older version, please update.
*Lines 113, 15143 to 15157; notes "Missed clicks and the player's own waits".*

### 11. "It rolled over my hit" (orbs lost)
**Say sorry and take it seriously. Never say it can't have happened. Tell the lead at once.**
1. Ask: which page, which stats, and was Fast mode on?
2. Full: Settings > CRAFT LOG > **Open folder**. `craft_rolls.csv` has every orb with the mods after it. In Fast mode only the items it read are in there.
3. **Report a problem** before closing the app.

Since 0.24.0 the app looks at the item for 6 seconds before it uses another orb on one that didn't change. If the game takes longer than that: a larger **Wait for a roll to show** (1500 to 3000).
**Up to 0.23.0** it was about 4 seconds, and on a whole tab or inventory (Waystone roller, lists) a very late answer of the game could land on the next cell, so a finished waystone could be rolled again. Please update.
*Lines 13654, 15213 to 15225; poe2_craftlog.py; notes "Missed clicks" and "A late answer on the wrong cell".*

### 12. "It stopped with only one of my stats", "with the wrong tier"
- **Stop at** (under TARGET STATS) is 1 at first: any one of your stats ends the run. Set it to 2 or 3 to have that many at once.
- The tier stands beside each chosen stat in **Choose stats...**: "T1 only" or "T1 or T2".
- Up to 0.18.0, T1 of some rune stats (+2 Projectile Skills) also took the +1. Fixed in 0.19.0.

*Lines 2390 to 2398, 18949; notes "One name, several tiers or stats".*

### 13. "Fast mode is off for this run"
The log says why, and the run goes on the normal way. What it needs:
- The item in your **stash**: a normal tab, or the big slot in the middle of the Currency tab. Not the inventory.
- Picked stats: the game in English. **My regex** works in every language, with the words of your own game.
- Shift free in the game: another key for a skill or the dodge there (Options > Input). The slot is empty? Tick **My skill slot on Shift is empty** (it only shows when there is a slot on Shift).
- Leave the stash's search box alone until the run is over.

"Performing too many actions too fast": move **Speed** further left. Nobody outside GGG knows where that starts. Fast mode has the higher ban risk.
*Since 0.21.0, the speed slider since 0.22.0. Full, Windows only. Lines 15710 to 15745, 2300 to 2333.*

### 14. "My stash closes when it starts" (SHIFT IN THE WAY)
**Keep the orb in hand (hold Shift)** is on, and a skill or the dodge is on Shift or Shift + Ctrl in the game. Turn the switch off, or give that skill another key (Options > Input). Nothing was used.
Since 0.20.1 the app sees most of these and right-clicks every orb instead. It also closes with the switch off? Then something is on Ctrl. For one player resetting the game's keys fixed it.
*Lines 14918 to 14936, 15675; notes "Keep the orb in hand".*

## Is it safe, which one, updates

### 15. "Is it allowed? Can I get banned?"
- **Full:** clicking in the game for you goes against Grinding Gear Games' rules and can get an account banned. It's at your own risk.
- **Safe:** never clicks, presses keys or moves the mouse. That's the lowest risk, not a promise: GGG never confirms that any tool is allowed.

Never "it's safe", never "nobody was banned". Both editions have the page **Is it safe?** with all of it.
*Lines 630 to 635; poe2_trust.py `facts`.*

### 16. "Full or Safe?"
Safe has everything but the pages that click: no Chaos spam, Transmute & Augment, Waystone roller, Forgemaster's Bench, Custom route and Net worth. Instead of the Stash scanner it has the **Stash sweep**.
Only in Safe: it says the result out loud and checks the orb you're about to use.
To change: download the other exe. Your settings stay, both use the same folder. An update never turns one into the other.
*Lines 66 to 69, 329; poe2_update.py 49.*

### 17. "Windows protected your PC", "My antivirus deletes it"
The exe has no paid signature, so Windows doesn't know it.
1. Take it only from github.com/Tooshort14/RollsOfExile/releases/latest.
2. Check it: every file has its SHA-256 number next to it there. Before the first start: `Get-FileHash .\RollsOfExile.exe` in PowerShell shows yours. In the app: **Is it safe?** > **Check my copy**.
3. It is the real one? In the blue window: **More info**, then **Run anyway**.
4. An antivirus blocks the exe: take the zip of the newest version, **RollsOfExile-0.24.0.zip** (or RollsOfExile-Safe-0.24.0.zip), unzip it, start `Start_RollsOfExile.bat`. It sets up Python by itself, and all the code is there to read.

**Never** advise pausing or switching off protection. Up to 0.23.0 README_FIRST.txt and the starter's own error message did: don't repeat it. Virus scan: look at the release
page before you mention it.
*README.md 30 to 33; .github/workflows/build-exe.yml (nothing is signed); poe2_trust.py 126.*

### 18. "The update doesn't come", "Update failed"
1. Settings > UPDATES > **Check for updates now**. Is **Check for updates when the program starts** ticked?
2. "Stop the current run first": do that, then **Update** again.
3. "Permission denied": the exe is in a folder it can't write to, like Program Files. Move it to the desktop or Documents.
4. It closed and doesn't come back within a minute: is `RollsOfExile.update.exe` beside it? That's the new one: delete the old exe, give this one its name.
5. A sign like ( ) & % or a letter like ü or 한 in the folder's path: up to 0.23.0 the app closed for the update and never came back. Download the new version by hand once. Since 0.24.0 it comes back from every folder.
6. By hand always works: download the new file and put it in place of the old one. The exe's settings are in another folder and stay. The zip: unzip it over the old folder.

*Lines 13366 to 13416, 13440 to 13494; poe2_update.py 230. Step 4 comes from reading the code.*

## Costs, prices, trade site

### 19. "The cost is way off", "It cost me five times as much"
Every cost is an estimate: the game hides the real chances, the app goes by Craft of Exile's community numbers. The first number is the average; "9 in 10 within" is what bad luck costs, and one in ten needs even more.
- Do base, item level and fractured mod in **Choose stats...** fit your item? They change it a lot.
- "Best case": no numbers are known for that stat. The real cost is often 10 to 50 times higher.
- Full: Settings > CRAFT LOG compares your own crafts with the estimates.

*Lines 576 to 581, 14041 to 14071, 13748.*

### 20. "Prices are old" or "from the wrong league"
- Today's prices: **Load prices** on the Craft planner, or Prices > RATES > **Refresh prices**. That card also names the league.
- By itself the app takes the league that poe.ninja lists first.
- **Since 0.24.0, both editions: Prices > RATES > League.** The prices of the league you pick are fetched first, then everything goes by it. Up to 0.23.0 Safe had no place to choose it: please update.

*Notes "The number check before 0.24.0"; poe2_affixes.py `pick_league`.*

### 21. "No price", "unknown"
Unknown never means free. Currency, omens, essences and runes come from poe.ninja: only what is traded there has a price. Uniques and rares come from the trade site: "Not listed" means nobody sells one
right now, and under 3 sellers it's marked as rough. "Couldn't reach poe.ninja": try later, or type the rates in yourself (Full: **Choose stats...** > PRICES).
*Lines 5728 to 5791, 19056 to 19072.*

### 22. "Trade site is busy", "Trade site: waits 8 min"
The site allows about 30 questions in ten minutes for your internet connection, your browser included. The app waits and goes on by itself. Each search opened in the browser counts as two. Starting the app again doesn't help.
Up to 0.22.0 the app didn't know that limit and could lock you out for ten minutes: please update.
*Since 0.23.0. poe2_trade.py 363 to 415; notes "The trade site's hidden limit".*

### 23. "Sales shows no buyers", "The Map tracker counts nothing"
1. Sales > SETTINGS: is **Follow the game's log** ticked? Is there a green path beside **Log file**?
2. "Client.txt not found": **Browse...**, then the game's folder > logs > Client.txt. Steam on another drive: `SteamLibrary\steamapps\common\Path of Exile 2\logs`. Since 0.24.0 the app looks on every drive and finds Kakao's
   `KakaoClient.txt` by itself.

It starts with the moment the app is open, and Sales only shows whispers. What Ange sells is on **My shop**. Since 0.24.0 the Map tracker's own page says when the log is missing and has a button for it. Times and maps per hour
count the maps that are over: "-" until the first one is.
*Lines 6364 to 6410, 7241; poe2_clientlog.py 20.*

### 24. "My shop finds nothing"
The account name needs its number: `Name#1234` (pathofexile.com > My Account). It sees what the trade site lists under that account, also while you're offline, in the league on the Prices page (entry 20). The line under **Check now** says "0 listed in ..." and which league.
Kakao accounts: not sure, they may be on a trade site of their own.
*Lines 6682, 6796 to 6800, 6892; poe2_shop.py 18.*

## Other languages

### 25. "Does it work in my language?"
Items: yes, all ten languages of the game, nothing to set: the app sees it from the item you copy. The app's own texts are English. Real items were only tried in Korean.
- Since 0.24.0 the search texts for the stash, the search boxes for stats and bases, and **Paste stats** take your game's language, too, once you copied an item. Buyers on Sales are read; deaths on the Map tracker are "?".
- **Needs English:** Fast mode with picked stats. With **My regex** and the words of your own game it works in every language.
- **My regex** needs the words of your own game. English ones find nothing there. Up to 0.24.0 a run then used up every orb; since 0.24.1 the app asks before the first one, and shows tiers, odds and cost for your
  game's words, too.
- "The app doesn't know this line": a run for picked stats stops there, so that it can't roll over your stat. **My regex** works then. Send the item's text (Ctrl+Alt+C): with it the line can be added.
- Up to 0.23.0 search texts were English only, some mods weren't read, and Safe said "Nothing copied" after every F6: please update.

*Notes "A game that isn't in English"; poe2_lang.py, poe2_search.py. Played through with real Korean items.*

### 26. The Waystone roller stops at once with "doesn't know this line"
**Up to 0.23.0.** Since 0.24.0 waystones and tablets are known by their mods in every language. The way out in an older version:
1. GOAL > **My regex**. Type the words you want as they stand on the waystone, for example `감전 지대`. `"!..."` keeps a mod out.
2. **Start**. It says CHECK THE REGEX, nothing is used yet.
3. **Start** again. Now it rolls.

*Played through with a real Korean waystone: 3 orbs used, 3 counted, stopped at the hit. Lines 12877, 15493 to 15510.*

## Build, settings, everything else

### 27. "How do I get my character in?" (Build, Upgrades)
1. In Path of Building 2: Import/Export Build, **Authorize with Path of Exile** (only the first time), pick your character, then import both: Passive Tree and Jewels, and Items and Skills.
2. Save it there (Ctrl+S).
3. In the app: Upgrades > YOUR CHARACTER > **Open my file**. After new gear: import and save again, the page notices.

"There is no gear in it": Items and Skills wasn't imported. "The damage check's file isn't here yet": Build > **Get the missing file**. "One more library": close the app, start it with `Start_RollsOfExile.bat`.
*Upgrades is new in 0.23.0. Lines 4173 to 4177, 4699, 3745 to 3752.*

### 28. "Where are my settings? How do I move them to a new PC?"
- **The exe:** Windows key + R, type `%APPDATA%\PoE2Roller`, Enter. (It still has the old name, that's right.) **The zip version:** in the app's own folder.
- New PC: close the app, copy that folder.
- Start fresh: close the app, give `poe2_roller_config.json` another name. Several characters: Settings > PROFILES.

*Lines 329 to 345, 13707.*

### 29. "Is there a Linux or Mac version?"
The app is made for Windows. For Linux there is an older test version of Safe (0.20.1.1) in a project of its own: github.com/Tooshort14/RollsOfExile-Linux-Mac. As far as we know it was never tried with the real game. For the Mac there's
only the zip with `Start_RollsOfExile.command`, untested. **On hold: promise nothing, don't ask for testers.**
*Notes "Linux and Mac"; README.md 34.*

### 30. "How do I report a bug?"
1. Right after it happened: Settings > SOMETHING WRONG? > **Report a problem**. It copies a report and opens GitHub.
2. Write what you did and what happened, paste the report under it. No GitHub account: paste it on Discord, or send `problem_report.txt` from the folder in entry 28.
3. An item helps most as text: Ctrl+Alt+C in the game, then paste.

Passwords and webhooks aren't in it. Your last item is: look it over before you post it in public. (Up to 0.23.0 your Windows folder's name and the account name from My shop were in it, too.)
*Lines 13821 to 13829, 16515 to 16547; poe2_tools.py 556.*
