# Adding a skill

1. Copy `templates/skill-template/` to `skills/<category>/<skill-name>/`.
   - Use kebab-case for the name, at most 64 characters.
   - The name in `SKILL.md` must equal the folder name.
   - For a new category, also add `skills/<category>/README.md`.
2. Write `SKILL.md` (see the rules below).
3. Put repeatable work in `scripts/`. List packages in `scripts/requirements.txt` and provide both `setup.ps1` and `setup.sh`.
4. Add a real example to `examples/`.
5. Run `python tools/validate.py` and fix every `FAIL`.
6. Add a row to the catalog in `README.md` and to the category README.

## What makes a skill work well in any AI tool

| Rule | Why |
|---|---|
| The `description` says what the skill does and **"Use when …"** | Agents decide to load a skill from this one line. |
| Only `name` and `description` in the frontmatter | Other keys are tool-specific and may be ignored or rejected. |
| Plain steps: "run `python scripts/x.py …`, then check Y" | Never name one tool's buttons, commands or features. |
| Scripts for anything deterministic; `SKILL.md` for judgment | Scripts give the same result in every tool. Prose is where the agent decides. |
| `SKILL.md` short (≤ ~150 lines), detail in `references/` | Agents load references only when needed, which saves context and gives better focus. |
| A "Done checklist" with objective checks | Agents verify their own output before handing it over. |
| Hard rules stated explicitly (e.g. "only facts from the source") | Prevents made-up content. |
| No absolute personal paths, no secrets, no media files | Keeps the repo portable and safe to publish. CI blocks these. |
| Cross-platform: no hard-coded OS paths; fonts and binaries resolved or configurable | Skills run on Windows, macOS and Linux. |

## Frameworks
Shared code goes in `frameworks/`. A skill must still work when only its own folder is copied; see `frameworks/README.md`.

## Before pushing
```
python tools/validate.py
```
