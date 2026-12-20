# update.ps1 - rebuild the website from content\site.toml and (with -Apply) upload it to GitHub.
#
# Run one line at a time in PowerShell:
#   cd C:\GitHub\r-praveen0612.github.io
#   powershell -ExecutionPolicy Bypass -File tools\update.ps1
#       -> PREVIEW: gets the latest copy from GitHub, checks content\site.toml,
#          rebuilds the pages and lists what changed. Nothing is uploaded.
#   powershell -ExecutionPolicy Bypass -File tools\update.ps1 -Apply -Message "Publications: add the new paper"
#       -> the same, then saves a commit and uploads (pushes) the branch main to GitHub.
#          The live site changes about 1-2 minutes later.
#
# Needs: Git for Windows and Python 3.11 or newer ("py" launcher or "python").
# Guide: docs\HOW_TO_UPDATE_WEBSITE.md
# "-ExecutionPolicy Bypass" only lets this one run start; it changes no Windows setting.

param(
    [switch]$Apply,           # without it: preview only
    [string]$Message = ""     # the commit message (a short description of the change)
)

$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot      # the folder above tools\ = the site folder
Set-Location $repo
Write-Host "Site folder: $repo"

# 1. Find Python 3.11 or newer (the site builder needs its "tomllib" part)
$pyExe = $null; $pyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $v = (& py -3 -c "import sys; print(sys.version_info >= (3, 11), sys.version.split()[0])") 2>&1
    if ("$v" -like "True*") { $pyExe = "py"; $pyArgs = @("-3") }
}
if (-not $pyExe -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $v = (& python -c "import sys; print(sys.version_info >= (3, 11), sys.version.split()[0])") 2>&1
    if ("$v" -like "True*") { $pyExe = "python" }
}
if (-not $pyExe) {
    Write-Host "STOP: Python 3.11 or newer not found. Install it from python.org (tick 'Add python.exe to PATH'), then run again." -ForegroundColor Red
    exit 1
}
Write-Host "Python found: $("$v".Split(' ')[1])"

# 2. Safety: work only on the branch main (the branch local-history must never be uploaded)
$branch = (git rev-parse --abbrev-ref HEAD) 2>&1
if ("$branch" -ne "main") {
    Write-Host "STOP: this folder is on the branch '$branch', not 'main'. Run:  git switch main   and then this script again." -ForegroundColor Red
    exit 1
}

# 3. Get the latest copy from GitHub (in case something was changed there)
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "STOP: 'git pull' failed. Either there is no internet, or a file was changed both here and on github.com." -ForegroundColor Red
    Write-Host "See docs\HOW_TO_UPDATE_WEBSITE.md, section 4 'If something goes wrong'."
    exit 1
}

# 4. Check site.toml and rebuild the pages (the builder writes nothing if it finds an ERROR)
& $pyExe @pyArgs tools\build_site.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "STOP: content\site.toml has a mistake (see the ERROR lines above). Nothing was changed or uploaded." -ForegroundColor Red
    exit 1
}

# 5. Show what changed
Write-Host ""
Write-Host "Changed files (M = changed, ?? = new, D = deleted):"
$changes = git status --short --untracked-files=all
$waiting = [int](git rev-list --count origin/main..main)    # commits saved here but not yet on GitHub
if (-not $changes) {
    if ($waiting -eq 0) {
        Write-Host "  none - GitHub already has this version. Nothing to do."
        exit 0
    }
    Write-Host "  none, but $waiting saved commit(s) are not on GitHub yet:"
    git log --oneline origin/main..main | ForEach-Object { Write-Host "    $_" }
} else {
    $changes | ForEach-Object { Write-Host "  $_" }
}

# 6. Size check: GitHub refuses files over 100 MB; photos should be under about 0.5 MB
$tooBig = $false
foreach ($line in $changes) {
    $path = $line.Substring(3).Trim('"')
    if ($path -like "* -> *") { $path = $path.Split(">")[-1].Trim() }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }
    $mb = (Get-Item -LiteralPath $path).Length / 1MB
    if ($mb -ge 100) { Write-Host ("STOP: {0} is {1:N0} MB. GitHub refuses files over 100 MB." -f $path, $mb) -ForegroundColor Red; $tooBig = $true }
    elseif ($mb -ge 50) { Write-Host ("WARNING: {0} is {1:N0} MB (GitHub warns above 50 MB). Make it smaller if you can." -f $path, $mb) -ForegroundColor Yellow }
    elseif ($mb -ge 1 -and $path -like "assets/photos/*") { Write-Host ("WARNING: photo {0} is {1:N1} MB. Resize it (1600 px long side, under about 0.5 MB): guide section 2.10." -f $path, $mb) -ForegroundColor Yellow }
}
if ($tooBig) { Write-Host "Nothing was uploaded." -ForegroundColor Red; exit 1 }

if (-not $Apply) {
    Write-Host ""
    Write-Host "PREVIEW ONLY - nothing uploaded." -ForegroundColor Yellow
    Write-Host "To look at the result first, run:   py -m http.server 8000 --bind 127.0.0.1"
    Write-Host "then open http://localhost:8000 in your browser (stop the preview with Ctrl+C)."
    Write-Host "To upload, run:"
    Write-Host '  powershell -ExecutionPolicy Bypass -File tools\update.ps1 -Apply -Message "short description"'
    exit 0
}

# 7. Commit (if anything changed) and upload (only the branch main; never --all)
if ($changes) {
    if (-not $Message) { $Message = Read-Host "Short description of this change" }
    if (-not $Message) { $Message = "Update website" }
    git add -A
    git commit -m $Message
    if ($LASTEXITCODE -ne 0) { Write-Host "STOP: commit failed (see the lines above)." -ForegroundColor Red; exit 1 }
}
git push origin main
if ($LASTEXITCODE -ne 0) { Write-Host "STOP: upload failed. Check the internet connection, then run:  git push origin main" -ForegroundColor Red; exit 1 }
Write-Host ""
Write-Host "DONE. The live site https://r-praveen0612.github.io updates in about 1-2 minutes (then press Ctrl+F5)." -ForegroundColor Green
