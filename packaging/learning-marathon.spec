# PyInstaller build recipe for the Windows app. Run it through packaging/build.ps1, which
# makes the icon first and then wraps the result in the installer.
#
# Only three things from the repo go in: the Python modules the app imports, the icon files
# named below, and the app's name and version (read by the app for its web user agent).

from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 (SPECPATH is set by PyInstaller)
ICONS = ROOT / "src" / "learning_marathon" / "ui" / "icons"
APP_ICON = ROOT / "build" / "icon" / "learning-marathon.ico"
# PyInstaller copies the app's metadata folder because the app reads its version from it.
# Of that folder only METADATA is kept: the others are installer records, and
# direct_url.json holds the path of the code on the build machine.
APP_METADATA = "learning_marathon-"
KEEP_METADATA = "METADATA"

icon_files = sorted(ICONS.glob("*.svg")) + [ICONS / "LICENSE-tabler-icons.txt"]
datas = [(str(path), "learning_marathon/ui/icons") for path in icon_files]

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "launch.py")],
    pathex=[str(ROOT / "src")],
    datas=datas,
    # Only the app's own code; the test and evaluation folders never go in.
    excludes=["tkinter", "pytest", "pytestqt", "evals", "fakes"],
    noarchive=False,
    optimize=0,
)


def keep(entry):
    folder, _, name = entry[0].replace("\\", "/").partition("/")
    if folder.startswith(APP_METADATA) and folder.endswith(".dist-info"):
        return name == KEEP_METADATA
    return True


a.datas = [entry for entry in a.datas if keep(entry)]

pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Learning Marathon",
    icon=str(APP_ICON),
    console=False,  # a window app: no terminal opens beside it
    upx=False,
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    name="Learning Marathon",
    upx=False,
)
