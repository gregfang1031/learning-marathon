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
| 2026-11-26 | Settings storage | `QSettings` in the Windows registry, Qt's default | `QSettings` with an INI file, a table in the database | Qt's standard settings tool with its default backend needs almost no code |
| 2026-11-26 | Data folder | `AppData\Local\Learning Marathon` (Qt's `AppLocalDataLocation`) | `AppData\Roaming` (`AppDataLocation`), `Documents\Learning Marathon` | The database stays on this computer and can grow without being copied between computers on managed networks, and it stays out of the user's personal folders |
| 2026-11-26 | Caches | Plain files in `AppData\Local\Learning Marathon\cache` (Qt's `CacheLocation`) | A table in the database | Cached pages can be deleted at any time without touching user data, and they stay out of the database and its backups |
| 2026-11-26 | Database file name | `learning-marathon.db` | `learning-marathon.sqlite3`, `data.db` | The app's name with the most common SQLite file extension, so the file is recognizable on its own |
| 2026-11-26 | Route to OpenAI and other providers | `openai` SDK with a configurable base URL, which also reaches OpenAI-compatible servers | One OpenAI-format channel for every provider, Claude included; LiteLLM | Each provider's own SDK is the common practice, and many providers and local servers accept OpenAI's request format |
| 2026-11-26 | API key storage | `keyring`, which stores keys in Windows Credential Manager | Environment variables only, `QSettings` | The common practice, and the key is kept encrypted under the user's Windows login instead of in plain text |
| 2026-11-26 | Slow AI calls | Worker threads (`QThreadPool`) for every channel, with results sent to the window by signals | `QProcess` for headless Claude Code and threads for the APIs; asyncio with a Qt bridge | The common practice for slow calls in Qt apps, and one pattern covers every channel |
| 2026-11-26 | Faking AI in tests | A fake channel for feature tests, and mocked SDK and subprocess calls for each channel's own tests | Only one of the two; recorded real responses | The common practice: features are tested without any channel, and each channel's handling of requests and replies is tested on its own |
| 2026-11-26 | Real AI calls in tests | Tests may call headless Claude Code and skip when it is not signed in; they never call a pay-per-use API | Fakes and mocks only; a separate script run by hand | Headless calls cost nothing on a subscription, while API calls are billed; CI has no Claude Code sign-in |
| 2026-11-26 | Default models | Claude channels: two tiers, Sonnet and Opus, chosen per task. OpenAI: a mid-tier model, named when the channel is built. Other servers: the model the user enters. More choices in settings as features ship | Decide with the first feature; the user picks every model | Two tiers keep the first choice simple, and the settings grow with the features that need them |
| 2026-11-26 | Qt organization name | "Learning Marathon", which moves the data folder to `AppData\Local\Learning Marathon\Learning Marathon` | No organization name (Qt's settings then need their location named in code each time), a developer name such as `gregfang1031` | Qt's default settings location works without extra code, and the folders stay named after the app |
