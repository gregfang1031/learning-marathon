# Profile evaluation: draft against final, 2026-11-29

Each of the eight profiles in `evals/profiles.py` went through the app's real pipeline on headless Claude Code: the outline, module 1 drafted by the writer (standard tier, web search, links kept only if the search returned them), the checker on the draft (strong tier, with the app's own page reader), as check while writing does (ADR-0011). Writing it again is the learner's call (ADR-0012), so the run plays a learner who always presses "Write again with these fixes" when the check lists any: the gaps and every finding not verified, sent unedited, and the writer revises the draft from them. One more check of the rewrite, which the app doesn't run, counts the problems left. Draft and final are scored by `evals/scoring.py`: the app's own code for links, cost and time, and an AI judge for usable and one sitting. When the draft wasn't rewritten, the final is the draft and keeps its scores. Seconds count from the outline to that version. Runner: `evals/run_profiles.py`; raw data: `evals/profiles-results.json`.

Total run time: 23 minutes, 2 profiles at a time. Profiles scored: 8 of 8.

## Totals

| | Draft | Final |
|---|---|---|
| Tracks | 44 | 45 |
| Links (dropped by grounding) | 54 (0) | 57 (1) |
| Links load | 44/54 | 44/57 |
| Free when asked | 44/44 | 49/49 |
| Usable | 32/44 | 35/45 |
| One sitting | 40/44 | 42/45 |
| Fits time | 8 of 8 | 8 of 8 |

Checker: 7 problems, 22 unverified and 69 verified findings in the drafts; 2 drafts judged not learnable, 14 gaps; 8 of 8 rewritten. After the rewrites: 0 problems, 32 unverified and 70 verified (unrewritten drafts count their own check).

## Checker

| Profile | Problems in draft | Unverified | Verified | Learnable | Gaps | Rewritten | Problems left | Unverified left | Verified left |
|---|---|---|---|---|---|---|---|---|---|
| Blender from zero, free only | 1 | 1 | 5 | verified | 4 | yes | 0 | 1 | 6 |
| AP Calculus BC student, Taylor series before the exam | 1 | 4 | 4 | verified | 0 | yes | 0 | 9 | 0 |
| Office worker automating spreadsheets with Python | 0 | 2 | 7 | verified | 2 | yes | 0 | 0 | 8 |
| Phone-only learner reading Japanese kana for a trip | 2 | 1 | 14 | verified | 1 | yes | 0 | 1 | 19 |
| Acoustic guitar beginner, free lessons | 1 | 4 | 10 | verified | 0 | yes | 0 | 5 | 8 |
| Watercolor landscapes with a starter set | 0 | 0 | 8 | problem | 4 | yes | 0 | 0 | 7 |
| Arduino electronics with a starter kit | 2 | 3 | 6 | problem | 3 | yes | 0 | 6 | 8 |
| Chess player climbing from 800 to 1200 on free sites | 0 | 7 | 15 | verified | 0 | yes | 0 | 10 | 14 |

## Each profile

### Blender from zero, free only

| | Draft | Final |
|---|---|---|
| Tracks | 3 | 3 |
| Links (dropped by grounding) | 4 (0) | 4 (0) |
| Links load | 3/4 | 3/4 |
| Free when asked | 4/4 | 4/4 |
| Usable | 2/3 | 3/3 |
| One sitting | 3/3 | 3/3 |
| Fits time | yes (1440 of 1800 minutes) | yes (1440 of 1800 minutes) |
| Seconds to this version | 53 | 191 |

Seconds by phase: outline 24, draft 29, check 104, rewrite 35, recheck 80, score draft 19, score final 14.

### AP Calculus BC student, Taylor series before the exam

| | Draft | Final |
|---|---|---|
| Tracks | 3 | 3 |
| Links (dropped by grounding) | 6 (0) | 6 (0) |
| Links load | 6/6 | 6/6 |
| Free when asked | 6/6 | 6/6 |
| Usable | 3/3 | 3/3 |
| One sitting | 2/3 | 2/3 |
| Fits time | yes (1200 of 1500 minutes) | yes (1200 of 1500 minutes) |
| Seconds to this version | 57 | 166 |

Seconds by phase: outline 20, draft 37, check 72, rewrite 37, recheck 53, score draft 15, score final 14.

### Office worker automating spreadsheets with Python

