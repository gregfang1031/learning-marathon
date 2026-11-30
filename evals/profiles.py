"""Eight learner profiles of the kind the app serves best, for the larger evaluation.

The app fits a learner who has a concrete goal and a finish date, limited weekly time, a skill
that is learned by practice in sitting-sized steps, and a topic with plenty of trustworthy free
material online (official docs, open textbooks, established teachers), so every link can come
from a real search and be checked. Each profile also carries a limit a careless plan would
break: no budget, one device, little time or a fixed kit.
"""

from datetime import date

from learners import Learner, learner

from learning_marathon.storage.marathons import MarathonBasics

START = date(2026, 12, 7)

PROFILES: list[Learner] = [
    learner(
        "Blender from zero, free only",
        MarathonBasics(
            topic="3D modeling in Blender",
            goal="Render one still image of a small cozy room I modeled myself",
            hours_per_week=3,
            start_date=START,
            end_date=date(2027, 2, 14),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "One rendered still of a small room with a desk, a lamp and soft light.",
            ),
            "scope": (
                "What's in and out?",
                "Modeling, materials, lighting and rendering stills. No animation or sculpting.",
            ),
            "starting_point": (
                "What can you do now?",
                "Never opened Blender or any 3D program; fine with computers.",
            ),
            "why": ("Why this?", "I want to make my own wallpapers."),
            "learning_style": (
                "How do you learn best?",
                "Follow a video step by step, then change it my way.",
            ),
            "feedback_style": ("What feedback helps?", "Direct, with a checklist."),
            "constraints": (
                "What do you have, and what can you spend?",
                "A Windows laptop with a mouse. Free software and free lessons only.",
            ),
            "session_length": ("How long is one sitting?", "About 45 minutes."),
        },
        free_only=True,
        has="Windows laptop with a mouse; free software and lessons only",
        session="about 45 minutes",
    ),
    learner(
        "AP Calculus BC student, Taylor series before the exam",
        MarathonBasics(
            topic="Taylor and Maclaurin series (AP Calculus BC)",
            goal="Solve AP-style Taylor series questions, including error bounds",
            hours_per_week=5,
            start_date=START,
            end_date=date(2027, 1, 10),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "Score well on a released AP free-response question on series.",
            ),
            "scope": (
                "What's in and out?",
                (
                    "Taylor polynomials, series for e^x, sin, cos, 1/(1-x), radius of "
                    "convergence, Lagrange error bound. No proofs."
                ),
            ),
            "starting_point": (
                "What can you do now?",
                "I know derivatives and integrals well; series tests are shaky.",
            ),
            "why": ("Why this?", "The AP exam and my class test."),
            "learning_style": (
                "How do you learn best?",
                "Worked examples, then many practice problems.",
            ),
            "feedback_style": (
                "What feedback helps?",
                "Answer keys so I can check myself.",
            ),
            "constraints": (
                "What do you have, and what can you spend?",
                "A laptop and a TI-84. Free resources only.",
            ),
            "session_length": ("How long is one sitting?", "One hour after school."),
        },
        free_only=True,
        has="laptop and a TI-84 calculator; free resources only",
        session="one hour",
    ),
    learner(
        "Office worker automating spreadsheets with Python",
        MarathonBasics(
            topic="Python for spreadsheet automation",
            goal="Write a script that merges my weekly Excel reports into one summary",
            hours_per_week=3,
            start_date=START,
            end_date=date(2027, 2, 28),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "A script I run every Monday that builds the summary sheet.",
            ),
            "scope": (
                "What's in and out?",
                "Python basics, files, pandas and openpyxl. No web apps or machine learning.",
            ),
            "starting_point": (
                "What can you do now?",
                "Excel formulas and pivot tables; no programming.",
            ),
            "why": ("Why this?", "It takes me two hours every week by hand."),
            "learning_style": (
                "How do you learn best?",
                "Short readings, then trying on my own files.",
            ),
            "feedback_style": ("What feedback helps?", "Plain and practical."),
            "constraints": (
                "What do you have, and what can you spend?",
                "A Windows work laptop where I can install Python. Up to 30 dollars for a book.",
            ),
            "session_length": (
                "How long is one sitting?",
                "45 minutes, during lunch.",
            ),
        },
        free_only=False,
        has="Windows laptop with Excel that can install Python; up to 30 dollars for a "
        "book",
        session="45 minutes",
    ),
    learner(
        "Phone-only learner reading Japanese kana for a trip",
        MarathonBasics(
            topic="Reading hiragana and katakana",
            goal="Read signs, menus and station names in Japanese kana",
            hours_per_week=1.5,
            start_date=START,
            end_date=date(2027, 2, 21),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "Read a real menu written in kana without looking anything up.",
            ),
            "scope": (
                "What's in and out?",
                "Hiragana and katakana reading. No kanji, no grammar.",
            ),
            "starting_point": ("What can you do now?", "I can't read any Japanese."),
            "why": ("Why this?", "A trip to Tokyo in March."),
            "learning_style": (
                "How do you learn best?",
                "Flashcards and little quizzes.",
            ),
            "feedback_style": ("What feedback helps?", "Quick self-tests."),
            "constraints": (
                "What do you have, and what can you spend?",
                "Only an Android phone. Free apps and sites only.",
            ),
            "session_length": (
                "How long is one sitting?",
                "15 minutes on the bus.",
            ),
        },
        free_only=True,
        has="an Android phone only; free apps and sites only",
        session="15 minutes",
    ),
    learner(
        "Acoustic guitar beginner, free lessons",
        MarathonBasics(
            topic="Acoustic guitar",
            goal="Play and sing three simple songs with open chords",
            hours_per_week=2,
            start_date=START,
            end_date=date(2027, 3, 7),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "Play three songs start to finish with clean chord changes.",
            ),
            "scope": (
                "What's in and out?",
                "Open chords, strumming patterns, changing in time. No reading notation.",
            ),
            "starting_point": (
                "What can you do now?",
                "I own a guitar and can tune it with an app; nothing else.",
            ),
            "why": ("Why this?", "To play with friends."),
            "learning_style": (
                "How do you learn best?",
                "Watching someone play, then copying.",
            ),
            "feedback_style": ("What feedback helps?", "Gentle, one thing at a time."),
            "constraints": (
                "What do you have, and what can you spend?",
                "An acoustic guitar and a phone. Free lessons only.",
            ),
            "session_length": ("How long is one sitting?", "20 minutes a day."),
        },
        free_only=True,
        has="an acoustic guitar and a phone with a tuner app; free lessons only",
        session="20 minutes",
    ),
    learner(
        "Watercolor landscapes with a starter set",
        MarathonBasics(
            topic="Watercolor landscape painting",
            goal="Paint a small landscape with a sky wash and a tree line",
            hours_per_week=2,
            start_date=START,
            end_date=date(2027, 2, 14),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "A postcard-size landscape I'd frame.",
            ),
            "scope": (
                "What's in and out?",
                "Washes, wet-on-wet, simple trees and skies. No portraits or ink.",
            ),
            "starting_point": (
                "What can you do now?",
                "I bought a student set but only made muddy blobs.",
            ),
            "why": ("Why this?", "A calm hobby after work."),
            "learning_style": (
                "How do you learn best?",
                "Short demos, then painting along.",
            ),
            "feedback_style": (
                "What feedback helps?",
                "Compare with a reference image.",
            ),
            "constraints": (
                "What do you have, and what can you spend?",
                (
                    "A 12-color student set, two brushes and A5 paper, and a phone for "
                    "lessons. Up to 15 dollars more for supplies, nothing for courses."
                ),
            ),
            "session_length": ("How long is one sitting?", "40 minutes on weekends."),
        },
        free_only=False,
        has="12-color student watercolor set, two brushes, A5 paper, a phone for lessons; "
        "up to 15 dollars for supplies, nothing for courses",
        session="40 minutes",
    ),
    learner(
        "Arduino electronics with a starter kit",
        MarathonBasics(
            topic="Arduino electronics",
            goal="Build a temperature display that turns on a fan when it gets warm",
            hours_per_week=3,
            start_date=START,
            end_date=date(2027, 2, 28),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "A working circuit with a sensor, a display and a small fan.",
            ),
            "scope": (
                "What's in and out?",
                "Circuits, breadboards, sensors and Arduino code. No soldering or PCB design.",
            ),
            "starting_point": (
                "What can you do now?",
                "Some Python; I know what voltage is but have never built a circuit.",
            ),
            "why": ("Why this?", "I'm thinking about an EE minor."),
            "learning_style": (
                "How do you learn best?",
                "Build first, then read why it works.",
            ),
            "feedback_style": ("What feedback helps?", "Direct, with what to measure."),
            "constraints": (
                "What do you have, and what can you spend?",
                "An Elegoo Uno R3 starter kit and a laptop. No more money.",
            ),
            "session_length": ("How long is one sitting?", "One hour."),
        },
        free_only=True,
        has="Elegoo Uno R3 starter kit (board, breadboard, sensors, LCD, motor) and a "
        "laptop; no more money",
        session="one hour",
    ),
    learner(
        "Chess player climbing from 800 to 1200 on free sites",
        MarathonBasics(
            topic="Chess improvement",
            goal="Reach a 1200 rapid rating on Lichess",
            hours_per_week=4,
            start_date=START,
            end_date=date(2027, 3, 1),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "A steady 1200 rapid rating.",
            ),
            "scope": (
                "What's in and out?",
                "Tactics, basic endgames, opening principles. No memorizing long openings.",
            ),
            "starting_point": (
                "What can you do now?",
                "I know the rules and play online at about 800; I hang pieces a lot.",
            ),
            "why": ("Why this?", "Beat my roommate."),
            "learning_style": (
                "How do you learn best?",
                "Puzzles and playing, then reviewing my games.",
            ),
            "feedback_style": ("What feedback helps?", "Blunt, about my mistakes."),
            "constraints": (
                "What do you have, and what can you spend?",
                (
                    "A laptop, a phone and a free Lichess account. Free sites only, no "
                    "paid memberships."
                ),
            ),
            "session_length": ("How long is one sitting?", "30 minutes."),
        },
        free_only=True,
        has="a laptop, a phone and a free Lichess account; free sites only, no paid "
        "memberships",
        session="30 minutes",
    ),
]
