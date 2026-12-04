"""Checks a PyInstaller build folder before it goes into the installer.

Usage: uv run python packaging/check_build.py <build folder> <private text>...

It fails if any file in the build, or any module packed inside the .exe, contains one of the
private texts (build.ps1 passes the builder's home folder and the repo's folder, so that no path
from the build machine ships), or if anything that is not part of the app went in: a database,
the tests, the evaluations or the virtual environment.
"""

import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader

# Names that belong to the repo or the build machine, never to the app.
NOT_APP_FILE_SUFFIXES = (".db", ".db-journal", ".db-wal")
NOT_APP_FOLDERS = (".venv", ".git", "tests", "evals", "__pycache__")
NOT_APP_MODULES = ("tests", "evals", "fakes", "conftest", "pytest", "pytestqt")
PYZ_ITEM = "z"  # the CArchive type code of an embedded module archive


def variants(text: str) -> list[bytes]:
    """The text as it may appear inside a file: either slash, UTF-8 or UTF-16, lower case."""
    forms = {text, text.replace("\\", "/"), text.replace("/", "\\")}
    found: list[bytes] = []
    for form in forms:
        lowered = form.lower()
        found += [lowered.encode("utf-8"), lowered.encode("utf-16-le")]
    return found


def contents(folder: Path) -> Iterator[tuple[str, bytes]]:
    """Every file in the folder, plus every member of a zip and every module inside an .exe."""
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(folder).as_posix()
        data = path.read_bytes()
        yield name, data
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                for member in archive.namelist():
                    yield f"{name}/{member}", archive.read(member)
        if path.suffix == ".exe":
            yield from exe_contents(path, name)


def exe_contents(path: Path, name: str) -> Iterator[tuple[str, bytes]]:
    """The entries PyInstaller packed into the .exe, unpacked so their text can be read."""
    package = CArchiveReader(str(path))
    for entry, (*_, typecode) in package.toc.items():
        if typecode == PYZ_ITEM:
            modules = package.open_embedded_archive(entry)
            assert isinstance(modules, ZlibArchiveReader)
            for module in modules.toc:
                data = modules.extract(module, raw=True)
                yield f"{name}/{entry}/{module}", data or b""
        else:
            yield f"{name}/{entry}", package.extract(entry) or b""


def not_app(name: str) -> bool:
    parts = name.replace("/", ".").split(".")
    if name.endswith(NOT_APP_FILE_SUFFIXES):
        return True
    if any(part in NOT_APP_FOLDERS for part in name.split("/")):
        return True
    # A module packed in the .exe: "<exe>/PYZ.pyz/tests.ui.test_x" starts with "tests".
    if "PYZ" in name:
        module = name.rsplit("/", 1)[-1]
        return module.split(".")[0] in NOT_APP_MODULES
    return parts[0] in NOT_APP_MODULES


def main() -> None:
    folder = Path(sys.argv[1])
    private = [form for text in sys.argv[2:] if text for form in variants(text)]
    problems: list[str] = []
    count = 0
    for name, data in contents(folder):
        count += 1
        if not_app(name):
            problems.append(f"not part of the app: {name}")
        lowered = data.lower()
        if any(form in lowered for form in private):
            problems.append(f"contains a path from this machine: {name}")
    if count == 0:
        problems.append(f"the build folder is empty: {folder}")
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(1)
    print(
        f"Checked {count} files: no paths from this machine, nothing outside the app."
    )


if __name__ == "__main__":
    main()
