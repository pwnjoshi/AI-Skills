#!/usr/bin/env bash
# Install skills from this repo into an AI tool's skills folder (macOS / Linux / Git Bash).
#   ./install.sh list
#   ./install.sh reel-paper-lime --tool claude
#   ./install.sh all --tool agents
#   ./install.sh reel-paper-lime --dest /any/skills/folder
#   ./install.sh reel-paper-lime --tool copilot --project /path/to/project
set -eu
REPO="$(cd "$(dirname "$0")" && pwd)"
SKILL="${1:-}"; shift || true
TOOL=claude; DEST=""; PROJECT="$PWD"
while [ $# -gt 0 ]; do case "$1" in
  --tool) TOOL="$2"; shift 2;; --dest) DEST="$2"; shift 2;; --project) PROJECT="$2"; shift 2;;
  *) echo "unknown option $1"; exit 1;; esac; done
if [ -z "$SKILL" ] || [ "$SKILL" = list ]; then
  for d in "$REPO"/skills/*/*/; do echo "$(basename "$(dirname "$d")")/$(basename "$d")"; done; exit 0; fi
if [ -z "$DEST" ]; then case "$TOOL" in
  claude)  DEST="$HOME/.claude/skills";;
  agents)  DEST="$HOME/.agents/skills";;
  codex)   DEST="$HOME/.codex/skills";;
  gemini)  DEST="$HOME/.gemini/skills";;
  copilot) DEST="$PROJECT/.github/skills";;
  *) echo "unknown tool $TOOL (claude|agents|codex|gemini|copilot) - or use --dest"; exit 1;; esac; fi
mkdir -p "$DEST"
found=0
for d in "$REPO"/skills/*/*/; do
  name="$(basename "$d")"
  if [ "$SKILL" = all ] || [ "$SKILL" = "$name" ]; then
    rm -rf "${DEST:?}/$name"; cp -R "$d" "$DEST/$name"; find "$DEST/$name" -name __pycache__ -prune -exec rm -rf {} +
    echo "installed $name -> $DEST/$name"; found=1; fi
done
[ $found = 1 ] || { echo "no skill named $SKILL (try: ./install.sh list)"; exit 1; }
