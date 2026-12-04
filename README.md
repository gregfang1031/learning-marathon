# Learning Marathon

[![Checks](https://github.com/gregfang1031/learning-marathon/actions/workflows/checks.yml/badge.svg)](https://github.com/gregfang1031/learning-marathon/actions/workflows/checks.yml)

Learning Marathon is a Windows desktop app that turns something you want to learn or make into a
paced plan. You give it a goal, a finish date and an estimated weekly commitment. It interviews you
about where you're starting from and what you have, writes a plan of modules with real sources,
checks the plan against the web, and keeps track of your progress.

Learning is a marathon, big or small, and this app is meant to be your pacer, navigator and motivator.

**Status:** early, v0.1. The interview, plan, checks, chat, feedback and progress tracking work; a
pacing dashboard is planned (see [Roadmap](#roadmap)).

![A module of a plan, with its tracks and their check badges](docs/images/plan.png)

## Features

- **An interview, not a long form.** After a few basics, the AI asks short rounds of questions
  until it knows your finish line, starting point, budget, devices and how long you can sit at a
  time. A review card shows what it understood, each line backed by a quote of your own words.
- **A plan that fits your time.** Modules are sized to your weeks and fill 80% of your time,
  leaving room to catch up. Each module is a set of tracks, and each track has the knowledge,
  the steps and the links you need. Later modules are written when you reach them, shaped by
  your feedback on the earlier ones.
- **Real links only.** A link is kept only if the AI's own web search returned it. Every source
  says what it costs and what it needs, and sites you choose to leave out are never linked.
- **Checks you can see.** The AI opens the pages behind a track and judges its facts and links;
  each track gets a badge (Verified, Unverified or Problem found), and "Write again with these
  fixes" hands what it found to a rewrite.
- **Checked while it's written.** An evaluator–optimizer workflow with you in the loop: when a
  module is first written, a writer agent drafts it and a separate, stronger checker agent
  checks it once, while the draft shows marked "Checking…". What the checker finds shows on the
  module, and "Write again with these fixes" sends it back to the writer, which revises its
  draft; whether to send it is your call
  ([ADR-0011](docs/decisions/0011-check-while-writing.md),
  [ADR-0012](docs/decisions/0012-rewrite-is-the-learners-call.md)). The check can be switched
  off in Global settings. How "verified" is decided:
  [ADR-0006](docs/decisions/0006-checks-open-pages.md), [ADR-0008](docs/decisions/0008-reading-refused-pages.md).
- **Progress.** Tick or skip tracks; progress is counted in minutes of the plan.
- **About you.** Write a note about yourself once in Global settings (your devices, budget, how
  you like to learn), and one for a single marathon in its Settings. Plans, modules, checks and
  chat replies read both; where they disagree, the more specific wins. The interview doesn't
  read them, so each new goal is still asked about from the start.
- **A chat beside the plan.** Ask about the whole marathon, a module or one track. Each reply is
  written from your plan, your progress and your feedback as they are saved, plus a summary of
  the chat and its latest messages, so a long chat doesn't forget or drift
  ([ADR-0010](docs/decisions/0010-chat-memory.md)). It can search the web, with the same rule:
  only links its own searches returned. Past chats are kept to reopen, and the Memory view
  shows exactly what your next message is sent with.
- **Feedback on your own work.** Attach a photo of what you made, a PDF or your code to a chat
  message. Under any reply, "Save as feedback" lets you cut the reply down to what matters and
  save it; later modules are written with it, alongside your module ratings.
- **Every AI call in view.** The AI activity tab shows each call as it runs: what it was asked,
  each search, each page it opened, and the result.
- **Your choice of AI.** Headless Claude Code on your own sign-in, the Anthropic API with your own
  key, or any OpenAI-compatible server, including models running on your own computer.

## How it works

```mermaid
flowchart LR
    A[Basics] --> B[AI interview] --> C[Review card] --> D[Outline]
    D --> W[Writer drafts a module with real links] --> K[Checker checks it once]
    K --> R{Write it again with the fixes?}
    R -- you say yes --> E[Writer revises its draft with the fixes] --> H[Tick off tracks]
    R -- no --> H
    H --> F{Check again?}
    F -- issues --> G[Write again with the fixes] --> F
    H --> I[Next module, shaped by your feedback] --> W
```

Every AI call goes through the same guardrails: what you type and what web pages say is fenced
off as information, never instructions; a reply must come back in an exact shape; and links and
"verified" badges are decided by the app from what the call really found, not by the AI. The
reasons behind these and other choices are recorded in [docs/decisions](docs/decisions).

## Screenshots

From real runs of the app, with the example marathon "Blender from zero".

<table>
  <tr>
    <td width="50%"><img src="docs/images/setup.png" alt="First-run setup"><br>First-run setup: pick an AI channel, here a local model server, and test it.</td>
    <td width="50%"><img src="docs/images/basics-form.png" alt="Basics form"><br>The basics: what, why, how many hours, until when.</td>
  </tr>
  <tr>
    <td><img src="docs/images/interview.png" alt="Interview"><br>The interview, one question at a time.</td>
    <td><img src="docs/images/review.png" alt="Review card"><br>What the AI understood, in your own words.</td>
  </tr>
  <tr>
    <td><img src="docs/images/building.png" alt="Building the plan"><br>Writing the plan, with each search shown live.</td>
    <td><img src="docs/images/plan-checked.png" alt="A checked module"><br>A checked module and what it found.</td>
  </tr>
  <tr>
    <td><img src="docs/images/home.png" alt="Home"><br>Home: every marathon and how far along it is.</td>
    <td><img src="docs/images/marathon-settings.png" alt="Marathon settings"><br>A marathon's own Settings: about you for this plan, and sites it leaves out.</td>
  </tr>
  <tr>
    <td><img src="docs/images/global-settings.png" alt="Global settings"><br>Global settings: about you, appearance, interview length, chat memory, AI channel.</td>
    <td><img src="docs/images/ai-activity.png" alt="AI activity"><br>AI activity: every call and its steps.</td>
  </tr>
</table>

The chat, drawn from example data (a made-up watercolor marathon and replies written for the
pictures), not a real run:

<table>
  <tr>
    <td width="50%"><img src="docs/images/chat.png" alt="The chat beside the plan"><br>The chat beside the plan, about one track: a photo of your work, a reply, and a file ready to send.</td>
    <td width="50%"><img src="docs/images/chat-save-as-feedback.png" alt="Save as feedback"><br>Save as feedback: cut a reply down to what later modules should know.</td>
  </tr>
  <tr>
    <td><img src="docs/images/chat-saved-as-feedback.png" alt="Saved as feedback"><br>Saved: modules written from now on read it.</td>
    <td><img src="docs/images/chat-memory.png" alt="Memory view"><br>Memory: exactly what your next message is sent with.</td>
  </tr>
</table>

## AI channels and your data

| Channel | What you need | Where your words go |
|---|---|---|
| Claude Code | [Claude Code](https://code.claude.com/docs) installed and signed in | Anthropic, under your own Claude sign-in |
| Anthropic API | An API key from [console.anthropic.com](https://console.anthropic.com), billed per use | Anthropic, on your API account |
| OpenAI-compatible | A server address and model name, an API key if the server needs one, and a [Tavily](https://tavily.com) key for web search | The server you enter; web searches go to Tavily |

Your marathons and chats are kept in one SQLite file in your Windows app data folder, and
files you attach to a chat in an `attachments` folder beside it. A file is sent to your AI
channel once, with the message it is attached to. API keys are kept in
Windows Credential Manager, never in that file or in the app's settings.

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

## Requirements

- Windows 10 or 11. The app is developed and tested on Windows.
- One of the AI channels above.
- To run from the code: [uv](https://docs.astral.sh/uv/), which installs the right Python version
  and the app's dependencies.

## Getting started

To run the app from the code instead of the installer:

```powershell
git clone https://github.com/gregfang1031/learning-marathon.git
cd learning-marathon
uv sync
uv run learning-marathon
```

`uv sync` installs everything listed in `uv.lock` into a local `.venv` folder, and `uv run`
starts the app inside it. The first time it opens, the app asks you to pick an AI channel and
test it.

To build the installer, install [Inno Setup 6](https://jrsoftware.org/isinfo.php)
(`winget install JRSoftware.InnoSetup`) and run:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

It bundles the app with PyInstaller, checks that no file path from the build machine went into
the bundle, and writes `dist\LearningMarathon-Setup-<version>.exe`, with the version taken from
`pyproject.toml`.

## Development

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

To score the plans the app writes for a set of made-up learners (a no-budget iPad beginner, a
coder with three hours a week, a phone-only language learner), run the evaluation. It needs Claude
Code signed in and writes [evals/results.md](evals/results.md):

```powershell
uv run python evals/run_eval.py
```

Three more evaluations, each writing its results next to its script:

- [Planted mistakes](evals/planted-results.md) (`run_planted.py`): 15 tracks, 11 with one known
  mistake each, through the track check.
- [Plain-chat baseline](evals/baseline-results.md) (`run_baseline.py`): eight learners in
  `evals/profiles.py` asked of the same model in a plain chat, given only the basics and again
  given every interview answer.
- [Profiles, draft against final](evals/profiles-results.md) (`run_profiles.py`): the same eight
  learners through the app, first draft against the version after "Write again with these fixes".

Both of the last two score each track from 1 to 5 against a written rubric
([`evals/rubric.py`](evals/rubric.py), fixed before the run), each criterion on its own and then
a weighted total.

## Roadmap

Planned, not built yet:

- A pacing dashboard that notices when you fall behind and lets you choose: keep the date, move
  it, or trim the plan.
- Resuming an unfinished interview where you left it.

## Why I'm building this

Finding good materials to learn something informally online takes a lot of searching, and AI
chats and AI learning tools rarely fit the plan to the learner, pace it or track progress. I first
built this idea as a local web portal for my own learning, and this app is that idea made for
anyone to use.

## Getting help

Bug reports and ideas are welcome as [issues](https://github.com/gregfang1031/learning-marathon/issues).

## License

Released under the MIT License. See [LICENSE](LICENSE).
