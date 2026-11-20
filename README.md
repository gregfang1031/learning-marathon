# Learning Marathon

Learning is a marathon, big or small. I hope this app can become your pacer, navigator and
motivator.

## What it is (vision)

The current vision: an app that turns something you want to learn or do into a paced plan of
personalized learning modules, based on each user's needs gathered through an interview. It paces
you through the plan, keeps track of the learning process, and curates a library containing the
details of each module: sources, instructions and much more. Each plan works toward something you
can make or do by the end, not necessarily a test to pass. Powered by AI.

There are built-in AI sessions that feel like a Claude chat, but each one is tied to a single task.
Instead of searching through a long, mixed chat history, the AI already knows where you are in your
marathon, what the task asks for, and how your earlier tasks went, and it stays on that one task.
Each session is recorded, and what you did is summarized and passed to the AI for your next task.

Planned features include fact checks, and feedback that shapes future modules: if a module feels
boring, later ones adapt. If you want to skip a module that later ones depend on, the AI explains
why it matters and suggests other ways through, such as a shorter version or a quick test to show
you already know it. Support for your own API key, a local Claude Code environment and more AI
integrations will come in later development.

## Why I'm building this

Do you ever feel frustrated about finding materials when you want to learn something informally
online? And do you feel that existing AI chats and other AI learning tools aren't personalized
enough, or don't pace you or track your progress? I was feeling exactly that, and I first made this
app as a local web portal for my own use. Now I want to share my idea with you.

## Status

Early development: the app opens an empty window. None of the features above exist yet.

## How to run

You need [uv](https://docs.astral.sh/uv/), which installs the right Python version and the app's
dependencies for you. The app is developed and tested on Windows.

```
uv sync
uv run learning-marathon
```

`uv sync` installs everything listed in `uv.lock` into a local `.venv` folder. `uv run` starts the
app inside it.

## Checks

These run automatically on every pull request and every push to `main`. To run them yourself:

```
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

They check for likely bugs, consistent formatting, type errors, and that the tests pass.

## License

Released under the MIT License. See [LICENSE](LICENSE).