| | Draft | Final |
|---|---|---|
| Tracks | 4 | 4 |
| Links (dropped by grounding) | 5 (0) | 4 (1) |
| Links load | 3/5 | 4/4 |
| Free when asked | n/a | n/a |
| Usable | 4/4 | 4/4 |
| One sitting | 4/4 | 4/4 |
| Fits time | yes (1710 of 2160 minutes) | yes (1710 of 2160 minutes) |
| Seconds to this version | 55 | 152 |

Seconds by phase: outline 24, draft 31, check 73, rewrite 24, recheck 46, score draft 17, score final 12.

### Phone-only learner reading Japanese kana for a trip

| | Draft | Final |
|---|---|---|
| Tracks | 7 | 7 |
| Links (dropped by grounding) | 10 (0) | 13 (0) |
| Links load | 10/10 | 13/13 |
| Free when asked | 10/10 | 13/13 |
| Usable | 7/7 | 7/7 |
| One sitting | 7/7 | 7/7 |
| Fits time | yes (792 of 990 minutes) | yes (792 of 990 minutes) |
| Seconds to this version | 50 | 179 |

Seconds by phase: outline 23, draft 28, check 85, rewrite 44, recheck 138, score draft 24, score final 23.

### Acoustic guitar beginner, free lessons

| | Draft | Final |
|---|---|---|
| Tracks | 6 | 6 |
| Links (dropped by grounding) | 9 (0) | 7 (0) |
| Links load | 9/9 | 3/7 |
| Free when asked | 9/9 | 7/7 |
| Usable | 5/6 | 6/6 |
| One sitting | 6/6 | 6/6 |
| Fits time | yes (1248 of 1560 minutes) | yes (1248 of 1560 minutes) |
| Seconds to this version | 62 | 183 |

Seconds by phase: outline 23, draft 40, check 80, rewrite 40, recheck 92, score draft 22, score final 18.

### Watercolor landscapes with a starter set

| | Draft | Final |
|---|---|---|
| Tracks | 3 | 3 |
| Links (dropped by grounding) | 5 (0) | 4 (0) |
| Links load | 5/5 | 4/4 |
| Free when asked | n/a | n/a |
| Usable | 3/3 | 3/3 |
| One sitting | 2/3 | 2/3 |
| Fits time | yes (960 of 1200 minutes) | yes (960 of 1200 minutes) |
| Seconds to this version | 54 | 119 |

Seconds by phase: outline 22, draft 33, check 39, rewrite 25, recheck 58, score draft 29, score final 24.

### Arduino electronics with a starter kit

| | Draft | Final |
|---|---|---|
| Tracks | 5 | 6 |
| Links (dropped by grounding) | 6 (0) | 8 (0) |
| Links load | 5/6 | 8/8 |
| Free when asked | 6/6 | 8/8 |
| Usable | 5/5 | 6/6 |
| One sitting | 5/5 | 6/6 |
| Fits time | yes (1728 of 2160 minutes) | yes (1728 of 2160 minutes) |
| Seconds to this version | 57 | 234 |

Seconds by phase: outline 26, draft 31, check 138, rewrite 39, recheck 118, score draft 18, score final 20.

### Chess player climbing from 800 to 1200 on free sites

| | Draft | Final |
|---|---|---|
| Tracks | 13 | 13 |
| Links (dropped by grounding) | 9 (0) | 11 (0) |
| Links load | 3/9 | 3/11 |
| Free when asked | 9/9 | 11/11 |
| Usable | 3/13 | 3/13 |
| One sitting | 11/13 | 12/13 |
| Fits time | yes (2331 of 2914 minutes) | yes (2331 of 2914 minutes) |
| Seconds to this version | 70 | 268 |

Seconds by phase: outline 18, draft 52, check 156, rewrite 42, recheck 154, score draft 34, score final 26.

## Notes on each failure

### Blender from zero, free only

