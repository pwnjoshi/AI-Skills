# Plan schema - reel-song-cards

`python scripts/talk_cards.py PLAN.json [--preview]`

## Paths and output
- **Relative paths** resolve against the plan file's folder first, then the skill folder.
- **Output** goes to `out/` beside the plan, or to `$REEL_OUT` if that is set.
- **Existing outputs** are never overwritten. The renderer writes the next free `_vN` instead.

## Keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `look` | string | `"songs"` | Must be `"songs"` for this skill |
| `video` | path | required | Cut talking-head video (cover-cropped to 1080x1920) |
| `voice` | path | required | Voice audio (may be the same file as `video`) |
| `out` | file name | required | For example `song_cards_v1.mp4` |
| `seconds` | float | voice length | Render length |
| `face` | object | `{"cx": 0.5, "cy": 0.42, "h": 0.3}` | Face centre and height as fractions of the frame. Cards go on the side away from the face, at about face height |
| `title` | string | none | Fixed title on top. `*word*` is drawn in cream. Balanced 2-line wrap, shrinks to fit |
| `mode` | string | `"stack"` | `stack`: older cards step back, darken and pile up (max 3 visible). `replace`: each new card throws the last one out sideways |
| `position` | string | `"side"` | `side` or `above` (above the head, scaled to fit; falls back to side if there is no room) |
| `tag` | string | `""` | Small tag on every cover, for example `sample music` |
| `accent` | list of words | `[]` | Caption words shown in cream. With no list, a number, else the longest non-filler word per phrase is picked |
| `cards` | list | required | See below |
| `music` | object | none | `{"path", "start", "db"}` (`db` defaults to -22) |
| `style` | path | `style.json` | Another style file |

## A card
```json
{"at": "walked", "nth": 1, "song": "Song name", "artist": "Artist name", "cover": "covers/my_cover.jpg", "dur": 3.0}
```
| Key | Meaning |
|---|---|
| `at` / `nth` | The spoken word it lands on, and which time it is said (1 = first). Case and punctuation are ignored |
| `song` | Name line under the cover (required; a card without it is skipped) |
| `artist` | Optional second line, with live equalizer bars beside it on the newest card |
| `cover` | Optional square-cropped image. Without it, a cover is generated from the name: a gradient, one of 5 shapes and the name typed in lowercase serif |
| `dur` | Optional seconds on screen; by default a card stays to the end (or until replaced) |

## Transcript
- **Engine:** faster-whisper. The model comes from `$WHISPER_MODEL` and defaults to `small.en`.
- **Cache:** the transcript is kept in `out/words.json`, keyed by the voice file's path, size and time, so it is reused until the voice changes.
