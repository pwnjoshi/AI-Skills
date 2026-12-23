#!/usr/bin/env bash
# One-time setup on macOS / Linux. Safe to re-run.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
if ! command -v ffmpeg >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then brew install ffmpeg
  else echo "ffmpeg not found. Install it (e.g. 'sudo apt install ffmpeg') and re-run."; exit 1; fi
fi
PY="$(command -v python3 || command -v python)" || { echo "Python 3.10+ not found."; exit 1; }
"$PY" -m pip install -r "$HERE/requirements.txt"
"$PY" "$HERE/gen_sfx.py"
"$PY" "$HERE/check_env.py"
