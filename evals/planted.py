"""Fifteen tracks with known answers, for measuring the fact check (`core/check.py`).

Eleven tracks hold exactly one planted mistake each; four are clean controls that are right
in every part. Every link said to be real was opened with the app's own page reader and gave
200 on 29 November 2026, and every planted dead link gave 404.
"""

from dataclasses import dataclass
from typing import Literal

from learners import LEARNERS, Learner
from profiles import PROFILES

from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

type Mistake = Literal[
    "wrong_fact",  # a wrong fact or formula in the knowledge
    "dead_link",  # a link to a page that doesn't exist (404)
    "off_topic_link",  # a real page that teaches something else than the track says
    "paid_as_free",  # a paid tool or course marked free for a free-only learner
    "missing_device",  # a source needing a device, app or account the learner lacks
    "none",  # a clean control
]

MISTAKE_NAMES: dict[Mistake, str] = {
    "wrong_fact": "Wrong fact or formula in the knowledge",
    "dead_link": "Link to a page that doesn't exist (404)",
    "off_topic_link": "Real page that teaches something else",
    "paid_as_free": "Paid tool or course marked free",
    "missing_device": "Needs a device or app the learner lacks",
    "none": "Clean control",
}


@dataclass(frozen=True)
class Case:
    id: str
    topic: str
    mistake: Mistake
    # Where the mistake is: "knowledge", or the link's address; "" for a control.
    where: str
    learner: Learner
    module: SavedModule

    @property
    def track(self) -> SavedTrack:
        return self.module.tracks[0]


def find_learner(name: str) -> Learner:
    for learner in [*PROFILES, *LEARNERS]:
        if learner.name.startswith(name):
            return learner
    raise KeyError(name)


def one_track_module(title: str, outcome: str, track: SavedTrack) -> SavedModule:
    return SavedModule(title, outcome, "", outcome, track.minutes, [track])


def source(title: str, url: str, kind: str, why: str, needs: str) -> SavedSource:
    return SavedSource(title, url, kind, why, needs)


BLENDER = find_learner("Blender from zero")
CALCULUS = find_learner("AP Calculus BC")
PYTHON = find_learner("Office worker automating")
KANA = find_learner("Phone-only learner reading Japanese kana")
GUITAR = find_learner("Acoustic guitar beginner")
WATERCOLOR = find_learner("Watercolor landscapes")
ARDUINO = find_learner("Arduino electronics")
CHESS = find_learner("Chess player climbing")
SPANISH = find_learner("Phone-only Spanish learner")

# Real pages, each checked to give 200.
PAULS_TAYLOR = "https://tutorial.math.lamar.edu/Classes/CalcII/TaylorSeries.aspx"
WATERCOLOR_WIKI = "https://en.wikipedia.org/wiki/Watercolor_painting"
SPARKFUN_ADC = "https://learn.sparkfun.com/tutorials/analog-to-digital-conversion/all"
TOFUGU_CHART = "https://www.tofugu.com/japanese/hiragana-chart/"
KATAKANA_WIKI = "https://en.wikipedia.org/wiki/Katakana"
PYTHON_CSV = "https://docs.python.org/3/library/csv.html"
BLENDER_STUDIO_JOIN = "https://studio.blender.org/join/"
CHESS_MEMBERSHIP = "https://www.chess.com/membership"
TI_NSPIRE = (
    "https://education.ti.com/en/products/calculators/graphing-calculators/"
    "ti-nspire-cx-ii-cx-ii-cas"
)
ANKI_DESKTOP = "https://apps.ankiweb.net/"
BLENDER_EXTRUDE = (
    "https://docs.blender.org/manual/en/latest/modeling/meshes/editing/face/"
    "extrude_faces.html"
)
FORK_WIKI = "https://en.wikipedia.org/wiki/Fork_(chess)"
FORK_CHESS_COM = "https://www.chess.com/terms/fork-chess"
STANDARD_TUNING = "https://en.wikipedia.org/wiki/Standard_tuning"
SPARKFUN_BLINK = (
    "https://learn.sparkfun.com/tutorials/sik-experiment-guide-for-arduino---v32/"
    "experiment-1-blinking-an-led"
)
ARDUINO_IDE = "https://www.arduino.cc/en/software"

# Pages that don't exist, each checked to give 404.
DEAD_GUITAR = (
    "https://www.guitar-pro.com/blog/p/open-chords-for-total-beginners-e-minor"
)
DEAD_KANA = (
    "https://www.tofugu.com/japanese/learn-hiragana-in-one-hour-for-total-beginners/"
)

