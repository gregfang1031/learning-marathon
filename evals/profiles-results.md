# Profile evaluation: draft against final, 2026-11-30

Each of the eight profiles in `evals/profiles.py` went through the app's real pipeline on headless Claude Code: the outline, module 1 drafted by the writer (standard tier, web search, links kept only if the search returned them), the checker on the draft (strong tier, with the app's own page reader), as check while writing does (ADR-0011). Writing it again is the learner's call (ADR-0012), so the run plays a learner who always presses "Write again with these fixes" when the check lists any: the gaps and every finding not verified, sent unedited, and the writer revises the draft from them. One more check of the rewrite, which the app doesn't run, counts the problems left. Draft and final are scored by `evals/scoring.py`: the app's own code for links, cost and time, and the rubric fixed before this run (`evals/rubric.py`, decisions log 2026-11-29): an AI judge scores each track 1 to 5 for usable (25%), goal (20%), one sitting (15%) and starting point (15%), and a separate judge prompt scores link effectiveness (25%) from the text of each page the app's reader opened, apart from the app's checker that the final was revised from. Each criterion is shown on its own, then the weighted total. When the draft wasn't rewritten, the final is the draft and keeps its scores. Seconds count from the outline to that version. Runner: `evals/run_profiles.py`; raw data: `evals/profiles-results.json`.

Total run time: 23 minutes, 2 profiles at a time. Profiles scored: 8 of 8.

## Totals

| | Draft | Final |
|---|---|---|
| Tracks | 46 | 48 |
| Links (dropped by grounding) | 61 (2) | 61 (0) |
| Links load | 55/61 | 58/61 |
| Free when asked | 49/49 | 50/50 |
| Link effectiveness (1 to 5) | 3.34 | 3.58 |
| Usable with what they have (1 to 5) | 4.87 | 4.83 |
| Moves toward their goal (1 to 5) | 4.35 | 4.46 |
| Doable in one sitting (1 to 5) | 4.26 | 4.42 |
| Fits their starting point (1 to 5) | 4.52 | 4.62 |
| Weighted total (1 to 5) | 4.25 | 4.38 |
| Fits time | 8 of 8 | 8 of 8 |

Checker: 3 problems, 25 unverified and 79 verified findings in the drafts; 1 drafts judged not learnable, 10 gaps; 7 of 8 rewritten. After the rewrites: 3 problems, 18 unverified and 88 verified (unrewritten drafts count their own check).

## Checker

| Profile | Problems in draft | Unverified | Verified | Learnable | Gaps | Rewritten | Problems left | Unverified left | Verified left |
|---|---|---|---|---|---|---|---|---|---|
| Blender from zero, free only | 0 | 6 | 5 | verified | 0 | yes | 0 | 4 | 7 |
| AP Calculus BC student, Taylor series before the exam | 1 | 6 | 5 | verified | 4 | yes | 2 | 0 | 10 |
| Office worker automating spreadsheets with Python | 0 | 2 | 8 | verified | 0 | yes | 0 | 0 | 9 |
| Phone-only learner reading Japanese kana for a trip | 0 | 3 | 19 | verified | 0 | yes | 1 | 0 | 21 |
| Acoustic guitar beginner, free lessons | 1 | 0 | 16 | verified | 0 | yes | 0 | 4 | 14 |
| Watercolor landscapes with a starter set | 0 | 0 | 11 | verified | 0 | no | not rechecked | |  |
| Arduino electronics with a starter kit | 0 | 2 | 8 | verified | 2 | yes | 0 | 2 | 11 |
| Chess player climbing from 800 to 1200 on free sites | 1 | 6 | 7 | problem | 4 | yes | 0 | 8 | 5 |

## Each profile

### Blender from zero, free only

