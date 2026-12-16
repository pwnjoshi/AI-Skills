# AI-Skills

Skills and frameworks for AI coding agents. Every skill follows the open **Agent Skills** format (a folder with a `SKILL.md`), so the same folder works in any tool that supports it: Claude Code, OpenAI Codex, Gemini CLI, GitHub Copilot and others.

## Catalog

| Category | Skill | What it does |
|---|---|---|
| [video-editing](skills/video-editing/) | [reel-paper-lime](skills/video-editing/reel-paper-lime/) | Raw talking-head takes → 9:16 reel with tight cuts, karaoke captions, paper line-art scenes, pop-in cards and a music mix |
| [video-editing](skills/video-editing/) | [reel-lyric-dump](skills/video-editing/reel-lyric-dump/) | Your photos/clips + a song → beat-synced lyric photo-dump reel (flash cuts, word-by-word lyrics incl. Devanagari, end card); suggests trending songs, exports a music-free file for Instagram's licensed audio |

## Install

```bash
git clone https://github.com/pwnjoshi/AI-Skills
cd AI-Skills
./install.sh list                              # see all skills
./install.sh reel-paper-lime --tool claude     # one skill
./install.sh all --tool agents                 # everything
```
On Windows, use `.\install.ps1 reel-paper-lime -Tool claude` instead.

| `--tool` | Installs to | Status |
|---|---|---|
| `claude` | `~/.claude/skills/` | tested |
| `agents` | `~/.agents/skills/` | cross-tool folder, reported; check your tool's docs |
| `codex` | `~/.codex/skills/` | reported; check the OpenAI Codex docs |
| `gemini` | `~/.gemini/skills/` | reported; check the Gemini CLI docs |
| `copilot` | `<project>/.github/skills/` (use `--project`) | reported; check the GitHub Copilot docs |
| any other | `--dest /path/to/skills` | your tool's skills folder |

After installing, restart the tool. Then describe the task (for example "edit these takes into a reel") or call the skill by name.

Each skill has its own one-time setup in `scripts/setup.ps1` (Windows) or `scripts/setup.sh` (macOS/Linux).

## Repository layout

```
AI-Skills/
├── skills/<category>/<skill-name>/   ← one self-contained skill per folder
│   ├── SKILL.md                      what the agent reads: frontmatter + workflow + checklist
│   ├── references/                   long docs, loaded only when needed
│   ├── scripts/                      deterministic tools + requirements.txt + setup
│   ├── examples/                     a real worked example
│   └── style.json / config           tunable values (optional)
├── frameworks/                       shared code that is not a skill on its own
├── templates/skill-template/         copy this to start a new skill
├── tools/validate.py                 checks every skill (also runs in CI)
├── install.sh / install.ps1
└── CONTRIBUTING.md
```

## Add a skill
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Music, sound effects, fonts and footage you use with these skills keep their own licences.