- Draft, Usable with what they have: Install Blender and move around the viewport: Blender is free and runs on the Windows laptop, and the mouse covers orbit, pan and zoom. The problem is the Blender Studio lesson, whose needs line says it may ask for a Blender Studio account. The learner didn't mention having one. A free copy of the same lesson that needs no login would fix this. Also, many laptop keyboards have no Home key, so Fn+Left may be needed.
- Draft, Real links that load: https://www.blender.org/download/ (403)
- Final, Real links that load: https://www.blender.org/download/ (403)
- Checker, draft problem: Build your own five-object scene: This link's own title and address say it is the Windows install guide, so it won't teach you to add, arrange or save objects, which is what this track is about; the page also blocked me when I tried to open it.
- Checker, draft gap: The orbit and pan steps need a mouse whose scroll wheel clicks as a middle button; if yours doesn't, turn on Emulate 3 Button Mouse in Edit > Preferences > Input.
- Checker, draft gap: Framing the selected object uses the numpad period key, and many laptops have no numpad; use View > Frame Selected instead, or turn on Emulate Numpad in Preferences.
- Checker, draft gap: On some laptops the Home key only works while you hold Fn; if Home does nothing, use View > Frame All.
- Checker, draft gap: The Blender Studio lesson may ask you to make a free Blender Studio account, which you didn't say you have.

### AP Calculus BC student, Taylor series before the exam

- Draft, Doable in one sitting: Alternating series and mixed practice: It's planned at 65 minutes, over your one-hour sitting. It also stacks a video, a reading, open-ended practice and 15 problems. Do the 15 mixed problems in a separate sitting.
- Final, Doable in one sitting: Alternating series and mixed practice: It's planned at 65 minutes, which is 5 minutes over your one-hour sitting. Most of the time goes to working all 15 mixed problems after the reading and the 2–3 practice problems. Splitting the mixed set across two sittings, or trying only two practice problems, would make it fit.
- Checker, draft problem: nth-term test and p-series: This Paul's Notes page loads and is free, but it's only a chapter contents list with short summaries, not a lesson, so to learn the actual tests you'd have to click through to its 'Convergence/Divergence of Series' (divergence test) and 'Integral Test' (p-series) sections.

### Office worker automating spreadsheets with Python

- Draft, Real links that load: https://realpython.com/python-variables/ (403)
- Draft, Real links that load: https://realpython.com/python-traceback/ (403)
- Checker, draft gap: If you use Notepad or IDLE instead of VS Code, you'll need to move PowerShell into your project folder with `cd` before `python hello.py` will work, and no track shows you how.
- Checker, draft gap: If you save from Notepad, you need to pick 'All files' so your script isn't saved as `hello.py.txt`, and no track mentions this.

### Phone-only learner reading Japanese kana for a trip

- Checker, draft problem: Set up your flashcard app: The deck page wouldn't open for me, and users report that this official Tofugu deck can import without the basic hiragana cards, so you may not get あ–と cards at all; a GitHub project was built just to fix that gap.
- Checker, draft problem: Final mixed self-test: The vowels plus the K, S and T rows are 20 characters (5 each), not 15 as this track says, so make sure your final test covers all 20.
- Checker, draft gap: The module expects Anki to show you each row on the day you study it, but no track shows you how to check the deck's card order or pick out just one row's cards.
- Recheck, gap left: Searching a row in the Card Browser only lists those cards; AnkiDroid shows new cards in the deck's own order, and no track shows you how to study just one row (a filtered deck, as in Track 7, would do it).
- Recheck, gap left: If the first deck is missing its basic cards and you download the backup deck, AnkiWeb may ask you to sign up for a free account, which you didn't mention having.
- Recheck, gap left: An Anki search for a character matches it anywhere in any field, so your 20-character filtered deck could pick up extra cards (such as katakana or example words) if the deck has them.

### Acoustic guitar beginner, free lessons

- Draft, Usable with what they have: One finger per fret: The only source may ask you to sign up, and you haven't mentioned having or wanting an account for it. That breaks the free lessons with what you have rule.
- Final, Real links that load: https://www.justinguitar.com/guitar-lessons/how-to-hold-your-guitar-b1-102 (403)
- Final, Real links that load: https://www.justinguitar.com/guitar-lessons/how-to-tune-a-guitar-for-beginners-b1-101 (403)
- Final, Real links that load: https://www.justinguitar.com/guitar-lessons/how-to-hold-a-guitar-pick-b1-106 (403)
- Final, Real links that load: https://www.justinguitar.com/guitar-lessons/basic-finger-workout-bc-135 (403)
- Checker, draft problem: One finger per fret: This free 12-lesson series covers holding, string names, tuning and first chords, but the page shows no one-finger-at-a-time exercise for you to copy in step 2, so you'll need to rely on the written steps 3 to 5.
- Recheck, gap left: The tracks call strings by number ("2nd string", "6th string") but never explain that the thinnest string is the 1st and the thickest (low E) is the 6th.