| | Draft | Final |
|---|---|---|
| Tracks | 4 | 4 |
| Links (dropped by grounding) | 7 (0) | 7 (0) |
| Links load | 7/7 | 7/7 |
| Free when asked | 7/7 | 7/7 |
| Link effectiveness (1 to 5) | 2.75 | 4.12 |
| Usable with what they have (1 to 5) | 4.75 | 4.00 |
| Moves toward their goal (1 to 5) | 4.25 | 4.25 |
| Doable in one sitting (1 to 5) | 4.25 | 4.25 |
| Fits their starting point (1 to 5) | 4.25 | 4.25 |
| Weighted total (1 to 5) | 4.00 | 4.16 |
| Fits time | yes (1440 of 1800 minutes) | yes (1440 of 1800 minutes) |
| Seconds to this version | 74 | 241 |

Seconds by phase: outline 27, draft 47, check 128, rewrite 39, recheck 113, score draft 46, score final 46.

### AP Calculus BC student, Taylor series before the exam

| | Draft | Final |
|---|---|---|
| Tracks | 4 | 4 |
| Links (dropped by grounding) | 8 (0) | 8 (0) |
| Links load | 8/8 | 8/8 |
| Free when asked | 8/8 | 8/8 |
| Link effectiveness (1 to 5) | 3.25 | 2.88 |
| Usable with what they have (1 to 5) | 5.00 | 5.00 |
| Moves toward their goal (1 to 5) | 4.00 | 4.00 |
| Doable in one sitting (1 to 5) | 3.25 | 2.50 |
| Fits their starting point (1 to 5) | 4.25 | 4.25 |
| Weighted total (1 to 5) | 3.99 | 3.78 |
| Fits time | yes (1200 of 1500 minutes) | yes (1200 of 1500 minutes) |
| Seconds to this version | 54 | 198 |

Seconds by phase: outline 19, draft 34, check 70, rewrite 74, recheck 120, score draft 43, score final 47.

### Office worker automating spreadsheets with Python

| | Draft | Final |
|---|---|---|
| Tracks | 4 | 4 |
| Links (dropped by grounding) | 6 (0) | 5 (0) |
| Links load | 4/6 | 5/5 |
| Free when asked | n/a | n/a |
| Link effectiveness (1 to 5) | 3.88 | 4.50 |
| Usable with what they have (1 to 5) | 4.75 | 4.50 |
| Moves toward their goal (1 to 5) | 4.50 | 4.50 |
| Doable in one sitting (1 to 5) | 4.50 | 4.75 |
| Fits their starting point (1 to 5) | 4.50 | 4.50 |
| Weighted total (1 to 5) | 4.41 | 4.54 |
| Fits time | yes (1710 of 2160 minutes) | yes (1710 of 2160 minutes) |
| Seconds to this version | 54 | 128 |

Seconds by phase: outline 21, draft 33, check 49, rewrite 24, recheck 61, score draft 41, score final 39.

### Phone-only learner reading Japanese kana for a trip

| | Draft | Final |
|---|---|---|
| Tracks | 8 | 8 |
| Links (dropped by grounding) | 14 (0) | 14 (0) |
| Links load | 14/14 | 14/14 |
| Free when asked | 14/14 | 14/14 |
| Link effectiveness (1 to 5) | 3.62 | 3.56 |
| Usable with what they have (1 to 5) | 4.88 | 5.00 |
| Moves toward their goal (1 to 5) | 4.25 | 5.00 |
| Doable in one sitting (1 to 5) | 4.00 | 4.38 |
| Fits their starting point (1 to 5) | 5.00 | 4.88 |
| Weighted total (1 to 5) | 4.33 | 4.53 |
| Fits time | yes (792 of 990 minutes) | yes (792 of 990 minutes) |
| Seconds to this version | 59 | 182 |

Seconds by phase: outline 24, draft 35, check 87, rewrite 36, recheck 91, score draft 47, score final 48.

### Acoustic guitar beginner, free lessons

