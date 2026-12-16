# AI-Skills

A collection of [Claude Code skills](https://docs.claude.com/en/docs/claude-code/skills), grouped by category. Each skill is a self-contained folder: a `SKILL.md` that Claude reads, plus the scripts, config and examples it needs.

## Skills

| Category | Skill | What it does |
|---|---|---|
| [video-editing](video-editing/) | [reel-paper-lime](video-editing/reel-paper-lime/) | Turns raw talking-head phone takes into a 9:16 reel with tight cuts, karaoke captions with lime keywords, off-white "paper" line-art scenes, pop-in cards, and a music + SFX mix |

More categories will be added as new folders (for example `design/` or `writing/`).

## Install a skill

Copy the skill folder (not the category folder) into your Claude Code skills directory:

```powershell
git clone https://github.com/pwnjoshi/AI-Skills
Copy-Item -Recurse AI-Skills\video-editing\reel-paper-lime "$env:USERPROFILE\.claude\skills\"
```

On macOS or Linux the target is `~/.claude/skills/`. Restart Claude Code, then ask for the skill by name (for example `/reel-paper-lime`) or describe the task.

Each skill's `SKILL.md` lists its own setup steps and requirements.

## Layout

```
AI-Skills/
├── README.md
└── <category>/
    ├── README.md
    └── <skill-name>/
        ├── SKILL.md        # instructions + workflow Claude follows
        ├── style.json      # tunable constants (if any)
        ├── scripts/        # tools the skill runs
        └── examples/       # reference inputs/plans
```
