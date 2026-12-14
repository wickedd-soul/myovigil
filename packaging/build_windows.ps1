<#
.SYNOPSIS
Builds the standalone Windows desktop bundle (PyInstaller --onedir) and Inno Setup installer.
#>
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$PyExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    throw "Virtual environment Python not found at $PyExe"
}

Write-Host "==> [1/5] Generating Windows application icon..."
& $PyExe (Join-Path $Root "packaging\make_icon.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> [2/5] Building Svelte production frontend..."
Push-Location (Join-Path $Root "frontend")
npm.cmd run build
$npmCode = $LASTEXITCODE
Pop-Location
if ($npmCode -ne 0) { exit $npmCode }

Write-Host "==> [3/5] Running backend automated test suite..."
& $PyExe -m pytest backend\tests -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> [4/5] Building PyInstaller --onedir bundle..."
& $PyExe -m PyInstaller --clean --noconfirm (Join-Path $Root "packaging\sleepwatch.spec")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> [5/5] Compiling Inno Setup installer (SleepWatch-Setup-0.2.0-alpha.exe)..."
$IsccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { $Iscc = $cmd.Source }
}
if (-not $Iscc) {
    throw "Inno Setup 6 compiler (ISCC.exe) not found. Install JRSoftware.InnoSetup first."
}

& $Iscc (Join-Path $Root "packaging\installer.iss")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nDone! Outputs:"
Write-Host "  Portable folder : $Root\dist\SleepWatch\SleepWatch.exe"
Write-Host "  Windows setup   : $Root\dist\installer\SleepWatch-Setup-0.2.0-alpha.exe"