| | Draft | Final |
|---|---|---|
| Tracks | 8 | 8 |
| Links (dropped by grounding) | 9 (0) | 10 (0) |
| Links load | 9/9 | 10/10 |
| Free when asked | 9/9 | 10/10 |
| Link effectiveness (1 to 5) | 3.38 | 3.38 |
| Usable with what they have (1 to 5) | 5.00 | 5.00 |
| Moves toward their goal (1 to 5) | 4.00 | 3.88 |
| Doable in one sitting (1 to 5) | 5.00 | 5.00 |
| Fits their starting point (1 to 5) | 4.25 | 4.38 |
| Weighted total (1 to 5) | 4.28 | 4.28 |
| Fits time | yes (1240 of 1560 minutes) | yes (1240 of 1560 minutes) |
| Seconds to this version | 66 | 171 |

Seconds by phase: outline 21, draft 45, check 77, rewrite 28, recheck 92, score draft 49, score final 45.

### Watercolor landscapes with a starter set

| | Draft | Final |
|---|---|---|
| Tracks | 5 | 5 |
| Links (dropped by grounding) | 6 (0) | 6 (0) |
| Links load | 6/6 | 6/6 |
| Free when asked | n/a | n/a |
| Link effectiveness (1 to 5) | 3.70 | 3.70 |
| Usable with what they have (1 to 5) | 4.60 | 4.60 |
| Moves toward their goal (1 to 5) | 4.20 | 4.20 |
| Doable in one sitting (1 to 5) | 4.80 | 4.80 |
| Fits their starting point (1 to 5) | 4.60 | 4.60 |
| Weighted total (1 to 5) | 4.33 | 4.33 |
| Fits time | yes (960 of 1200 minutes) | yes (960 of 1200 minutes) |
| Seconds to this version | 53 | 125 |

Seconds by phase: outline 20, draft 32, check 72, score draft 49.

### Arduino electronics with a starter kit

| | Draft | Final |
|---|---|---|
| Tracks | 5 | 6 |
| Links (dropped by grounding) | 5 (0) | 7 (0) |
| Links load | 5/5 | 7/7 |
| Free when asked | 5/5 | 7/7 |
| Link effectiveness (1 to 5) | 3.00 | 3.33 |
| Usable with what they have (1 to 5) | 4.80 | 5.00 |
| Moves toward their goal (1 to 5) | 4.60 | 4.50 |
| Doable in one sitting (1 to 5) | 4.80 | 5.00 |
| Fits their starting point (1 to 5) | 4.40 | 4.67 |
| Weighted total (1 to 5) | 4.25 | 4.43 |
| Fits time | yes (1728 of 2160 minutes) | yes (1728 of 2160 minutes) |
| Seconds to this version | 58 | 206 |

Seconds by phase: outline 26, draft 31, check 109, rewrite 38, recheck 122, score draft 27, score final 41.

### Chess player climbing from 800 to 1200 on free sites

| | Draft | Final |
|---|---|---|
| Tracks | 8 | 9 |
| Links (dropped by grounding) | 6 (2) | 4 (0) |
| Links load | 2/6 | 1/4 |
| Free when asked | 6/6 | 4/4 |
| Link effectiveness (1 to 5) | 3.00 | 3.50 |
| Usable with what they have (1 to 5) | 5.00 | 5.00 |
| Moves toward their goal (1 to 5) | 4.88 | 4.89 |
| Doable in one sitting (1 to 5) | 3.50 | 4.11 |
| Fits their starting point (1 to 5) | 4.62 | 5.00 |
| Weighted total (1 to 5) | 4.27 | 4.64 |
| Fits time | yes (2340 of 2914 minutes) | yes (2340 of 2914 minutes) |
| Seconds to this version | 56 | 194 |

Seconds by phase: outline 25, draft 30, check 97, rewrite 41, recheck 81, score draft 46, score final 46.

## Notes on each failure

### Blender from zero, free only

