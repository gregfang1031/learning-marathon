# 1. Build the desktop app with Python, PySide6 and Qt Widgets

Status: Accepted, 2026-11-19

## Context

Learning Marathon is a desktop app for Windows. Its stack has to cover four needs:

- A window of its own, installed on the user's computer rather than opened in a browser.
- Text-heavy screens: module instructions, lists of sources with links, and Markdown.
- Starting other programs on the computer, such as command-line tools, and reading their output.
- An installer that people without developer tools can run.

Options considered:

- **Electron with TypeScript and React.** The UI is web code in a bundled copy of Chromium, and the
  logic runs in Node. It has a very large ecosystem and handles rich text well. Installers are
  roughly 80 to 150 MB, memory use is high, and the app is split into a main process and a
  renderer that talk through a bridge.
- **Tauri.** The UI is web code in Windows' built-in WebView2, with a Rust core. Installers are
  small (roughly 3 to 10 MB) and memory use is low. It needs the Rust toolchain and Microsoft's C++
  build tools, the code that touches the computer is naturally written in Rust, and every program
  the app may start has to be listed in a permissions file.
- **pywebview.** Python logic with a web UI in WebView2. It is light, but the app is written in two
  languages and the community is much smaller.
- **Flet and NiceGUI.** The UI is written in Python and drawn by Flutter (Flet) or as a web page
  (NiceGUI). Both look modern out of the box, but both are young, and Flet has had breaking changes
  between versions.
- **Python with Qt.** Qt is the most widely used toolkit for desktop apps written in Python, and
  established apps such as Anki and Calibre are built on it. Rich text and Markdown take more work
  than in a web UI, and Python apps take more effort to package.

Within Qt there were two more choices:

- **Bindings** (the code that lets Python call Qt): PySide6, made by The Qt Company under the LGPL,
  or PyQt6, made by Riverbank Computing under the GPL or a paid commercial license.
- **How screens are written:** Qt Widgets, built in Python, or QML, a separate declarative language
  for the UI.

## Decision

Build the app in Python with Qt, through the PySide6 bindings, and write the screens with Qt
Widgets.

Whether some screens embed web views (Qt WebEngine) for rich content is decided when the first
such screen is built.

## Consequences

- Screens and logic are written in one language, Python, and can be tested with Python's testing
  tools.
- Starting other programs uses Python's built-in `subprocess` module.
- PySide6's LGPL license is compatible with the project's MIT license, and the bindings are
  maintained by the company that develops Qt.
- Qt is widely used and well documented, so problems usually have known answers.
- Rich text needs more work than in a web UI. Qt's text views handle basic Markdown; anything richer
  means custom widgets or embedded web views, which add roughly 100 MB to the installer.
- Packaging a Python app for Windows takes more setup than Electron or Tauri, and installers are
  larger than Tauri's (roughly 50 to 150 MB).
- Qt Widgets look like a classic desktop program by default; a more modern look needs styling with
  QSS, Qt's style sheet language.
