# Plan schema - reel-compare-panels

`python scripts/compare.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. A beat cache (`_beats.json`) is kept there.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `compare_v1.mp4` |
| `mode` | string | `"side"` | `side` or `reveal` |
| `seconds` | float | 10 | Render length |
| `a`, `b` | object | required | `{"src", "ss": 0, "cx": 0.5, "cy": 0.5}` - clip, start second, crop centre |
| `label_a`, `label_b` | string | `""` | Labels (side: small muted A, bold accent B; reveal: small centred pill) |
| `header` | `[line1, line2]` | none | Side: bold sans line + italic serif line |
| `header2_accent` | bool | false | Italic header line in the accent colour |
| `tone` | string | `"white"` | Paper: `white`, `beige` or `dark` |
| `accent` | string | `"orange"` | `orange`, `blue`, `green`, `red` or `gold` |
| `highlight_at` | float | none | Side: pulse and accent border on B (beat-snapped) |
| `cta`, `cta_at` | string, float | none, `seconds - 3.5` (min 1.5) | Side: CTA pill |
| `switch_at` | float | `0.45 x seconds` | Reveal: the switch time (beat-snapped) |
| `transition` | string | `"wipe"` | Reveal: `wipe` or `flash` |
| `end_title` | string | `""` | Reveal: italic serif title over the last 2 s, frame dimmed |
| `music` | object | none | `{"path", "start", "db"}` |
| `snap` | bool | true | Snap pulse / switch to music beats within 0.4 s |
| `clip_audio` | bool | true | Without music: use the clips' own sound (reveal: A then B, short crossfade) |
| `fade_out` | bool | true | 9-frame fade at the end |
| `style` | file name | `style.json` | Another style file in the skill folder |