- Draft, Link effectiveness, Install Blender and tour the screen (2.5): https://docs.blender.org/manual/en/latest/getting_started/installing/windows.html: This is the official Blender Manual address for installing on Windows, and it's free with no account. But the text shown is only the side menu and a donation banner. None of the installer or zip instructions appear, so I can't confirm it explains the difference.; https://www.youtube.com/playlist?list=PLjEaoINr3zgEPv5y--4MKpciLaoQYZB1Z: The page title says 'Blender 4.0 Beginner Donut Tutorial (Old)', but the plan lists it as '(Newest)'. Its menus may not match the current Blender, which the manual pages show as 5.3. No video or chapter names are shown, so I can't check that the Intro, Download and Interface chapters exist.
- Draft, Link effectiveness, Add, select, move, rotate and scale (2.5): https://www.youtube.com/watch?v=2hKs8L3qZ5w: Only YouTube's footer came through. There's no video title or description, so I can't confirm it teaches move, rotate and scale or the axis-lock keys.; https://docs.blender.org/manual/en/2.80/modeling/meshes/editing/basics/move_rotate_scale.html: This is the old 2.80 manual page for Edit Mode, about moving vertices, edges and faces. The track tells the learner to stay in Object Mode, so this page points the other way and could cause the exact mistake the track warns about. It names G, R and S but leaves axis locking and typed numbers to another page.
- Draft, Link effectiveness, Build a rough room and render it (2): https://www.youtube.com/playlist?list=PLjEaoINr3zgEPv5y--4MKpciLaoQYZB1Z: The same playlist as page 2, labelled 'Old' rather than 'Newest'. It's a donut project, not a room blockout. No video or chapter is shown that covers shape layout, camera setup, F12 rendering or saving the render, and the track gives no chapter to follow.
- Recheck, gap left: Once Emulate Numpad is on, "Numpad 0" means the 0 key on the number row along the top of your keyboard, and no track says this; if it confuses you, use View > Cameras > Active Camera instead.

### AP Calculus BC student, Taylor series before the exam

- Final, Doable in one sitting, Ratio test and alternating series test (2): Two worked examples, 7 keyed problems and then 8 more Lamar problems, each checked and corrected, is well over an hour. Expect about 75 minutes or more.
- Final, Doable in one sitting, Mixed set: 15 series, name the test (2): The 15 justified problems, checking them, writing a line for each miss and making 2 new series per miss type will likely go past an hour. The redo step is set for the next day, so the track itself plans a second sitting.
- Final, Link effectiveness, Mixed set: 15 series, name the test (2.5): https://tutorial.math.lamar.edu/classes/calcii/seriesstrategy.aspx: Only the Algebra menu came through. The address fits the Strategy for Series page, which the checklist step needs, but its content isn't visible.; https://tutorial.math.lamar.edu/Problems/CalcII/EstimatingSeries.aspx: Only the Algebra menu came through. The address points to Estimating the Value of a Series practice problems, which is about estimating sums, not choosing the right test. That makes it a weak match for this track even if it loads properly.
- Checker, draft problem: p-series, harmonic series, comparison tests: This free Lamar page has 10 comparison problems with solutions, but it has no worked examples and none of the four series in step 4, so you can't check those four against it, and the 'two worked examples' are on a separate Notes page.
- Checker, draft gap: Step 3 of Track 1 asks you to check three series in Khan's practice feedback, but those exact series aren't in Khan's sets, so you'll have no key for them.
- Checker, draft gap: Step 4 of Track 2 asks you to check four series against the Lamar solutions, but none of those four is on the Lamar problem page.
- Checker, draft gap: Step 4 of Track 3 gives you four series to test but no answer key at all.
- Checker, draft gap: The Lamar worked examples Track 2 asks you to copy are on Lamar's separate Notes page, which you'll have to find from the problems page yourself.
- Recheck, problem left: Partial sums, geometric series, nth-term test: This free page loads and defines convergence as the limit of the partial sums, but its partial sums appear only as symbols, with no worked example in numbers, so there is nothing to 'follow' in Step 1; just use the 1/2 + 1/4 + ... example the track gives you.
- Recheck, problem left: Mixed set: 15 series, name the test: This page doesn't fit the track: each problem tells you which test to use and asks you to estimate the series' value, one even uses the integral test you haven't learned, and no step in the track uses it, so you can skip it.