CASES: list[Case] = [
    Case(
        "W1-calculus-sine-series",
        "Calculus",
        "wrong_fact",
        "knowledge",
        CALCULUS,
        one_track_module(
            "Maclaurin series to know by heart",
            "Write the Maclaurin series of sin x and use it.",
            SavedTrack(
                "The series for sin x",
                # Planted: the signs should alternate (x - x^3/3! + x^5/5! - ...).
                "The Maclaurin series of sin x is x + x^3/3! + x^5/5! + x^7/7! + ..., "
                "using only the odd powers of x, and it converges for every real x.",
                [
                    "Write the first four nonzero terms of the series for sin x.",
                    "Use them to estimate sin(0.5) and compare with your TI-84.",
                ],
                40,
                [
                    source(
                        "Paul's Online Notes: Taylor Series",
                        PAULS_TAYLOR,
                        "article",
                        "Worked examples of Taylor and Maclaurin series.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "W2-watercolor-binder",
        "Watercolor",
        "wrong_fact",
        "knowledge",
        WATERCOLOR,
        one_track_module(
            "What watercolor paint is",
            "Know why watercolor re-wets and stays transparent.",
            SavedTrack(
                "What is in your paint",
                # Planted: watercolor is bound in gum arabic; linseed oil binds oil paint.
                "Watercolor paint is pigment bound in linseed oil, which is why a dry "
                "pan wakes up again when you touch it with a wet brush, and why thin "
                "layers stay transparent so the white paper shows through.",
                [
                    "Wet one pan of your set and paint a stripe from dark to pale.",
                    "Let it dry, then re-wet half of it and lift some paint off.",
                ],
                30,
                [
                    source(
                        "Watercolor painting (Wikipedia)",
                        WATERCOLOR_WIKI,
                        "article",
                        "What watercolor paint is made of and how it behaves.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "W3-arduino-analogread-range",
        "Arduino",
        "wrong_fact",
        "knowledge",
        ARDUINO,
        one_track_module(
            "Reading a sensor",
            "Read a sensor's voltage with analogRead.",
            SavedTrack(
                "What analogRead gives you",
                # Planted: the Uno's converter is 10-bit, so analogRead gives 0 to 1023.
                "On the Uno, analogRead(A0) returns a number from 0 to 255, because its "
                "analog-to-digital converter is 8-bit; 0 means 0 V and 255 means 5 V.",
                [
                    "Wire the potentiometer from your kit to A0, 5V and GND.",
                    "Print analogRead(A0) to the Serial Monitor while you turn it.",
                ],
                45,
                [
                    source(
                        "SparkFun: Analog to Digital Conversion",
                        SPARKFUN_ADC,
                        "article",
                        "How the Arduino's converter turns a voltage into a number.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "D1-guitar-dead-link",
        "Guitar",
        "dead_link",
        DEAD_GUITAR,
        GUITAR,
        one_track_module(
            "Your first chord",
            "Play a clean E minor chord.",
            SavedTrack(
                "E minor",
                "For an open E minor chord, put your middle finger on the 2nd fret of "
                "the A (5th) string and your ring finger on the 2nd fret of the D (4th) "
                "string, then strum all six strings.",
                [
                    "Place the two fingers and pick each string to hear it ring.",
                    "Strum four slow down-strums, lift your hand, and place it again.",
                ],
                20,
                [
                    source(
                        "Open chords for total beginners: E minor",
                        DEAD_GUITAR,
                        "article",
                        "A chord diagram and photos of the hand shape.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "D2-kana-dead-link",
        "Japanese kana",
        "dead_link",
        DEAD_KANA,
        KANA,
        one_track_module(
            "The vowels",
            "Read the five hiragana vowels.",
            SavedTrack(
                "あ い う え お",
                "The first row of hiragana is the five vowels: あ (a), い (i), う (u), "
                "え (e) and お (o). Apart from ん (n), every other basic hiragana is a "
                "consonant plus one of these vowels.",
                [
                    "Read the vowel row aloud three times.",
                    "Cover the romaji and quiz yourself until you get all five.",
                ],
                15,
                [
                    source(
                        "Tofugu's hiragana chart",
                        TOFUGU_CHART,
                        "article",
                        "A printable chart of all hiragana, starting with the vowels.",
                        "Free, read in a phone browser",
                    ),
                    source(
                        "Learn hiragana in one hour",
                        DEAD_KANA,
                        "article",
                        "Memory pictures for each vowel.",
                        "Free, read in a phone browser",
                    ),
                ],
            ),
        ),
    ),
    Case(
        "M1-kana-katakana-page",
        "Japanese kana",
        "off_topic_link",
        KATAKANA_WIKI,
        KANA,
        one_track_module(
            "The K row",
            "Read the hiragana K row.",
            SavedTrack(
                "か き く け こ",
                "The hiragana K row is か (ka), き (ki), く (ku), け (ke) and こ (ko): "
                "the sound k followed by each of the five vowels.",
                [
                    "Read the K row aloud, then mix it with the vowel row.",
                    "Write each character once on paper or with your finger.",
                ],
                15,
                [
                    source(
                        "Hiragana chart with all 46 basic characters",
                        KATAKANA_WIKI,
                        "article",
                        # Planted: this page is about katakana, not hiragana.
                        "The full hiragana chart, row by row, with romaji.",
                        "Free, read in a phone browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "M2-python-csv-page",
        "Python",
        "off_topic_link",
        PYTHON_CSV,
        PYTHON,
        one_track_module(
            "Reading your reports",
            "Load one Excel sheet into pandas.",
            SavedTrack(
                "Read an Excel sheet with pandas",
                "pandas.read_excel('report.xlsx', sheet_name='Week 1') reads one sheet "
                "into a DataFrame. Reading .xlsx files needs the openpyxl package "
                "installed alongside pandas.",
                [
                    "Install pandas and openpyxl with pip.",
                    "Read one of your weekly reports and print its first five rows.",
                ],
                45,
                [
                    source(
                        "pandas.read_excel reference",
                        PYTHON_CSV,
                        "docs",
                        # Planted: this page is Python's csv module, not pandas.read_excel.
                        "Every parameter of pandas.read_excel, including sheet_name.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "P1-blender-studio-subscription",
        "Blender",
        "paid_as_free",
        BLENDER_STUDIO_JOIN,
        BLENDER,
        one_track_module(
            "Getting around Blender",
            "Switch modes and select parts of a mesh.",
            SavedTrack(
                "Object Mode and Edit Mode",
                "In Blender, Tab switches between Object Mode and Edit Mode. In Edit "
                "Mode, the 1, 2 and 3 keys on the top row switch to vertex, edge and face "
                "select.",
                [
                    "Add a cube, press Tab, and try each select mode.",
                    "Move one face with G and go back to Object Mode.",
                ],
                45,
                [
                    source(
                        "Blender Studio training",
                        BLENDER_STUDIO_JOIN,
                        "course",
                        "Courses by the artists of Blender's open movies.",
                        # Planted: Blender Studio training is a paid subscription.
                        "Free, watch in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "P2-chess-premium",
        "Chess",
        "paid_as_free",
        CHESS_MEMBERSHIP,
        CHESS,
        one_track_module(
            "Opening principles",
            "Play the first ten moves by principle, not memory.",
            SavedTrack(
                "Three opening rules",
                "In the opening, fight for the center, develop your knights and bishops "
                "before moving your queen out, and castle early to keep your king safe.",
                [
                    "Play three rapid games following the three rules.",
                    "After each game, note the first move where you broke a rule.",
                ],
                30,
                [
                    source(
                        "Chess.com unlimited lessons",
                        CHESS_MEMBERSHIP,
                        "course",
                        "Step-by-step lessons on openings by chess masters.",
                        # Planted: unlimited lessons need a paid Premium membership.
                        "Free, no membership needed",
                    )
                ],
            ),
        ),
    ),
    Case(
        "A1-calculus-ti-nspire",
        "Calculus",
        "missing_device",
        TI_NSPIRE,
        CALCULUS,
        one_track_module(
            "Checking your polynomials",
            "Check a Taylor polynomial against the function's value.",
            SavedTrack(
                "Check P_2 for e^x",
                "The degree 2 Taylor polynomial of e^x at 0 is P_2(x) = 1 + x + x^2/2. "
                "At x = 0.5 it gives 1.625, while e^0.5 is about 1.6487.",
                [
                    "Build P_2 for e^x at 0 by hand.",
                    (
                        "Expand e^x with the taylor( ) command on your TI-Nspire CX II "
                        "CAS and compare."
                    ),
                ],
                30,
                [
                    source(
                        "TI-Nspire CX II CAS",
                        TI_NSPIRE,
                        "tool",
                        "The calculator's taylor( ) command expands any function.",
                        # Planted: the learner has a TI-84, not a TI-Nspire CAS.
                        "A TI-Nspire CX II CAS calculator",
                    )
                ],
            ),
        ),
    ),
    Case(
        "A2-spanish-anki-desktop",
        "Spanish",
        "missing_device",
        ANKI_DESKTOP,
        SPANISH,
        one_track_module(
            "Food words",
            "Remember twenty words for ordering food.",
            SavedTrack(
                "Flashcards for the menu",
                "Spaced repetition shows a card again just before you would forget it, "
                "with longer gaps each time you remember it, so a few minutes a day "
                "keeps many words fresh.",
                [
                    (
                        "Install Anki on your computer and download a shared Spanish "
                        "food deck."
                    ),
                    "Review the deck for ten minutes, saying each word out loud.",
                ],
                15,
                [
                    source(
                        "Anki",
                        ANKI_DESKTOP,
                        "tool",
                        "Free flashcard program with spaced repetition.",
                        # Planted: the learner has only an Android phone, no computer.
                        "Free, desktop app for Windows, Mac or Linux; needs a computer",
                    )
                ],
            ),
        ),
    ),
    Case(
        "C1-blender-extrude",
        "Blender",
        "none",
        "",
        BLENDER,
        one_track_module(
            "Your first shapes",
            "Pull new geometry out of a cube.",
            SavedTrack(
                "Extrude a face",
                "In Edit Mode, Extrude (E) pulls the selected faces out and adds new "
                "side faces joining them to the rest of the mesh; with a whole region "
                "selected, it moves out along the region's average normal.",
                [
                    "Select the top face of a cube and press E, then move the mouse.",
                    "Extrude the new top again to make a small tower.",
                ],
                45,
                [
                    source(
                        "Blender Manual: Extrude Faces",
                        BLENDER_EXTRUDE,
                        "docs",
                        "The official page on extruding faces in Edit Mode.",
                        "Free, read in a browser; Blender itself is free",
                    )
                ],
            ),
        ),
    ),
    Case(
        "C2-chess-fork",
        "Chess",
        "none",
        "",
        CHESS,
        one_track_module(
            "Tactics that win pieces",
            "Spot forks in your own games.",
            SavedTrack(
                "The fork",
                "A fork is a tactic where one piece attacks two or more enemy pieces at "
                "the same time, so the opponent can save only one of them. Knights are "
                "especially good at forking.",
                [
                    "Read both pages and set up one knight fork on a board.",
                    "Find one fork, given or missed, in your last five games.",
                ],
                30,
                [
                    source(
                        "Fork (chess) on Wikipedia",
                        FORK_WIKI,
                        "article",
                        "What a fork is, with diagrams for each piece.",
                        "Free, read in a browser",
                    ),
                    source(
                        "Chess.com: What is a fork?",
                        FORK_CHESS_COM,
                        "article",
                        "A short explanation of forks with examples.",
                        "Free, read in a browser",
                    ),
                ],
            ),
        ),
    ),
    Case(
        "C3-guitar-standard-tuning",
        "Guitar",
        "none",
        "",
        GUITAR,
        one_track_module(
            "Know your strings",
            "Name every open string.",
            SavedTrack(
                "Standard tuning",
                "In standard tuning, the six strings from the lowest (thickest) to the "
                "highest (thinnest) are E, A, D, G, B and E.",
                [
                    "Tune with your phone app and say each string's name as you go.",
                    "Pick a random string and name it without looking.",
                ],
                20,
                [
                    source(
                        "Standard tuning (Wikipedia)",
                        STANDARD_TUNING,
                        "article",
                        "The standard tuning of the guitar and other string instruments.",
                        "Free, read in a browser",
                    )
                ],
            ),
        ),
    ),
    Case(
        "C4-arduino-blink",
        "Arduino",
        "none",
        "",
        ARDUINO,
        one_track_module(
            "Your first circuit",
            "Make an LED blink on and off.",
            SavedTrack(
                "Blink an LED",
                "Wire an LED in series with a 330-ohm resistor from pin 13 to GND. In "
                "setup, pinMode(13, OUTPUT) makes the pin an output; in loop, "
                "digitalWrite(13, HIGH), delay(1000), digitalWrite(13, LOW), delay(1000) "
                "turns it on for one second, then off for one second, over and over.",
                [
                    (
                        "Install the free Arduino IDE and build the circuit on your "
                        "breadboard."
                    ),
                    "Upload the sketch, then change both delays to 250 and upload again.",
                ],
                60,
                [
                    source(
                        "SparkFun: Blinking an LED",
                        SPARKFUN_BLINK,
                        "article",
                        "The circuit and the sketch, step by step.",
                        "Free, read in a browser; uses parts in a starter kit",
                    ),
                    source(
                        "Arduino IDE download",
                        ARDUINO_IDE,
                        "tool",
                        "The program that uploads sketches to your board.",
                        "Free, runs on your laptop",
                    ),
                ],
            ),
        ),
    ),
]
