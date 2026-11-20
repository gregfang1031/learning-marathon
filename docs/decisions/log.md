# Decisions log

Smaller decisions, one line each. Decisions that are hard to reverse or shape many parts of the app
get their own numbered record in this folder instead.

| Date | Decision | Choice | Other options | Reason |
|---|---|---|---|---|
| 2026-11-20 | Package manager | uv | pip with venv, Poetry | One fast tool manages the Python version, the virtual environment, dependencies and the lock file, and it is widely adopted |
| 2026-11-20 | Lint and format | Ruff, for both | flake8 or pylint, with Black | One fast tool does both jobs, and it is the common choice for new Python projects |
| 2026-11-20 | Type checker | Pyright | mypy | The editor plugin uses Pyright too, so the editor and CI report the same type errors |
| 2026-11-20 | Tests | pytest with pytest-qt | unittest | pytest is the standard Python test runner, and pytest-qt lets tests create and check Qt windows |
| 2026-11-20 | Folder layout | src layout (`src/learning_marathon/`) | Flat layout | Tests run against the installed package, not against loose files in the repo folder |
| 2026-11-20 | Python version | 3.13 | 3.12 | Already set up for development, and supported by every dependency the project uses |
| 2026-11-20 | Qt package | `pyside6-essentials` (core Qt modules only) | `pyside6` (core plus all add-ons) | The app uses only core modules such as Qt Widgets; add-ons are added with the first feature that needs one |
| 2026-11-20 | CI machine | Windows | Linux, both | The app targets Windows, so the checks run on the same system and Qt needs no extra system packages |
| 2026-11-20 | When CI runs | On pull requests and on every push to `main` | Pull requests only | Small fixes committed straight to `main` get checked too |
