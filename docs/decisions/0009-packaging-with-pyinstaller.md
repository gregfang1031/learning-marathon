# 9. The app is packaged as a Windows .exe with PyInstaller

Status: Accepted, 2026-11-29.

## Context

The app runs from a copy of the code with `uv run`, which needs uv and a terminal. Learners
should be able to download it and open it by double-clicking. Packaging bundles Python, the
libraries and the app's code into a folder with an `.exe`.

Options considered:

- **PyInstaller:** the most widely used tool, quick builds, ready-made support for PySide6 and
  keyring.
- **pyside6-deploy:** Qt's own tool, built on Nuitka, which turns the code into C; may start
  faster and be smaller, but builds are much slower and need Microsoft's C++ build tools.
- **Briefcase:** makes an `.msi` installer directly, with more setup and less use with PySide6.
- **Not yet:** keep `uv run` only.

## Decision

Windows builds are made with PyInstaller, because it is the most common choice for packaging
Python apps.

## Consequences

- PyInstaller is a development dependency only; running from the code with `uv run` is unchanged.
- An unsigned `.exe` makes Windows show its "Windows protected your PC" warning until a signing
  decision is made.
- The Claude Code channel still needs Claude Code installed and signed in separately.
- One folder or one file, an installer or a zip, and building in CI are decided in the packaging
  PR.
