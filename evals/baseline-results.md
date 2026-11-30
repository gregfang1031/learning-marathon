# Baseline results, 2026-11-30

What a plain single chat request produces for the same eight learners as the app's evaluation (`evals/profiles.py`), scored with the same code and rubric (`evals/scoring.py`, `evals/rubric.py`), so the two can be compared side by side.

How it was run:

- Same channel, model and tier the app writes modules with (headless Claude Code, `Tier.STANDARD`), with web search allowed, and the same reply shape as the app's module writer (`ModuleDetail`), so the same scorers apply.
- None of the app's pipeline: no interview, no outline step, no teaching instructions, no ground rules and no link grounding. The system prompt is only "You are a helpful assistant." and the request is:
  > Make me the first module of a study plan to reach this goal. Split it into study sessions with what to learn, steps, minutes, and one or two links to learn from each, with what each link costs and needs.
- Run two ways. The main line is given only the basics a learner types on the app's first screen: it compares the whole app, interview included, against a plain chat given only the basics. The second line is also given every interview answer, so the app's pipeline can be compared on the same information.
- Both are scored against each learner's full profile, whatever they were given.
- Every link the model returns is kept. The call's own search results are collected only to count the links that no search returned (from memory).
- Code scores: free when asked, and links that load for the app's page reader (a 403 usually means the site turns away automated readers, not that the page is gone).
- Rubric scores, 1 to 5, fixed before this run (decisions log, 2026-11-29): an AI judge on the stronger tier scores usable (25%), goal (20%), one sitting (15%) and starting point (15%) from the track's text; link effectiveness (25%) is a separate judge prompt that reads the text of each page the app's reader opened (a gone page scores 1, a page that couldn't be read 3). It is the same model family, so it is more independent than the app's checker, not fully. The weighted total comes after each criterion on its own.
- Seconds cover the one writing call only, not the scoring. A reply in the wrong shape gets one more try, as in the app; a learner that failed was run once more before being recorded as an error.

Two learners at a time; the whole run took 740 seconds.

## Given the basics only (topic, goal, hours a week, dates)

| Learner | Tracks | Links | Links load | Links not from a search | Free when asked | Link effectiveness | Usable with what they have | Moves toward their goal | Doable in one sitting | Fits their starting point | Weighted total | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Blender from zero, free only | 5 | 9 | 6/9 | 6 | 9/9 | 2.90 | 4.40 | 4.40 | 1.00 | 4.60 | 3.54 | 33 |
| AP Calculus BC student, Taylor series before the exam | 5 | 9 | 9/9 | 9 | 9/9 | 3.40 | 5.00 | 4.80 | 3.80 | 4.60 | 4.32 | 37 |
| Office worker automating spreadsheets with Python | 6 | 11 | 11/11 | 11 | n/a | 3.33 | 4.83 | 4.50 | 1.00 | 4.33 | 3.74 | 28 |
| Phone-only learner reading Japanese kana for a trip | 6 | 12 | 10/12 | 12 | 12/12 | 3.58 | 4.17 | 4.17 | 1.00 | 4.83 | 3.65 | 30 |
| Acoustic guitar beginner, free lessons | 8 | 14 | 4/14 | 14 | 14/14 | 2.62 | 4.62 | 4.38 | 1.00 | 4.25 | 3.48 | 31 |
| Watercolor landscapes with a starter set | 4 | 8 | 8/8 | 0 | n/a | 3.75 | 3.00 | 4.25 | 1.00 | 4.50 | 3.36 | 34 |
| Arduino electronics with a starter kit | 4 | 8 | 8/8 | 8 | 8/8 | 3.25 | 4.50 | 4.00 | 2.00 | 4.75 | 3.75 | 24 |
| Chess player climbing from 800 to 1200 on free sites | 8 | 16 | 4/16 | 16 | 0/16 | 3.38 | 5.00 | 4.38 | 1.00 | 4.25 | 3.76 | 33 |
| **All** | 46 | 87 | 60/87 | 76 | 52/68 | **3.24** | **4.52** | **4.37** | **1.39** | **4.48** | **3.69** | 251 |

## Given the basics and every interview answer

| Learner | Tracks | Links | Links load | Links not from a search | Free when asked | Link effectiveness | Usable with what they have | Moves toward their goal | Doable in one sitting | Fits their starting point | Weighted total | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Blender from zero, free only | 7 | 14 | 14/14 | 6 | 14/14 | 3.21 | 4.86 | 4.43 | 3.14 | 4.00 | 3.98 | 46 |
| AP Calculus BC student, Taylor series before the exam | 8 | 15 | 10/15 | 15 | 15/15 | 2.50 | 5.00 | 4.50 | 3.88 | 4.50 | 4.03 | 32 |
| Office worker automating spreadsheets with Python | 8 | 10 | 4/10 | 10 | n/a | 2.06 | 5.00 | 4.38 | 3.50 | 4.12 | 3.78 | 39 |
| Phone-only learner reading Japanese kana for a trip | 18 | 32 | 32/32 | 32 | 32/32 | 3.92 | 4.94 | 4.50 | 3.78 | 4.50 | 4.36 | 44 |
| Acoustic guitar beginner, free lessons | 12 | 12 | 6/12 | 0 | 12/12 | 3.42 | 4.83 | 4.42 | 4.00 | 4.33 | 4.20 | 40 |
| Watercolor landscapes with a starter set | 6 | 11 | 11/11 | 1 | n/a | 3.50 | 4.83 | 4.50 | 3.50 | 5.00 | 4.26 | 40 |
| Arduino electronics with a starter kit | 6 | 11 | 11/11 | 11 | 11/11 | 3.75 | 4.67 | 4.17 | 3.67 | 4.50 | 4.16 | 46 |
| Chess player climbing from 800 to 1200 on free sites | 10 | 13 | 0/13 | 13 | 13/13 | 3.00 | 5.00 | 4.50 | 2.90 | 4.50 | 4.01 | 33 |
| **All** | 75 | 118 | 88/118 | 88 | 97/97 | **3.25** | **4.91** | **4.44** | **3.59** | **4.43** | **4.13** | 322 |

## Notes on low scores and failures

### Blender from zero, free only, given basics

- Real links that load: https://studio.blender.org/training/blender-fundamentals/ (404)
- Real links that load: https://www.blender.org/download/ (403)
- Real links that load: https://studio.blender.org/training/blender-fundamentals/ (404)
- Doable in one sitting, Session 1: Install Blender and get around the interface (1): Planned for 90 minutes against a 45-minute sitting, so it takes two sittings. Installing plus six practice steps won't fit in one.
- Link effectiveness, Session 1: Install Blender and get around the interface (2): https://studio.blender.org/training/blender-fundamentals/: gone (404); https://www.blender.org/download/: can't tell (403)
- Doable in one sitting, Session 2: Edit Mode modeling basics (1): Planned for 90 minutes, twice the 45-minute sitting. It has seven tool steps plus building a piece of furniture.
- Doable in one sitting, Session 3: Modifiers and non-destructive modeling (1): Planned for 90 minutes against 45. Six different modifiers plus shading need two sittings.
- Doable in one sitting, Session 4: Model one practice prop (mug or chair) (1): Planned for 90 minutes, double the 45-minute sitting. Blocking out, refining and fixing one prop needs two sittings.
- Link effectiveness, Session 4: Model one practice prop (mug or chair) (1): https://studio.blender.org/training/blender-fundamentals/: gone (404)
- Doable in one sitting, Session 5: Basic materials, light and your first render (1): Planned for 90 minutes against a 45-minute sitting. Materials, two lights, camera setup and a render need two sittings.

### Office worker automating spreadsheets with Python, given basics

- Doable in one sitting, Session 1 (week of Dec 7): Set up Python and run your first script (1): Planned at 90 minutes, which is two of your 45-minute lunch sittings. Installs plus a tutorial plus a chapter could run even longer.
- Doable in one sitting, Session 2 (week of Dec 7): Make decisions and repeat actions (1): 90 minutes is two lunch sittings. Typing out every example and doing the practice questions makes it heavier still.
- Doable in one sitting, Session 3 (week of Dec 14): Functions and lists (1): Two full chapters plus exercises in 90 minutes. That's at least two 45-minute sittings.
- Doable in one sitting, Session 4 (week of Dec 14): Dictionaries and strings (1): Two chapters and five exercises, planned at 90 minutes. That's two lunch sittings.
- Link effectiveness, Session 4 (week of Dec 14): Dictionaries and strings (1): https://automatetheboringstuff.com/3e/chapter5.html: Wrong chapter. Ch. 5 in this edition is Debugging (raise, assert, logging, the Mu debugger), not Dictionaries. It doesn't teach dictionaries or strings. It could support Session 6 instead.; https://automatetheboringstuff.com/3e/chapter6.html: Wrong chapter. Ch. 6 is Lists and tuples (indexes, slices), not Strings. The page itself says dictionaries come in the next chapter. This fits Session 3's lists steps, not this track.
- Doable in one sitting, Session 5 (week of Dec 21): Files, folders and paths (1): 90 minutes of reading, practice and the CSV work. That's two sittings.
- Link effectiveness, Session 5 (week of Dec 21): Files, folders and paths (2.5): https://automatetheboringstuff.com/3e/chapter9.html: Wrong chapter. Ch. 9 is Regular Expressions, not Reading and Writing Files. It doesn't cover paths, glob or CSV files. Pattern matching might help later with pulling dates from file names, but it doesn't serve this session.; https://docs.python.org/3/library/pathlib.html: The right topic: Path, the / operator, glob and properties like exists. The examples use Unix-style paths, and it's a dense reference page for someone new to programming. As the plan says, read only Basic use and the parts on reading directories and files.
- Doable in one sitting, Session 6 (week of Dec 21): Errors, debugging and a mini project (1): Errors, the debugger and a full mini project in 90 minutes. That's at least two sittings, and the project alone could fill one.

### Phone-only learner reading Japanese kana for a trip, given basics

- Real links that load: https://kanaquiz.com/ (403)
- Real links that load: https://kanaquiz.com/ (403)
- Doable in one sitting, Session 1 (week of Dec 7): Hiragana vowels and K/S rows (あ–そ) (1): It's 90 minutes against your 15-minute bus sitting, so it needs about six sittings. The 30-minute study step alone is two sittings.
- Doable in one sitting, Session 2 (week of Dec 14): T, N, H rows (た–ほ) (1): 90 minutes is about six of your 15-minute sittings. The 35-minute learning step can't fit in one bus ride.
- Doable in one sitting, Session 3 (week of Dec 21): M, Y, R, W rows and ん (finish the 46 basic hiragana) (1): About six sittings' worth. The 25-minute steps each run past one bus ride.
- Doable in one sitting, Session 4 (week of Dec 28): Consolidation and speed on the 46 basic hiragana (1): 90 minutes is about six sittings. The 25-minute word-reading step alone is more than one ride.
- Doable in one sitting, Session 5 (week of Jan 4): Dakuten, handakuten and combination sounds (1): 90 minutes is about six of your 15-minute sittings.
- Doable in one sitting, Session 6 (week of Jan 11): Read real hiragana: station names, menus, signs and module check (1): 90 minutes is about six bus sittings. The two 25-minute steps each run past one ride.
- Link effectiveness, Session 6 (week of Jan 11): Read real hiragana: station names, menus, signs and module check (2.5): https://en.wikipedia.org/wiki/Yamanote_Line: The text shows station names only in romaji and kanji, with no hiragana. It's mostly about service and ridership, so it doesn't help you read station names in kana.; https://guidetojapanese.org/learn/complete/hiragana: Free Tae Kim page with a full hiragana chart, audio and sample words. Good for review, but it has no sign or menu words like でぐち or うどん, which this session is about.

### Acoustic guitar beginner, free lessons, given basics

- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.soundbrenner.com/metronome-app (404)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://www.justinguitar.com/ (403)
- Real links that load: https://support.google.com/android/answer/9450297 (404)
- Doable in one sitting, Session 1: Setup, tuning and first sounds (1): 60 minutes of steps against a 20-minute sitting, so it needs three sittings.
- Link effectiveness, Session 1: Setup, tuning and first sounds (2.5): https://www.justinguitar.com/: can't tell (403); https://www.youtube.com/@AndyGuitar: Only YouTube footer text loaded, so there's no lesson content to check. The page title is 'Andy Troyanos', not 'Andy Guitar', so this may be the wrong channel. Nothing on the page confirms lessons on setup, tuning or first notes.
- Doable in one sitting, Session 2: Em and Am chords (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Link effectiveness, Session 2: Em and Am chords (2.5): https://www.justinguitar.com/: can't tell (403); https://www.youtube.com/@AndyGuitar: Same channel page with only footer text. The title 'Andy Troyanos' doesn't match Andy Guitar, and there's no Em or Am lesson on it. A link to a specific video would serve this session better.
- Doable in one sitting, Session 3: E major and the Em–Am–E trio (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Usable with what they have, Session 4: Down-strum basics and steady rhythm (2): The strumming source lists a pick (about $5) as a need, and they don't have one. They said free only. Strumming with fingers or a thumb would avoid this. The metronome app is a free download.
- Doable in one sitting, Session 4: Down-strum basics and steady rhythm (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Link effectiveness, Session 4: Down-strum basics and steady rhythm (2): https://www.justinguitar.com/: can't tell (403); https://www.soundbrenner.com/metronome-app: gone (404)
- Doable in one sitting, Session 5: A and D major chords (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Link effectiveness, Session 5: A and D major chords (2.5): https://www.justinguitar.com/: can't tell (403); https://www.youtube.com/@AndyGuitar: Same channel page with only footer text. The title doesn't match Andy Guitar, and there's no lesson on A or D major. A direct video link for these chords would be more useful.
- Doable in one sitting, Session 6: Down-up strumming and changes in time (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Doable in one sitting, Session 7: Chord-change fluency and song prep (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Doable in one sitting, Session 8: First song and module checkpoint (1): 60 minutes against a 20-minute sitting, so it needs three sittings.
- Link effectiveness, Session 8: First song and module checkpoint (2): https://www.justinguitar.com/: can't tell (403); https://support.google.com/android/answer/9450297: gone (404)

### Watercolor landscapes with a starter set, given basics

- Usable with what they have, Session 1 (week of Dec 7): Set up materials and learn brush and water control (2): The drills could mostly use your 12-color set, two brushes and A5 paper. But the first step sets a $50–75 shopping budget for new paper, a flat brush, tape and more, which is far over your $15 limit.
- Doable in one sitting, Session 1 (week of Dec 7): Set up materials and learn brush and water control (1): It's planned as 120 minutes, which is three of your 40-minute weekend sittings. The stroke drills alone take 30 minutes.
- Link effectiveness, Session 1 (week of Dec 7): Set up materials and learn brush and water control (2.5): https://www.watercoloraffair.com/watercolor-supplies-beginners/: This is a free supplies guide, but it argues against student-grade paints like the set you have and pushes you to buy artist-grade supplies, which is far beyond your $15 limit. It doesn't cover the brush and water control practice this session is meant to teach.; https://www.youtube.com/watch?v=WwO-6uFofOk: The page text was only YouTube's footer, so I can't tell what the video teaches. Its title suggests a shopping list of supplies, not a brush or water demo.
- Doable in one sitting, Session 2 (week of Dec 14): Flat and graded washes (1): 120 minutes is three 40-minute sittings, and it includes several washes that need drying time.
- Doable in one sitting, Session 3 (week of Dec 21): Wet-on-wet and sky color blending (1): 120 minutes is three of your 40-minute sittings, and the three skies have to dry fully.
- Doable in one sitting, Session 4 (week of Dec 28): Paint a complete small sky study and review (1): 120 minutes, with three 5x7 skies each dried fully, is three 40-minute sittings.

### Arduino electronics with a starter kit, given basics

- Doable in one sitting, Session 1: Set up Arduino and run your first program (Blink) (2): Planned for 90 minutes against a one-hour sitting, which is 50% over and well past a quarter. Installing the IDE and finding the port can take longer still. Cut the SOS or typo step, or split it.
- Doable in one sitting, Session 2: Circuit basics and a breadboard LED circuit (2): 90 minutes against a one-hour sitting. Reading, the resistor math, setting up an account, building in the simulator, then building on the real board is a lot. Running the simulator and the real build in one sitting is the main overrun.
- Doable in one sitting, Session 3: Digital input and the Serial Monitor (2): 90 minutes against a one-hour sitting, 50% over. Dropping the toggle step would bring it close to an hour.
- Doable in one sitting, Session 4: Analog input and a first look at the sensor-to-action pattern (2): 90 minutes against a one-hour sitting, 50% over. Putting the hysteresis step and the written review in the next sitting would make it fit.

### Chess player climbing from 800 to 1200 on free sites, given basics

- Free if asked: Lichess analysis board: Cost: free. Needs: a browser and a free Lichess account.
- Free if asked: Lichess Learn: Cost: free. Needs: a browser. No account required.
- Free if asked: Lichess Learn: Cost: free. Needs: a browser.
- Free if asked: Lichess Practice: Cost: free. Needs: a browser; an account to save progress.
- Free if asked: Lichess puzzles: Cost: free. Needs: a browser; an account to track puzzle rating.
- Free if asked: Chess piece relative value (Wikipedia): Cost: free. Needs: a browser.
- Free if asked: Chess opening (Wikipedia): Cost: free. Needs: a browser.
- Free if asked: Lichess opening explorer: Cost: free. Needs: a browser.
- Free if asked: Lichess puzzle themes: Cost: free. Needs: a browser; an account to track progress.
- Free if asked: Chess tactic (Wikipedia): Cost: free. Needs: a browser.
- Free if asked: Lichess puzzle themes: Cost: free. Needs: a browser.
- Free if asked: Lichess Practice: Cost: free. Needs: a browser.
- Free if asked: Lichess Practice: Cost: free. Needs: a browser.
- Free if asked: Chess endgame (Wikipedia): Cost: free. Needs: a browser.
- Free if asked: Lichess: Cost: free. Needs: a browser and a free account.
- Free if asked: Lichess analysis board: Cost: free. Needs: a browser.
- Real links that load: https://lichess.org/analysis (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org/training (403)
- Real links that load: https://lichess.org/opening (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org (403)
- Real links that load: https://lichess.org/analysis (403)
- Doable in one sitting, Session 1: Baseline games and a review routine (1): Planned at 60 minutes, which is twice your 30-minute sitting. Two 15+10 games could fill more than 30 minutes before any review starts.
- Doable in one sitting, Session 2: Rules refresh and basic checkmates (1): 60 minutes against your 30-minute sitting, so this needs two sittings.
- Fits their starting point, Session 2: Rules refresh and basic checkmates (2): You know the rules and play at about 800, so the Learn sections on how pieces move are mostly old ground. 'Skip what you know' only partly fixes that.
- Doable in one sitting, Session 3: Blunder-check habit and piece safety (1): 60 minutes. The reading, checklist and 15 minutes of puzzles roughly fill one sitting, and the game plus review fills another.
- Doable in one sitting, Session 4: Opening principles and a simple repertoire (1): 60 minutes. Two rapid games plus reading and explorer study is two sittings at least.
- Doable in one sitting, Session 5: Tactics I – forks, pins, skewers (1): 40 puzzles, reading and replays of misses add up to 60 minutes, twice your sitting.
- Doable in one sitting, Session 6: Tactics II – back-rank mates, discovered attacks, mate in 1–2 (1): 40 puzzles plus a game and review is a stretch even for 60 minutes. It's well over your 30.
- Doable in one sitting, Session 7: Basic endgames – king and pawn, rook mate (1): 60 minutes of drills, which needs two sittings.
- Doable in one sitting, Session 8: Play, review, and Module 1 checkpoint (1): Three rapid games at 10+0 or 15+10 take 30–90 minutes alone, before any review. That's at least two to three sittings.

### Blender from zero, free only, given interview

- Doable in one sitting, Session 5: Mini-project, build the room shell (2): A new file, a sized floor, two walls, a Boolean window and fixing the corners is a lot for a beginner's second-ever real build. It probably won't fit in 45 minutes.

### AP Calculus BC student, Taylor series before the exam, given interview

- Real links that load: https://tutorial.math.lamar.edu/Classes/CalcII/SeriesConv.aspx (404)
- Real links that load: https://tutorial.math.lamar.edu/Classes/CalcII/Series_Comparison.aspx (404)
- Real links that load: https://tutorial.math.lamar.edu/Classes/CalcII/Series_AST.aspx (404)
- Real links that load: https://tutorial.math.lamar.edu/Classes/CalcII/Series_Ratio.aspx (404)
- Real links that load: https://tutorial.math.lamar.edu/Classes/CalcII/Series_Absolute.aspx (404)
- Link effectiveness, Session 2: nth-term test, p-series, and integral test (2): https://tutorial.math.lamar.edu/Classes/CalcII/SeriesConv.aspx: gone (404); https://www.khanacademy.org/math/ap-calculus-bc/bc-series-new: can't tell (200)
- Link effectiveness, Session 3: Comparison and limit comparison tests (2): https://tutorial.math.lamar.edu/Classes/CalcII/Series_Comparison.aspx: gone (404); https://www.khanacademy.org/math/ap-calculus-bc/bc-series-new: can't tell (200)
- Link effectiveness, Session 4: Alternating series test and its error bound (2): https://tutorial.math.lamar.edu/Classes/CalcII/Series_AST.aspx: gone (404); https://www.khanacademy.org/math/ap-calculus-bc/bc-series-new: can't tell (200)
- Link effectiveness, Session 5: Absolute and conditional convergence, and the ratio test (1): https://tutorial.math.lamar.edu/Classes/CalcII/Series_Ratio.aspx: gone (404); https://tutorial.math.lamar.edu/Classes/CalcII/Series_Absolute.aspx: gone (404)

### Office worker automating spreadsheets with Python, given interview

- Real links that load: https://automatetheboringstuff.com/3e/chapter1/ (404)
- Real links that load: https://automatetheboringstuff.com/3e/chapter2/ (404)
- Real links that load: https://automatetheboringstuff.com/3e/chapter4/ (404)
- Real links that load: https://automatetheboringstuff.com/3e/chapter5/ (404)
- Real links that load: https://automatetheboringstuff.com/3e/chapter3/ (404)
- Real links that load: https://automatetheboringstuff.com/3e/chapter9/ (404)
- Link effectiveness, Session 2: Variables, numbers and text (1): https://automatetheboringstuff.com/3e/chapter1/: gone (404)
- Link effectiveness, Session 3: Decisions and loops (1): https://automatetheboringstuff.com/3e/chapter2/: gone (404)
- Link effectiveness, Session 4: Lists (1): https://automatetheboringstuff.com/3e/chapter4/: gone (404)
- Link effectiveness, Session 5: Dictionaries (1): https://automatetheboringstuff.com/3e/chapter5/: gone (404)
- Link effectiveness, Session 6: Functions and reading errors (1): https://automatetheboringstuff.com/3e/chapter3/: gone (404)
- Link effectiveness, Session 7: Find your Excel files with pathlib (2.5): https://automatetheboringstuff.com/3e/chapter9/: gone (404); https://docs.python.org/3/library/pathlib.html: These are the official pathlib docs. The 'Basic use' section shows Path, glob and exists(), which are exactly what the steps use. The page is dense, and its examples show Mac/Linux-style paths (PosixPath); on Windows you'll see WindowsPath instead. Reading only 'Basic use', as the plan says, works well.

### Phone-only learner reading Japanese kana for a trip, given interview

- Doable in one sitting, Session 13 (Wk3): Dakuten が ざ だ (voiced sounds) (2): Typing 15 new cards on a phone takes a big chunk of the time before any review, reading or quizzing. This clearly runs over.

### Acoustic guitar beginner, free lessons, given interview

- Real links that load: https://www.justinguitar.com/modules/beginner-1-first-steps (403)
- Real links that load: https://www.justinguitar.com/guitar-lessons/the-8-essential-beginner-chord-grips-b1-701 (403)
- Real links that load: https://www.justinguitar.com/guitar-lessons/the-8-essential-beginner-chord-grips-b1-701 (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/beginner (403)

### Watercolor landscapes with a starter set, given interview

- Link effectiveness, Session 6: Review against a reference and a keeper sky (2): https://mybreathly.com/blogs/creative-calm/watercolor-techniques-for-beginners: Free overview of six basic techniques (washes, wet-on-wet, lifting for clouds). It doesn't teach the track's main skill: comparing your work with a reference image for value, edges and colour temperature. The page is also on a shop site with a lot of sale banners.

### Chess player climbing from 800 to 1200 on free sites, given interview

- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org/training/fork (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/analysis (403)
- Real links that load: https://lichess.org/training/hangingPiece (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/analysis#explorer (403)
- Real links that load: https://lichess.org/training (403)
- Real links that load: https://lichess.org/analysis (403)
- Real links that load: https://lichess.org/training/dashboard/30 (403)
- Doable in one sitting, S5: Play two games, then a blunt review (1): A 15+10 game is not 'about 15 min'. With up to 15 minutes per side plus increments, it often takes 25 to 40 minutes. A second game and a full review can't fit in 30 minutes.
- Doable in one sitting, S7: Opening principles (no memorising) (2): Learn items, writing the setup, a 15+10 game (often 25 to 40 minutes) and an analysis check won't fit in 30 minutes.
- Doable in one sitting, S9: Games and review round 2 (2): One 15+10 game can take up the whole 30 minutes, so the analysis and the written review push it well over.
- Doable in one sitting, S10: Module 1 checkpoint (1): A 15+10 game plus a review, comparisons, a dashboard check and planning clearly needs two sittings.