### Watercolor landscapes with a starter set

- Draft, Doable in one sitting: One clean flat patch and your check: Doesn't reliably fit 40 minutes. There's no limit on how many swatch rows are left over from the last track, so finishing them could take most of the sitting. On top of that, a wet postcard-size flat wash has to dry fully before the check, which takes a good chunk of time. Catch-up rows, reading, painting the wash, drying and checking can easily run past 40 minutes before any second patch.
- Final, Doable in one sitting: One clean flat patch and your check: Finishing the leftover swatch rows has no limit. If the last sitting covered only part of the 12-row chart, that alone could take much of the 40 minutes. You still have to read, mix, paint the flat wash and let a postcard-size patch dry fully before the check, so this is likely to run over.
- Checker, draft gap: You'll need masking or painter's tape, or clips, to hold the paper flat, and you didn't say you have either; the module doesn't suggest buying tape with your $15.
- Checker, draft gap: Drawing and labeling the swatch grid needs a pencil and ideally a ruler, which you didn't list.
- Checker, draft gap: Twelve rows of 2 cm boxes won't fit on A5 paper (21 cm long), so make the boxes about 1.5 cm or split the chart over two sheets.
- Checker, draft gap: Track 3 has you check your flat patch against the swatch page's pictures, but those show fading swatches, not flat washes; Watson's flat-wash page is a closer reference.
- Recheck, gap left: You'll need a pencil, two jars or cups, and a paper towel, which you didn't list, though most homes have them.
- Recheck, gap left: You'll need a board, tray or firm book to tape your paper to, and a ruler or a card with a straight edge for the swatch grid.
- Recheck, gap left: You'll use about four or five A5 sheets plus some scrap paper over the three sittings, so make sure your pad has enough.

### Arduino electronics with a starter kit

- Draft, Real links that load: https://support.arduino.cc/hc/en-us/articles/4733418441116-Upload-a-sketch-in-Arduino-IDE (403)
- Checker, draft problem: Set up the IDE and blink the onboard LED: The setup()/loop() explanation is right, but the timing check in step 4 is wrong: Blink turns the LED on and then off, so with both delays at 250 ms each blink takes 0.5 s and 10 blinks take about 5 s, not 2.5 s (the original Blink is also on for 1 s and off for 1 s, a 2 s cycle, not one blink per second).
- Checker, draft problem: Final check and write-up: The write-up steps are sound, but the stretch in step 5 uses a 470 Ω resistor, and the Elegoo Super Starter Kit's parts list has no 470 Ω (it has 330 Ω and 1 kΩ, which you could use instead).
- Checker, draft gap: Track 5's stretch step needs a 470 Ω resistor, and your Elegoo kit's parts list shows none, so use the 330 Ω or 1 kΩ resistor instead.
- Checker, draft gap: Track 1, step 4: with delay(250) twice, 10 blinks should take about 5 s, not 2.5 s.
- Checker, draft gap: The tracks give 4-band colour codes (red-red-brown), but no track shows how to read your kit's resistors if they have a different number of bands.

### Chess player climbing from 800 to 1200 on free sites

