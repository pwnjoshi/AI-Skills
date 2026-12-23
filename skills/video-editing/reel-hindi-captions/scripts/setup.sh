#!/usr/bin/env bash
# One-time setup on macOS / Linux. Safe to re-run.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
if ! command -v ffmpeg >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then brew install ffmpeg
  else echo "ffmpeg not found. Install it (e.g. 'sudo apt install ffmpeg') and re-run."; exit 1; fi
fi
# Hindi captions need ffmpeg's drawtext filter (libfreetype + libharfbuzz). Homebrew's plain "ffmpeg" lacks it; "ffmpeg-full" has it.
if ! ffmpeg -hide_banner -filters 2>/dev/null | grep -q " drawtext "; then
  if command -v brew >/dev/null 2>&1; then
    brew install ffmpeg-full
    FULL="$(brew --prefix ffmpeg-full)/bin"; export PATH="$FULL:$PATH"
    echo "Add this to your shell profile so the Hindi renderer finds it:  export PATH=\"$FULL:\$PATH\""
  else echo "Your ffmpeg has no drawtext filter. Install a full build (e.g. 'sudo apt install ffmpeg' on Ubuntu/Debian) and re-run."; fi
fi
PY="$(command -v python3 || command -v python)" || { echo "Python 3.10+ not found."; exit 1; }
"$PY" -m pip install -r "$HERE/requirements.txt"
"$PY" "$HERE/gen_sfx.py"
"$PY" "$HERE/check_env.py"
