# Plan schema - reel-podcast-clip

`python scripts/podcast.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. The transcript is cached there as `words.json`.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `out` | file name | required | For example `podcast_v1.mp4` |
| `layout` | `stack` / `active` / `auto` | `stack` | Stacked panels / full frame on the speaker with cuts / stack that punches in on long turns |
| `a`, `b` | object | required (unless `wide`) | `{"video", "ss", "name", "face": {"cx", "cy"}, "track"}`, see below |
| `wide` | object | none | One video with both people: `{"video", "ss", "boxes": {"a": [x, y, w, h], "b": [x, y, w, h]}}`. Boxes in source pixels (after rotation) or 0-1 fractions; at least 40 px |
| `audio` | path | camera A's or the wide video's sound | The mixed audio. Camera B's sound is never used. With two `track`s and no `audio`, the mix is the tracks summed |
| `audio_ss` | float | 0 | Start second for `audio` and the tracks |
| `seconds` | float | audio length | Render length (capped at the audio length) |
| `turns` | string or list | none | `"0-4.2 A, 4.2-9 B"`, or lines `"word \| A"` / `"5.3 \| B"` (`word#2` = 2nd time said), or `[{"t0", "t1", "who"}]`. Ignored when both tracks are given |
| `punch_min` | float | 4.0 | Auto layout: punch in on turns at least this long |
| `split` | float | 0.5 | Divider height as a fraction of the frame |
| `show_title` | string | none | Pill on the divider (top of the frame while punched in). Must fit `pill.max_w` |
| `progress` | bool | `false` | Thin progress bar at the top, in the speaker's colour |
| `preview_name` | file name | `preview_sheet.jpg` | Name of the preview sheet |
| `music` | object | none | `{"path", "start", "db"}`; `db` defaults to -24 |

## A speaker (`a` / `b`)
- **`video` / `ss`:** the camera and its sync start second.
- **`name`:** name tag (blank = no tag).
- **`face`:** `{"cx", "cy"}` focal point 0-1 (default 0.5 / 0.42); the panel crop is centred on it.
- **`track`:** that speaker's own mic recording. Give both or none; turns are then found from loudness.

## Turns
- **Gaps** keep the previous speaker; the first turn always starts at 0.
- **Active layout:** turns shorter than `turns.min_shot` (0.8 s) do not cut.
- **Auto layout:** a punch starts `auto.delay` (0.9 s) into a long turn and ends `auto.end_before` (0.35 s) before it.
- **Captions** never straddle a speaker change; the spoken word is drawn in the speaker's colour.
