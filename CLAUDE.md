# Rolls of Exile (formerly PoE2 Roller)

Path of Exile 2 crafting helper for Windows (Python, tkinter). Public repo: github.com/Tooshort14/RollsOfExile
(renamed from PoE2Roller; never create a repo with the old name again, or GitHub's redirect for old apps breaks).
Real players use it and spend real currency on what it says, so a wrong number costs them. Two editions:
**Full** (can click in the game) and **Safe** (never clicks, types or moves the mouse).

## Working with the owner

- Plain language, short answers, result first. Explain any coding word you need.
- Deliver what was asked for. A question gets an answer. A request for a prompt, post or plan gets that text.
  Change the app only when asked to change the app; a pasted handoff or chat log is background, not a go-ahead.
- If the owner is away, take the safer choice, carry on, and say what you decided.
- Inside an agreed job, pick the small things yourself (a color, a layout detail, some wording) and say which in the
  report.
- On long jobs, message the owner only when it's done or you're stuck.
- Challenge ideas that look wrong, including the owner's and your own. Say so before building.
- If notes, code and the owner's words disagree, show the conflict. The owner's latest decision wins.

## The agent team

`claude/team.md` says who does what and how they work together (owner's wish, 25 Dec 2026). A player's message goes to
`player-helper` at once, whatever else is running. Before a push is asked for: `safety-checker` on the whole range.

## Always ask questions first

Before starting any task, ask the owner at least 3 questions, even when the request seems clear. The questions
also help the owner think of new ideas, so they matter as much as the answers.

- Start by saying back, in one or two sentences, what you think they want and why.
- Ask one question at a time, with your recommendation and a few options to pick from. Build each question on the
  last answer.
- Make at least one an idea question, to show the owner something they may not have thought of. Rotate between:
  - **Other tools**: how another crafting tool handles this, and what to borrow or do better. Look it up and name it.
  - **Player complaints**: a real problem players have with this. Use GitHub issues, forums that can be read, or
    Reddit and Discord screenshots from the owner. Say where it came from; if none was found, say it's a guess.
  - **Wild idea**: one bold suggestion, labelled as wild, with what makes it exciting and what makes it hard.
- Ideas the owner likes but doesn't want now go in `claude/ideas.md`, one line each with the date.
- Look up what the code or docs can answer. Ask about what only the owner knows: goals, taste, priorities.
- Keep going past 3 while answers still change the plan. Then sum up what was agreed and start once they confirm.
- If the owner says "just do it", stop asking and start.
- A quick question from the owner gets its answer first, then one follow-up question if it could spark an idea.

## Every change

1. **Understand.** Read the code involved and its tests. For a bug, reproduce it and name the cause.
2. **Agree.** Ask your questions (above). For a new feature or page, or a change to how something works, also
   show the design and wait for the owner's OK.
3. **Test first.** Add a check to the matching `tests/smoke_*.py` that fails now and will pass after.
4. **Build.** Change what the task needs. Any bug you find while testing gets reproduced, fixed and tested too, and
   the report says so (owner, 2026-12-21). Bigger changes to how something works still get asked first.
5. **Prove it.** Run every test (stubbed tkinter, no PC needed): `python tests/run_all.py`. The quick ones also run
   by themselves when you finish (`.claude/hooks/check.py`). If a cost, chance, price or profit changed, have
   `numbers-checker` review the diff. For a screen change, use it the way a player would (`screen-checker`), and send the
   owner the screenshots before saying it's done. Take as long as this needs.
6. **Install.** Close the running app, copy the changed files to the owner's PC (`Desktop\poestuff\PoE2Roller`),
   and start it with `Start_RollsOfExile.bat`. Do this without being asked. If the PC can't be reached, say so.
7. **Report.** What changed, what was tested and the result, what was NOT tested (say "not tried in the game"
   when true), and any other problems found.

Done means all seven steps are finished or the report says which one wasn't and why.

## Ask first, every time

- **Push or release**: only when the owner says so for that exact change. One yes covers one push. Until then,
  commit locally. A push to main with a new `APP_VERSION` publishes a release to every player.
- Adding trade site searches, or any new website the app contacts.
- Deleting or changing players' saved settings, logs or data.
- Taking over the owner's PC while they may be playing.

## Numbers players rely on

- Every cost, chance, price and profit is an **estimate** and is labelled as one. Roll weights are community
  estimates because the game hides the real ones.
- A missing price, base or sample shows as **unknown**. It never counts as 0, free or profit.
- One listing or one seller isn't a market price. Show how many sellers a price comes from.
- Show the unlucky cost (9 in 10 cost less) beside the average.
- Check game facts against `docs/crafting_mechanics.md` and `docs/crafting_playbook.md`, then poe2db, the PoE2
  wiki or game text. PoE1 rules don't carry over. Record new facts there with the source and date.

## Hard limits (owner's decisions)

- Players can set every delay themselves (owner, 23 Dec 2026). Keep the at-your-own-risk notice.
- Anything that clicks in the game has an emergency stop hotkey.
- Anything that clicks, types or moves the mouse is blocked in Safe with `_no_input()` and covered in
  `tests/smoke_safe.py`. In Safe the app never presses a key at all.
- My shop never drops prices unattended.
- Mobalytics bans automated reading and poe.ninja's builds data isn't for third parties: the owner pastes those.

## Crafting rules the owner settled

- Desecrate a full item only with the Abyss Mark.
- Abyssal Echoes replace the whole set of options.
- One crafted (essence) mod per item unless a socketable allows two.
- One Forgemark material covers every marked line.
- Leave out Putrefaction, and Homogenising Exaltation (out of the drop pool since 0.4).

## On the owner's PC

- The owner works on the main monitor. Test windows open on the left side of the second monitor, never at +40+40.
- Chrome stays open and untouched: view-only, never click, type in or close it. Check it's in the granted apps
  before a screenshot, or it gets hidden.
- Full-screen control hides every app that isn't granted, Discord included. Before taking the screen, grant
  Discord (it's on the second monitor) so it stays open, and never click, type in or close it. Prefer background
  control. Keys go to the app in front: check the game is in front before pressing any. To put the game in front,
  click an empty inventory cell, never the bottom edge (that's the taskbar when the game isn't in front).
- Never touch password prompts. Use dry run for in-game tests.
- Start PoE2 only through Steam (`claude_test\start_poe2_steam.bat`): the standalone client isn't installed and
  starts a 140 GB download.
- Reddit can't be reached: ask the owner for screenshots.

## Where things are

`poe2_roller.py` is the whole interface (about 11,800 lines): search for the page's `_build_*_tab` and read that
part, not the whole file. Logic without a GUI lives in the other `poe2_*.py` files, each described at its top.
New features get their own module and sidebar page.

Read these when the task needs them:

| Task | Read |
| --- | --- |
| Any screen, button or wording | `claude/ui-style.md` (colours, helpers, tone) |
| Crafting logic, odds, the planner | `docs/crafting_playbook.md`, `docs/crafting_mechanics.md`, the top of `poe2_guide.py` |
| How a feature works, why it was built that way, what was never tested in the game | `claude/project-notes.md`: search it for the feature's name |
| Game patch, rebuilding data | `.claude/skills/patch-day/SKILL.md` (the owner types `/patch-day`) |
| Roll weights | `claude/project-notes.md`: search "Roll weights" |
| Releases, updater, the PC test setup | `claude/project-notes.md`: search "Releases", "Updater", "claude_test" |
| A Discord announcement | `claude/discord-post.md`: the fixed text, and where the patch notes go |
| Linux and Mac (Safe only) | the top of `poe2_desktop.py`; `claude/project-notes.md`: search "Linux and Mac" |
| Finding orbs on screen, lessons from the PoE1 app | `claude/roller-handoff.md` |

## Keeping this file useful

- When the owner corrects you on something that will come up again, propose one short rule for this file.
- Feature history and dated progress go in `claude/project-notes.md`. Replace an outdated line, don't add a second.
- Keep this file under about 130 lines.
