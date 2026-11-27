# 4. Organize the code in layers: storage, ai, core, ui

Status: Accepted, 2026-11-26

## Context

The first real module, storage, is being added, and the layout it sets will shape every later
feature. The AI features need logic that can be tested without Qt and without a real model.

Options considered:

- **One file per feature at the top level** (`storage.py`, `interview.py`, ...). Simplest to start;
  screens, logic and data access mix as files grow.
- **Layers:** `storage` (SQLite), `ai` (channels), `core` (interview, plan and check logic), `ui`
  (screens). The common way to keep screens apart from logic and logic apart from data access.
- **One folder per feature,** each holding its own screens, logic and storage. Keeps a feature
  together; shared pieces such as the database and channels have no clear home.

## Decision

Organize `src/learning_marathon/` in four layers: `storage`, `ai`, `core` and `ui`, with `app.py`
as the entry point that connects them. Only `ui` and `app.py` import Qt; `app.py` needs it to
start the app and find the data folder. Dependencies point one way: `ui` uses `core`, and `core`
uses `ai` and `storage`. Each folder is created with its first file.
The layout is planned up front so later versions add files to existing layers instead of
reorganizing the code.

## Consequences

- Logic in `core` is plain Python, so its tests run on the fake channel without Qt or a real model.
- A new feature adds a file to each layer it touches; nothing already built has to move.
- Tests mirror the layers (`tests/storage/`, ...).
- There are more folders to move between than in a single-file app.
- The one-way rule holds only if every change keeps to it, which review checks.
