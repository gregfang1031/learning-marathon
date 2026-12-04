# Builds the Windows installer: dist\LearningMarathon-Setup-<version>.exe
#
# Needs uv and Inno Setup 6 (https://jrsoftware.org/isinfo.php, or
# `winget install JRSoftware.InnoSetup`). Run from anywhere:
#
#     powershell -ExecutionPolicy Bypass -File packaging\build.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Invoke-Step([string] $what, [scriptblock] $command) {
    Write-Host "== $what"
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

function Find-InnoSetup {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    )
    $onPath = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    throw "Inno Setup 6 was not found. Install it with: winget install JRSoftware.InnoSetup"
}

$iscc = Find-InnoSetup

# Start from nothing, so no file from an earlier build can end up in this one.
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

Invoke-Step "Install the locked dependencies" { uv sync --locked }
$version = uv run python -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])"
if ($LASTEXITCODE -ne 0 -or -not $version) { throw "Could not read the version from pyproject.toml." }
$version = $version.Trim()
Write-Host "Version $version"

Invoke-Step "Draw the app icon" { uv run python packaging/make_icon.py build/icon/learning-marathon.ico }
Invoke-Step "Bundle the app with PyInstaller" {
    uv run pyinstaller packaging/learning-marathon.spec --noconfirm --clean `
        --distpath build/pyinstaller-dist --workpath build/pyinstaller-work
}
Invoke-Step "Check the bundle for paths from this machine" {
    uv run python packaging/check_build.py "build/pyinstaller-dist/Learning Marathon" $env:USERPROFILE $root
}
Invoke-Step "Make the installer with Inno Setup" {
    & $iscc /Qp "/DAppVersion=$version" packaging/installer.iss
}

$installer = Get-Item "dist\LearningMarathon-Setup-$version.exe"
Write-Host ("Done: {0} ({1:N0} MB)" -f $installer.FullName, ($installer.Length / 1MB))
