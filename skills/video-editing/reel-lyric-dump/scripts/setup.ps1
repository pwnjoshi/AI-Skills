# One-time setup on Windows. Add -Vocals to also install vocal separation (~300 MB). Safe to re-run.
param([switch]$Vocals)
$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing ffmpeg (full build) via winget...'
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host 'Install Python 3.10+ and re-run.'; exit 1 }
python -m pip install -r "$here\requirements.txt"
if ($Vocals) {
    python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
    python -m pip install demucs
}
python "$here\check_env.py"