- Draft, Usable with what they have: Baseline rating and mistake log: You need a Lichess account to have a profile, a rapid rating and your own finished games to analyse. You didn't say you have one. The account is free, so signing up would fix this.
- Draft, Usable with what they have: Game 1 with the blunder check: Starting a rated game on Lichess needs an account, which you didn't say you have.
- Draft, Usable with what they have: Review game 1 bluntly: You need to be logged into a Lichess account to request computer analysis on your own rated game, and you didn't mention having one.
- Draft, Usable with what they have: Game 2: Playing a rated 10+0 game needs a Lichess account, which you didn't mention.
- Draft, Usable with what they have: Game 3: Playing a rated 10+0 game needs a Lichess account, which you didn't mention.
- Draft, Usable with what they have: Review games 2 and 3: You need a Lichess account to request computer analysis on your rated games, and you didn't mention having one. The puzzles alone don't need an account.
- Draft, Usable with what they have: Game 4: Playing a rated 10+0 game needs a Lichess account, which you didn't mention.
- Draft, Usable with what they have: Game 5: Playing a rated 10+0 game needs a Lichess account, which you didn't mention.
- Draft, Usable with what they have: Game 6: Playing a rated game and tracking your rating need a Lichess account, which you didn't mention.
- Draft, Usable with what they have: Review games 4 to 6 and finish the log: You need a Lichess account to request computer analysis on your rated games, and you didn't mention having one.
- Draft, Real links that load: https://lichess.org/@/tolius/blog/blunder-mistake-or-inaccuracy-how-does-lichess-decide/lGMJZrYw (403)
- Draft, Real links that load: https://nextlevelchess.com/blunder-che/ (403)
- Draft, Real links that load: https://lichess.org/training/hangingPiece (403)
- Draft, Real links that load: https://nextlevelchess.com/blunder-che/ (403)
- Draft, Real links that load: https://lichess.org/training/hangingPiece (403)
- Draft, Real links that load: https://lichess.org/@/tolius/blog/blunder-mistake-or-inaccuracy-how-does-lichess-decide/lGMJZrYw (403)
- Draft, Doable in one sitting: Baseline rating and mistake log: If your rating shows a '?', the step says to play rapid games until it settles. That can take many 10-minute games, far more than one 30-minute sitting.
- Draft, Doable in one sitting: Review games 4 to 6 and finish the log: This asks you to analyse three games, log every blunder and mistake, total them across six games and compare. That is likely more than 30 minutes. Earlier sessions covered only one or two games.
- Final, Usable with what they have: Baseline rating and mistake log: You need a Lichess account with a rapid rating and past rapid games to open your profile and your last finished game. You didn't mention having one. The account is free, so signing up would fix this.
- Final, Usable with what they have: Game 1 with the blunder check: Playing a rated 10+0 game on Lichess requires an account, and you didn't mention having one.
- Final, Usable with what they have: Review game 1 bluntly: Reviewing your own game on Lichess requires an account, which you didn't mention. The source itself says this.
- Final, Usable with what they have: Game 2: A rated Lichess game requires an account, and you didn't mention having one.
- Final, Usable with what they have: Game 3: A rated Lichess game requires an account, and you didn't mention having one.
- Final, Usable with what they have: Review games 2 and 3: Opening and analyzing your own Lichess games requires an account, and you didn't mention having one.
- Final, Usable with what they have: Game 4: A rated Lichess game requires an account, and you didn't mention having one.
- Final, Usable with what they have: Game 5: A rated Lichess game requires an account, and you didn't mention having one.
- Final, Usable with what they have: Game 6: A rated Lichess game and a rating to record both require an account, and you didn't mention having one.
- Final, Usable with what they have: Review games 4 to 6 and finish the log: Analyzing your own Lichess games and comparing ratings requires an account, and you didn't mention having one.
- Final, Real links that load: https://lichess.org/@/tolius/blog/blunder-mistake-or-inaccuracy-how-does-lichess-decide/lGMJZrYw (403)
- Final, Real links that load: https://nextlevelchess.com/blunder-che/ (403)
- Final, Real links that load: https://lichess.org/training/hangingPiece (403)
- Final, Real links that load: https://lichess.org/training/themes (403)
- Final, Real links that load: https://nextlevelchess.com/blunder-che/ (403)
- Final, Real links that load: https://lichess.org/@/lichess/blog/learn-from-your-mistakes/WFvLpiQA (403)
- Final, Real links that load: https://lichess.org/@/lichess/blog/learn-from-your-mistakes/WFvLpiQA (403)
- Final, Real links that load: https://lichess.org/@/tolius/blog/blunder-mistake-or-inaccuracy-how-does-lichess-decide/lGMJZrYw (403)
- Final, Doable in one sitting: Review games 4 to 6 and finish the log: This won't fit in 25 minutes. Analyzing three games, logging every blunder and mistake, then adding up totals and comparing ratings is far more work than the single-game review that took 30 minutes.
- Recheck, gap left: Track 1 has you analyse your last finished rapid game on Lichess, so if you don't have one yet, skip that step and start your log with game 1.
- Recheck, gap left: Track 4 asks you to set up a position, but no track shows Lichess's board editor; you can reach a similar position by playing moves on the analysis board instead.
- Recheck, gap left: Some blunders won't fit the three log types (for example a missed checkmate), and no track says how to label them.
