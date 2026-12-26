# The app's screens in Korean

A plan for the owner's OK (26 Dec 2026). Nothing of it is built. A Korean game itself works since 0.24.0 (items, runs, search texts, Kakao's log).
Fast mode with picked stats and finished trades in the log still need English.

## What the player would see

- The menu, buttons, help texts and popups in Korean: "Item check" is "아이템 확인", "Open: 1 prefix" is "빈 접두어: 1".
- Mods, bases, orbs and omens word for word as in his game ("생명력 최대치 +130"). Nobody translates those: they come from the game's own files, and
  the app has them already.
- A text without a Korean one shows in English. Nothing is ever blank.
- **The switch:** Settings > WINDOW > App language: English or 한국어. When the app sees a Korean game for the first time, it asks once, in both
  languages. It never switches by itself, and never during a run.

## How the texts are kept

One file for each language: the English text on the left, the Korean one on the right. The English app stays as it is, letter by letter. Other languages
only need a file of their own. Two tests would watch over it: no number or name may get lost in a translation, and every text without a Korean one is listed.

## How much it is, and in which order

Counted in the code: about 3,800 texts with 25,000 words, one in four with a number or a name in it. Each step can go out by itself.

| Step | Pages | Texts | Words |
| --- | --- | --- | --- |
| 1 | The game's own words in Korean: popup, Item check, the lists of stats, Search regex | none to translate | |
| 2 | The first five minutes: menu, Home, setup helper, Item check, Search regex, Settings | 550 | 3,400 |
| 3 | Rolling: Chaos spam, Transmute & Augment, Waystones, the bench, Stash scanner and sweep | 1,100 | 6,800 |
| 4 | Craft planner, Custom route, Vaal | 900 | 6,400 |
| 5 | Upgrades, Build, Appraise, prices, Sales, My shop, Map tracker, Hotkeys, Is it safe? | 1,250 | 8,000 |

## Who checks the words

1. A helper writes the Korean. A second one, who hasn't seen the English, translates it back. Where the meaning changed, it's corrected first.
2. The player who offered, or another Korean speaker, gets pictures of the pages and a table: English, Korean, "better like this". An empty field means
   it's good. No download, no account, and he can do one page at a time.
3. Texts that warn before currency is spent are read by him first. A wrong word there costs a player orbs.

## What stays English at first

The report for "Something wrong?" and the saved logs (we have to read them), share codes, the voice in Safe, the GitHub page, "What's new".

## What it costs

- For us: marking the texts in the code, once, for all languages. Then a round of tests and pictures for each step: about half an hour here, and a step
  needs a few rounds. Writing the Korean is the quick part.
- For the reader: step 2 is 3,400 words, everything is 25,000. That's a lot to ask of one volunteer, so page by page.
- For every update after it: 0.23.0 had about 400 new or changed texts (3,000 words), 0.24.0 about 180 (2,000 words).
- What can go wrong: a text that is too long for its button (pictures at 100, 125 and 150% show it), sentences put together from pieces (Korean has
  another word order, so those are written anew), drop-downs that are saved settings, too (inside they stay English).

## Your three decisions

1. **May a page go out in Korean before a Korean speaker has read it?** I recommend no: it stays English until then. The other way is everything at once with
   the note "not checked yet". Faster, but a wrong warning costs a player currency.
2. **Does a release wait for its Korean texts?** I recommend no. New lines are English for one update, only new warnings wait.
3. **Korean only, or more languages?** I recommend Korean only, until a player of another language offers to read. The file works for all nine.

If you say yes, I'd start with step 1: it needs no translator and no reader, and it shows him his own game's words.
