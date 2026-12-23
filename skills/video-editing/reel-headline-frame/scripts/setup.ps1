# One-time setup on Windows. Safe to re-run.
$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing ffmpeg via winget...'
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host 'Python not found. Install Python 3.10+ (winget install Python.Python.3.12) and re-run.'; exit 1
}
python -m pip install -r "$here\requirements.txt"
python "$here\gen_sfx.py"
python "$here\check_env.py"
