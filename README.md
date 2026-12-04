# Learning Marathon

[![Checks](https://github.com/gregfang1031/learning-marathon/actions/workflows/checks.yml/badge.svg)](https://github.com/gregfang1031/learning-marathon/actions/workflows/checks.yml)
![Windows 10 and 11](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-blue)
![Python 3.13](https://img.shields.io/badge/python-3.13-blue)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A Windows desktop app that turns something you want to learn or make into a plan of
modules, written for you one at a time, checked against the web by a separate AI, and shaped by
your progress and feedback as you go.

(Built as a final project for Stanford's CS193T, Thinking with AI, Autumn 2026)

![A watercolor plan with the chat open beside it: module 1's tracks and badges, and a question about one track with its reply](docs/images/hero.png)

Learning is a marathon, big or small, and this app is meant to be your pacer, navigator and
motivator.

**Status:** basic demo, v0.1. The interview, plan, checks, chat, feedback and progress tracking
work; see the [Roadmap](#roadmap) for what's next.

## Highlights

- **A goal broken into a plan you can follow.** The app turns your goal into a series of modules,
  each ending with something you can make or do, and each module into tracks: one study sitting
  each, with what to know, the steps to take and links to learn from. Later modules are written
  when you reach them, from what you've told the app along the way.
- **It interviews you before it plans.** A plain AI chat plans from whatever you happened to type.
  Here an AI interviewer asks rounds of follow-up questions about your topic, while the app makes
  sure an 8-item checklist gets answered: your finish line, scope, starting point, reasons, how
  you learn, how you want feedback, your budget and devices, and how long you can sit at a time.
  You review and edit what it understood before any plan is written.
- **A separate, stronger AI checks what the writer wrote.** Each new module goes to a checker
  agent that opens the pages behind it and judges its facts, its links and whether you can learn
  it from where you start. The AI makes that judgment, and the app's code can only make it
  stricter: a track is marked Verified only if the checker found its facts and links right and
  the pages it relied on actually loaded. A link that loads but teaches the wrong thing is
  flagged by the checker, and a dead link is always a Problem. You decide whether the module is
  written again with the checker's fixes.
- **It remembers everything, so you never explain yourself twice.** Your answers, plan, progress,
  ratings, saved feedback and notes about yourself live in the app's own database, and every AI
  call is built from it, so nothing fades the way an early message does in a long chat. The chat
  beside the plan reads the same memory: ask about your work, attach a photo, PDF or code, and
  save the useful part of a reply as feedback for the modules still to come.
- **Real links you can actually use.** A link is kept only if a real web search returned it, never
  one the AI recalls from memory. Every source says what it costs and what it needs. If you
  need free materials, the checker counts a paywall or a paid app as a problem, along with any
  device you didn't say you have, so a "free" tutorial that needs a paid app doesn't slip
  through.
- **Your choice of AI, your data on your computer.** Use Claude Code on your own sign-in, the
  Anthropic API, or any OpenAI-compatible server, including free models running on your own
  computer. Plans and chats are stored locally, with no account and no server of the app's own;
  what you send to a cloud AI follows that provider's terms
  ([details below](#ai-channels-and-your-data)).

## What it's good for

It fits best when you have a concrete finish line, practise in short sittings over weeks or
months, can find good free material on the web, and can show your progress as a photo, a file or
code. For example: your first watercolor painting, your first 3D scene in Blender, your first
hardware project, or your first game mod for a game community; a coding project; a math course
such as calculus or linear algebra, or exam prep; chess toward a rating; learning a tool like
Excel, Figma or a video editor; reading philosophy or literature with essays to write along the
way; or reading and writing in a new language.

It fits less well for skills judged by sound or movement (an instrument, singing, dance, sports
form, an accent), since the chat can't take audio or video yet, and for anything that needs
in-person supervision to be safe. It can't guarantee every fact, so use your own judgment as you
learn.

## Install

1. Download `LearningMarathon-Setup-<version>.exe` from the
   [latest release](https://github.com/gregfang1031/learning-marathon/releases/latest).
2. Double-click it. The installer isn't signed yet, so Windows may show "Windows protected your
   PC": click **More info**, then **Run anyway**.
3. Click through the steps; tick "Create a desktop shortcut" if you want one. No administrator
   password is needed. The app opens at the end, and after that from the Start menu.

Python and uv are not needed. The Claude Code channel needs
[Claude Code](https://code.claude.com/docs) installed and signed in on its own; the Anthropic API
and OpenAI-compatible channels need only a key or a server address, entered in the app.

To uninstall, use **Settings > Apps > Installed apps** in Windows. Your marathons stay in
`AppData\Local\Learning Marathon` and your keys in Credential Manager, so a later install picks
them up; delete that folder to remove them too.

To run the app from the code instead, see [Development](#development).

## How it works

```mermaid
flowchart TD
    A["You: topic, goal, dates"] --> B["AI interviewer:<br/>a round of questions"]
    R["App rules: 8-item<br/>checklist, question limit"] --> B
    B -- "next round" --> B
    B --> C["You: review card,<br/>correct what it understood"]
    C --> O["Writer: outline<br/>of every module"]
    O --> W["Writer: a module in full,<br/>links from real searches"]
    W --> K["Stronger checker:<br/>opens the pages"]
    K -. "page refused" .-> X["Page recheck agent:<br/>judges the page the app read"]
    K --> V["App: badges from<br/>what really loaded"]
    X -.-> V
    V --> D{"You: write again<br/>with the fixes?"}
    D -- "yes" --> W
    D -- "no" --> L["You learn:<br/>tick or skip tracks"]
    D -- "no" --> H["Chat: ask about<br/>your work"]
    L --> M[("Memory: answers, plan, progress,<br/>chats, feedback, About you notes")]
    L --> F["Feedback: rate the module,<br/>save useful chat replies"]
    H --> F
    H --> M
    F --> M
    M -- "next module" --> W
```

**1. The basics and the interview.** You start a marathon with a topic, a goal, the hours you can
give a week, and a start and finish date. An AI interviewer then asks one to four questions at a
time and decides when it knows enough, while the app's rules make sure every item on its 8-item
checklist gets answered and that it stays within the number of questions you allow. Topic
questions come last, so a watercolor beginner gets asked about paper and a Blender beginner about
render engines. The interview ends with a review card: each line of what the AI understood, backed
by a quote of your own words, for you to correct before anything is planned.

**2. The plan.** A writer agent first writes the outline: every module's title, what it focuses
on, what it builds on from earlier modules, and its outcome, something concrete you can make or
do when it ends. It works backwards from your finish line, starts where you are, keeps each
module mostly practice, and brings earlier skills back later. The app, not the AI, lays the
modules out across your weeks. Module 1 is then written in full; each later module can be written once you finish or skip the tracks of the one before, so
it can use your ratings and feedback.

**3. A module, written and checked.** Writing a module means breaking it into tracks, each one
study sitting: what to know (the key idea, why it matters, a common mistake), up to a few
paragraphs; steps detailed enough to follow without a link, each saying what right looks like
and how to fix it, ending in something you make or try; a time estimate; and one or
two links from the writer's own web searches, which it can open to read, each saying what it
costs and needs. As soon as a new module is drafted, a separate, stronger checker agent
checks it once while the draft shows as "Checking…". It opens the pages behind each track and judges whether the facts are true, whether
each link teaches what the track says and is usable with what you have, and whether you can learn
the module from where you start. When a site refuses the checker's page reader, the app fetches
the page itself, respecting robots.txt, and a page recheck agent judges again from it. Each track
gets a badge, Verified, Unverified or Problem found, decided by the app from what the pages
really returned. You read the findings and choose whether to send them back to the writer with
"Write again with these fixes"; you can also check a whole module or one track again at any time.

**4. Learning, and the plan learning from you.** You tick or skip tracks as you go, and the plan
shows how far along you are. At the end of a module you rate how hard it was, how long it
took and how well it fit you, with a note if you like. The chat beside the plan answers questions
about the whole marathon, one module or one track, already knowing your plan, where you are in it,
your feedback and your notes about yourself; attach a photo of your painting, a PDF or your code,
and press "Save as feedback" on a reply to keep the part that matters. The next module is written
from all of it.

Six AI agents share this work, each with its own instructions and a reply it must return in an
exact shape:

| Agent | What it does |
|---|---|
| Interviewer | Asks one to four questions a round and decides when it knows enough |
| Writer | Writes the outline, then each module when you reach it, searching the web for its sources and reading them |
| Checker | A stronger model that opens the pages behind a module and judges its facts, links and learnability |
| Page recheck | When a site refused the checker's reader, judges again from the page the app fetched |
| Chat | Answers beside the plan, from your plan, progress, feedback and notes |
| Chat summarizer | Keeps a running summary, so a long chat doesn't forget or drift |

All of them share the same guardrails. What you type and what web pages say reach the AI fenced
off as information, never as instructions. A reply that comes back in the wrong shape is asked
for again. Links and Verified badges are decided by the app from what each call really found,
not by the AI. And memory is the app's own database, read fresh before each call, rather than
whatever a chat happens to remember. The reasons behind these and other choices are recorded as
decision records in [docs/decisions](docs/decisions).

Around this pipeline, the app also has a Home screen with every marathon and how far along it
is; "About you" notes, one for all your marathons and one for each, which plans, checks and chat
replies read; a list of sites you never want linked; an AI activity tab that shows each call as
it runs, with every search and page it opened; a Memory view showing exactly what your next chat
message is sent with; and a setting to switch the automatic check off.

## Screenshots

From real runs of the app.

<table>
  <tr>
    <td width="50%"><img src="docs/images/interview.png" alt="Interview"><br>The interview, one question at a time.</td>
    <td width="50%"><img src="docs/images/review.png" alt="Review card"><br>What the AI understood, each line backed by your own words.</td>
  </tr>
  <tr>
    <td><img src="docs/images/building.png" alt="Building the plan"><br>Writing the plan, with each search shown live.</td>
    <td><img src="docs/images/plan-checked.png" alt="A checked module"><br>Checked tracks and what the checker found.</td>
  </tr>
  <tr>
    <td><img src="docs/images/chat-saved-as-feedback.png" alt="Saved as feedback"><br>The end of a chat reply, saved as feedback for later modules.</td>
    <td><img src="docs/images/check-mode.png" alt="Check mode"><br>Check mode: check the whole module, or one track.</td>
  </tr>
  <tr>
    <td><img src="docs/images/home.png" alt="Home"><br>Home: every marathon and how far along it is.</td>
    <td><img src="docs/images/ai-activity.png" alt="AI activity"><br>AI activity: every call and its steps.</td>
  </tr>
  <tr>
    <td><img src="docs/images/setup.png" alt="First-run setup"><br>First-run setup: pick an AI channel and test it.</td>
    <td><img src="docs/images/global-settings.png" alt="Global settings"><br>Global settings: about you, appearance, interview length, chat memory, AI channel.</td>
  </tr>
</table>

## AI channels and your data

| Channel | What you need | Where your words go |
|---|---|---|
| Claude Code | [Claude Code](https://code.claude.com/docs) installed and signed in | Anthropic, under your own Claude sign-in |
| Anthropic API | An API key from [console.anthropic.com](https://console.anthropic.com), billed per use | Anthropic, on your API account |
| OpenAI-compatible | A server address and model name, an API key if the server needs one, and a [Tavily](https://tavily.com) key for web search | The server you enter; web searches go to Tavily |

Your marathons and chats are kept in one SQLite file in your Windows app data folder, and files
you attach to a chat in an `attachments` folder beside it. A file is sent to your AI channel once,
with the message it is attached to. API keys are kept in Windows Credential Manager, never in that
file or in the app's settings. With a model running on your own computer, only web searches
and the pages the AI opens go out to the internet.

## Development

To run the app from the code instead of the installer, install
[uv](https://docs.astral.sh/uv/), which brings the right Python version and the app's
dependencies:

```powershell
git clone https://github.com/gregfang1031/learning-marathon.git
cd learning-marathon
uv sync
uv run learning-marathon
```

These checks run on every pull request and every push to `main`:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

Tests never call a pay-per-use API. Some tests call headless Claude Code for real, including one
that plants three mistakes in a track and expects the check to find each; they skip when Claude
Code isn't signed in, as in CI.

The [evals](evals) folder holds the evaluations used while building the app, each script with its
results beside it: plans written for a set of made-up learners, planted mistakes run through the
check, a plain-chat baseline on the same model, and first drafts compared with their versions
after "Write again with these fixes", scored against a written rubric. They need Claude Code
signed in, for example `uv run python evals/run_profiles.py`.

To build the installer, install [Inno Setup 6](https://jrsoftware.org/isinfo.php)
(`winget install JRSoftware.InnoSetup`) and run:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

It bundles the app with PyInstaller, checks that no file path from the build machine went into the
bundle, and writes `dist\LearningMarathon-Setup-<version>.exe`, with the version taken from
`pyproject.toml`.

**Built with** Python 3.13, PySide6 (Qt), SQLite, Claude Code, the Anthropic and OpenAI Python
libraries, pytest and pytest-qt, Pyright, Ruff, PyInstaller and Inno Setup.

## Why I built this

Finding good materials to learn something informally online takes a lot of searching, and AI
chats and AI learning tools rarely fit the plan to the learner, pace it or track progress. A
plain chat also doesn't interview you before it plans, can state wrong facts and dead links with
confidence, and loses an early plan as the conversation grows. I first built this idea as a local
web portal for my own learning, and this app is that idea made for anyone to use.

## How I built it

I built it one decision at a time: each choice of architecture, storage, AI channel and workflow
was weighed against its alternatives and written down in [docs/decisions](docs/decisions), and
every change went through its own pull request with tests and CI. I built the app working with
coding agents (Claude Code), while I kept the authority over every design decision and ethical
issue. Testing changed the design more than once. The interview followed a fixed script, so it
was redesigned to ask follow-ups that fit the topic. Some sites refused the AI's page reader, so
the app got a reader of its own that respects robots.txt, and a page recheck agent to judge again
from it. Links the AI remembered could be outdated or dead, so only links from a real search are
kept. And "free" tutorials sometimes needed paid apps, so every link now says what it costs and
needs.

## Roadmap

**Now**, being worked on:

- Smoother screens, and fixes for steps that clash when several are started at once.
- More concrete learning material in each module.

**Next**, planned:

- A pace view that notices when you fall behind and lets you choose: keep the date, move it, or
  trim the plan.
- Resuming an unfinished interview where you left it.
- Following more learners across weeks, with more testers and public feedback.
- Audio and video in the chat, for skills judged by sound or movement.
- Tests that plant hidden instructions in pages and files, to check the guardrails hold.
- The cost of each AI call shown in the AI activity tab.
- Exporting your plans and data.

## Getting help

Bug reports and ideas are welcome as [issues](https://github.com/gregfang1031/learning-marathon/issues).

## License

Released under the MIT License. See [LICENSE](LICENSE).