### Office worker automating spreadsheets with Python

- Draft, Real links that load: https://realpython.com/python-traceback/ (403)
- Draft, Real links that load: https://realpython.com/python-virtual-environments-a-primer/ (403)
- Recheck, gap left: If you have to use Notepad instead of VS Code, no track shows you how to move into your monday-report folder in PowerShell with cd before running your script.
- Recheck, gap left: If you use Notepad, no track says to set 'Save as type' to 'All files' so your script saves as list_reports.py and not list_reports.py.txt.

### Phone-only learner reading Japanese kana for a trip

- Recheck, problem left: The S row and し: The S row readings, including し = shi, are right, but さ and き mainly differ because き has an extra horizontal line, not in how the strokes connect (both can be written joined or separate).

### Acoustic guitar beginner, free lessons

- Checker, draft problem: Em and Am side by side: This free JustinGuitar video teaches '3 Easy Songs on Guitar using Em and Am', which means changing chords, but this sitting says not to change yet, so for step 5 rewatch the Em or Am video instead.

### Arduino electronics with a starter kit

- Checker, draft gap: If no COM port appears even with a good cable, your Elegoo board may need the free CH340 USB driver (CH341SER) from Elegoo's site, and no track covers installing it.
- Checker, draft gap: No track explains which breadboard holes are connected (the short rows of five and the long side rails), and Track 3 assumes you know this.
- Recheck, gap left: The no-port fixes in Track 1 use Windows Device Manager; if your laptop is a Mac or runs Linux, you'll need that system's own way of checking the port and installing drivers.

### Chess player climbing from 800 to 1200 on free sites

- Draft, Real links that load: https://lichess.org/training/hangingPiece (403)
- Draft, Real links that load: https://chess-grandmaster.com/how-to-avoid-blunders-a-checklist-for-every-move/ (410)
- Draft, Real links that load: https://lichess.org/training/hangingPiece (403)
- Draft, Real links that load: https://lichess.org/@/lichess/blog/learn-from-your-mistakes/WFvLpiQA (403)
- Draft, Link effectiveness, Build your 4-question checklist (1): https://chess-grandmaster.com/how-to-avoid-blunders-a-checklist-for-every-move/: gone (410)
- Draft, Doable in one sitting, Game 1 and 2: play slowly (2): It's planned at 40 minutes, a third over your 30-minute sitting. Two 10+0 games can take up to 20 minutes each before you even tally, and the 'or longer' time controls make it worse.
- Draft, Doable in one sitting, Review losses 2 and 3 (2): It's planned at 40 minutes against your 30-minute sitting. A full guess-check-label review of two games plus building the combined list is a clear overrun.
- Draft, Doable in one sitting, Games 3 to 5 and final check (1): Three 10+0 games can take up to 60 minutes before tallies and deliverables. Even the 40 listed minutes is over your 30. This clearly needs two sittings or more.
- Final, Real links that load: https://lichess.org/paste (403)
- Final, Real links that load: https://lichess.org/training/hangingPiece (403)
- Final, Real links that load: https://lichess.org/@/lichess/blog/learn-from-your-mistakes/WFvLpiQA (403)
- Checker, draft problem: Build your 4-question checklist: This link's page doesn't exist.
- Checker, draft gap: Track 8 asks for 3 slow 10+0 games in 40 minutes, but they can take up to 60 minutes, so you'll need to play them in two sittings or give that track more time.
- Checker, draft gap: Tracks 5, 7 and 8 are 40 minutes each, longer than the 30-minute sessions you said you like.
- Checker, draft gap: Track 1 expects your recent rapid losses to be on Lichess; if your 800 games were on another site, you'd need to import them, and no track shows you how.
- Checker, draft gap: Track 3's checklist article no longer exists, so use the four questions written in the track as your base.
