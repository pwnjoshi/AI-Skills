# One-time setup for the reel-paper-lime skill (Windows).
# Installs ffmpeg (winget) and the Python packages the scripts need. Safe to re-run.
$ErrorActionPreference = 'Continue'
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host 'Installing ffmpeg via winget...'
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
} else { Write-Host 'ffmpeg: OK' }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host 'Python not found. Install Python 3.11+ (winget install Python.Python.3.12) and re-run.'; exit 1
}
python -m pip install --upgrade numpy pillow opencv-python faster-whisper librosa qrcode
# Fonts used: Arial Bold (arialbd.ttf) and Segoe UI Symbol (seguisym.ttf) ship with Windows.
foreach ($f in 'arialbd.ttf', 'seguisym.ttf') {
    if (Test-Path "C:\Windows\Fonts\$f") { Write-Host "font $f: OK" } else { Write-Host "font $f: MISSING" }
}
python -c "import faster_whisper, cv2, PIL, librosa; print('python packages: OK')"
