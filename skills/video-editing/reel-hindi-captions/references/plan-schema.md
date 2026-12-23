# Plan schema - reel-hindi-captions

`python scripts/hindi.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set. Transcripts (`words_ml_<lang>.json`) and shaped fonts (`_shape/`) are cached there too.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `video` | path | required | Cut 9:16 talking-head video |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `hindi_captions_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `mode` | `exact` / `auto` / `roman` | `exact` | Typed lines timed to speech / captions from the transcript / transcript in Latin (Hinglish) |
| `language` | whisper code | `auto` (exact), `hi` (auto), `en` (roman) | Language passed to whisper; `auto` lets it detect |
| `whisper_model` | string | `small` | Multilingual faster-whisper model (`small`, `medium`, `large-v3`). Also env `HINDI_WHISPER_MODEL` or `timing.whisper_model` in `style.json`. `*.en` models are refused |
| `lines` | list of strings | required in exact mode | Caption lines in spoken order. `*key*` marks the highlighted word (`*two words*` spans; neighbouring key words share one box). `"5.2 \| text"` pins the line's start; pins must increase |
| `sync` | `chars` / `segments` | `chars` | Exact mode: spread characters over voiced time (pauses over 0.25 s skipped), or map line k to whisper segment k (falls back to `chars` if counts differ) |
| `accent` | list of words | `[]` | Auto / roman modes: words to highlight, spelled as the transcript writes them |
| `auto_key` | bool | `true` | Lines with no `*key*` get one key per caption (a number first, else the longest non-stop word) |
| `key_single` | bool | `false` | Allow an auto key on one-word captions |
| `highlight` | `box` / `color` | `caption.highlight` (`box`) | Tilted yellow box, or yellow text |
| `title` | string | none | Small top title pill |
| `grade` | `warm` / `none` | `none` | Warm vlog grade from `style.json` |
| `sfx` | bool | `false` | Soft pop when a key word lands |
| `music` | object | none | `{"path", "start", "db"}`. All three are required, for example `"db": -24` |
| `face` | object | ignored | Accepted for compatibility; captions use the fixed `caption.y` |

## Caption chunks
- **Exact mode:** each line is split at typed punctuation (`, : ; । .`), then into the fewest balanced chunks of at most `caption.max_words` (4) words that fit one row.
- **Auto / roman modes:** chunks break at `max_words`, at sentence punctuation, or at pauses over `timing.punct_gap` (0.5 s).
- **Too wide:** a chunk goes to two balanced rows, then shrinks down to `caption.min_size`.
- **Timing:** a chunk shows `caption.lead` before its first word and holds `caption.hold_last` after its last word, or until the next chunk.
