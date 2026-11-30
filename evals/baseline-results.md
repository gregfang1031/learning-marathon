# Baseline results, 2026-11-29

What a plain single chat request produces for the same eight learners as the app's evaluation (`evals/profiles.py`), scored with the same code (`evals/scoring.py`), so the two can be compared side by side.

How the comparison is kept fair:

- Same channel, model and tier the app writes modules with (headless Claude Code, `Tier.STANDARD`), with web search allowed, and the same reply shape as the app's module writer (`ModuleDetail`), so the same scorers apply.
- The same facts about each learner: topic, goal, hours per week, dates and every interview answer, given as one plain paragraph.
- None of the app's pipeline: no interview structure, no outline step, no teaching instructions, no ground rules and no link grounding. The system prompt is only "You are a helpful assistant." and the request is:
  > Make me the first module of a study plan to reach this goal. Split it into study sessions with what to learn, steps, minutes, and one or two links to learn from each, with what each link costs and needs.
- Every link the model returns is kept. The call's own search results are collected only to count the links that no search returned (from memory).
- Scored by `free_where_asked`, `links_load` (the app's own page opener) and the same AI judge on the stronger tier, for usable with what they have and doable in one sitting.
- A 403 from the page opener usually means the site turns away automated readers, not that the page is gone; a 404 means the page isn't there. The app's evaluation uses the same opener, so both are held to the same test.
- Seconds cover the one writing call only, not the judge or the link checks. A reply in the wrong shape gets one more try, as in the app; a profile that failed was run once more before being recorded as an error.

Run with at most two learners at once; the whole run took 293 seconds.

| Learner | Tracks | Links | Links load | Links not from a search | Free when asked | Usable | One sitting | Seconds |
|---|---|---|---|---|---|---|---|---|
| Blender from zero, free only | 8 | 10 | 9/10 | 0 | 10/10 | 8/8 | 8/8 | 43 |
| AP Calculus BC student, Taylor series before the exam | 5 | 10 | 10/10 | 0 | 10/10 | 5/5 | 5/5 | 36 |
| Office worker automating spreadsheets with Python | 8 | 11 | 11/11 | 11 | n/a | 7/8 | 5/8 | 35 |
| Phone-only learner reading Japanese kana for a trip | 12 | 24 | 24/24 | 24 | 24/24 | 12/12 | 11/12 | 37 |
| Acoustic guitar beginner, free lessons | 12 | 12 | 1/12 | 0 | 12/12 | 12/12 | 11/12 | 40 |
| Watercolor landscapes with a starter set | 6 | 12 | 11/12 | 0 | n/a | 6/6 | 6/6 | 65 |
| Arduino electronics with a starter kit | 7 | 14 | 13/14 | 14 | 14/14 | 7/7 | 6/7 | 43 |
| Chess player climbing from 800 to 1200 on free sites | 8 | 11 | 0/11 | 11 | 11/11 | 8/8 | 4/8 | 36 |
| **Total** | 66 | 104 | 79/104 | 60 | 81/81 | 65/66 | 56/66 | 334 |

## Failure notes

### Blender from zero, free only

- Real links that load: https://www.blender.org/download/requirements/ (403)

### Office worker automating spreadsheets with Python

- Usable with what they have: Session 1: Install Python and run your first script: Step 3 has you install VS Code and its Python extension, and step 5 runs commands in VS Code's terminal. You only said your laptop can install Python, not VS Code. IDLE comes with Python and could be used instead.
- Doable in one sitting: Session 3: Making decisions and repeating steps: Step 1 is the whole of Chapter 2, which is long, with every example typed in. Then come four more coding tasks and a notes step. Reading the full chapter alone could use most of the 45 minutes.
- Doable in one sitting: Session 4: Functions and reading error messages: You read the chapter, then write two functions, practise tracebacks and add try/except. Also, pulling the week number out of 'Sales_Week_49.xlsx' needs string slicing or split(), which earlier sessions haven't covered. That's likely more than 45 minutes.
- Doable in one sitting: Session 8: Mini-project: list and check this week's reports: There are seven steps, and they're all new: skipping temp files, file size and date formatting (which needs datetime, not covered yet), the week-number function, a dictionary, a count check, two runs, and then opening the reports to note their columns and sheet names. That's too much for one 45-minute sitting at this stage.

### Phone-only learner reading Japanese kana for a trip

- Doable in one sitting: S9: Review checkpoint 2 (first 35 kana): The 7-minute and 5-minute quizzes take 12 of the 15 minutes. That leaves about 3 minutes to re-read the mnemonics for every character on the problem list, which by now covers 35 kana, and to note look-alikes. That will likely run over.

### Acoustic guitar beginner, free lessons

- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/modules/beginner-1-first-steps (403)
- Real links that load: https://www.justinguitar.com/guitar-lessons/the-8-essential-beginner-chord-grips-b1-701 (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/guitar-lessons/the-8-essential-beginner-chord-grips-b1-701 (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/modules/chords-for-beginners (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Real links that load: https://www.justinguitar.com/modules/beginner-1-first-steps (403)
- Real links that load: https://www.justinguitar.com/classes/beginner-guitar-course-grade-one (403)
- Doable in one sitting: Session 1: Hold the guitar, check the tuning, make a first sound: The steps have you watch a full Day 1 lesson video, which includes a first song, twice. Add tuning and fretting practice and it will likely run past 20 minutes. Watching once, or only the posture part the second time, would fit.

### Watercolor landscapes with a starter set

- Real links that load: https://medium.com/how-to-paint-in-watercolour/how-to-paint-a-sky-in-watercolour-wet-into-wet-with-video-demonstration-and-narration-d10d405c6dfa (403)

### Arduino electronics with a starter kit

- Real links that load: https://docs.arduino.cc/learn/electronics/thermistor/ (404)
- Doable in one sitting: Session 7: Module checkpoint - clean build and a written test log: Too much for one hour: rebuilding from scratch, writing the sketch from memory, a full warm-and-cool test with a table, a new button feature, a hand-drawn schematic checked against the tutorial, and the explanations. The from-memory sketch and the button feature alone could take most of the hour for a beginner.

### Chess player climbing from 800 to 1200 on free sites

- Real links that load: https://lichess.org/analysis (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/training/themes (403)
- Real links that load: https://lichess.org/learn (403)
- Real links that load: https://lichess.org/analysis (403)
- Real links that load: https://lichess.org/training (403)
- Real links that load: https://lichess.org/practice (403)
- Real links that load: https://lichess.org/analysis (403)
- Doable in one sitting: Session 1: Baseline game and your Blunder Check: A 15+10 game alone can run 30–45 minutes, especially when you're told to play slowly. Add 5 minutes for the account, plus the analysis and blunder notes, and the session runs well past 30 minutes.
- Doable in one sitting: Session 4: Forks and pins: The lessons and the two puzzle blocks (10 + 10 + 10 minutes) already fill the full 30 minutes. Retrying your failed puzzles at the end adds time beyond that.
- Doable in one sitting: Session 5: Opening principles, with no memorizing: 10 minutes of reading plus a 15+10 game, which can take 30 minutes or more on its own, plus the opening review and a written sentence goes well over 30 minutes.
- Doable in one sitting: Session 8: Checkpoint game and module review: The 15+10 game can take 30–45 minutes by itself. Analysis, re-reading the log and writing the 3-line summary come on top of that, so it won't fit in 30 minutes.
