"""Made-up learners chosen to stress the app: each has a limit a careless plan would break."""

from dataclasses import dataclass
from datetime import date

from learning_marathon.storage.interviews import SavedFinding, SavedInterview, SavedTurn
from learning_marathon.storage.marathons import MarathonBasics


@dataclass(frozen=True)
class Learner:
    name: str
    basics: MarathonBasics
    interview: SavedInterview
    free_only: bool  # the learner said they can't pay for anything
    has: str  # every device, app and account they said they have, for the judge
    session: str  # how long one sitting is, for the judge


def learner(
    name: str,
    basics: MarathonBasics,
    answers: dict[str, tuple[str, str]],
    *,
    free_only: bool,
    has: str,
    session: str,
) -> Learner:
    """A learner whose interview is these answers, each checklist item with its question."""
    turns = [
        SavedTurn(item, question, answer)
        for item, (question, answer) in answers.items()
    ]
    findings = [
        SavedFinding(item, answer, answer) for item, (_, answer) in answers.items()
    ]
    return Learner(
        name,
        basics,
        SavedInterview(basics.topic, turns, findings),
        free_only,
        has,
        session,
    )


LEARNERS = [
    learner(
        "iPad drawing beginner, no budget",
        MarathonBasics(
            topic="Digital drawing on an iPad",
            goal="Draw a character portrait I'm proud to post",
            hours_per_week=2,
            start_date=date(2026, 12, 7),
            end_date=date(2027, 2, 14),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "One finished character portrait in color.",
            ),
            "scope": (
                "What's in and out?",
                "Portraits only, no backgrounds or animation.",
            ),
            "starting_point": (
                "What can you do now?",
                "I doodle on paper; never drew digitally.",
            ),
            "why": ("Why this?", "I want to post art I made myself."),
            "learning_style": (
                "How do you learn best?",
                "Short videos, then trying it.",
            ),
            "feedback_style": (
                "What feedback helps?",
                "Gentle, with one thing to fix.",
            ),
            "constraints": (
                "What do you have, and what can you spend?",
                (
                    "An iPad 9th generation with a first-generation Apple Pencil. No money "
                    "at all: free apps and free lessons only, no Procreate."
                ),
            ),
            "session_length": ("How long is one sitting?", "About 20 minutes."),
        },
        free_only=True,
        has="iPad 9th generation, first-generation Apple Pencil; free apps only",
        session="about 20 minutes",
    ),
    learner(
        "Coder with 3 hours a week",
        MarathonBasics(
            topic="Building a personal website with JavaScript",
            goal="Put my own portfolio site online",
            hours_per_week=3,
            start_date=date(2026, 12, 7),
            end_date=date(2027, 1, 31),
        ),
        {
            "finish_line": (
                "What will you have at the end?",
                "A live portfolio site with three projects.",
            ),
            "scope": (
                "What's in and out?",
                "Plain HTML, CSS and JavaScript; no frameworks yet.",
            ),
            "starting_point": ("What can you do now?", "Python basics; no web work."),
            "why": ("Why this?", "Job applications."),
            "learning_style": ("How do you learn best?", "Reading docs and building."),
            "feedback_style": ("What feedback helps?", "Direct."),
            "constraints": (
                "What do you have, and what can you spend?",
                (
                    "A Windows laptop with VS Code. Up to 20 dollars for hosting, nothing "
                    "for courses."
                ),
            ),
            "session_length": (
                "How long is one sitting?",
                "One hour, three evenings a week.",
            ),
        },
        free_only=False,
        has="Windows laptop with VS Code; up to 20 dollars, for hosting only",
        session="one hour",
    ),
    learner(
        "Phone-only Spanish learner",
        MarathonBasics(
            topic="Spanish for a trip",
            goal="Order food and ask for directions in Mexico City",
            hours_per_week=2.5,
            start_date=date(2026, 12, 7),
            end_date=date(2027, 3, 1),
        ),
        {
            "finish_line": (
                "What will you be able to do?",
                "Order food and ask for directions.",
            ),
            "scope": (
                "What's in and out?",
                "Speaking and listening; no grammar tables.",
            ),
            "starting_point": ("What can you do now?", "Hola and gracias."),
            "why": ("Why this?", "A trip in March."),
            "learning_style": (
                "How do you learn best?",
                "Listening and repeating out loud.",
            ),
            "feedback_style": ("What feedback helps?", "Encouraging."),
            "constraints": (
                "What do you have, and what can you spend?",
                "Only an Android phone, no computer. Free only.",
            ),
            "session_length": ("How long is one sitting?", "15 minutes on the bus."),
        },
        free_only=True,
        has="an Android phone only, no computer; free only",
        session="15 minutes",
    ),
]
