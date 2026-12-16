---
name: reel-lyric-dump
description: Turn a folder of the user's own photos and clips plus a song into a beat-synced 9:16 "lyric photo-dump" reel - rapid 2-frame flash cuts on strong beats, held shots while lyrics are sung, lyrics popping word by word in mixed red/white serif and flickering bold type (Devanagari supported), black end card that flips colour on the beat. Every cut lands on the beat (verified on the rendered file). Can suggest currently trending Reels songs. Use when someone wants a trending-song montage, photo dump, travel/vlog recap or lyric-text reel from their own media.
---

# Lyric photo-dump reel

Paths are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.
Tunable values (fonts, text styles, colours, pacing, grade) live in `style.json`.

## 0. Setup (once)
- Windows: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- macOS / Linux: `bash scripts/setup.sh`

Add `-Vocals` or `--vocals` to also install vocal separation (torch + demucs, about 300 MB), which gives much better lyric timing.

Continue only when `scripts/check_env.py` prints `READY`.

## 1. Choose the song and the music mode
Ask the user which mode they want. Read `references/music-and-trends.md` first.

- **trending:** a popular song from Instagram's library.
  1. If the user has no song in mind, suggest 3–5 currently trending Reels songs that fit the mood. Find them with a web search of public trend round-ups; never scrape Instagram.
  2. The user supplies a local copy of the song, used for timing only.
  3. The posted file has **no music**. The user adds the same sound inside Instagram.
- **licensed:** music the user owns or has a licence for, baked into the file. For example, their asset library, but not folders marked unverified.

```
python scripts/song.py SONG.mp3 --out WORK [--start 42.5] [--dur 12]
```
- Without `--start`, the script picks the most energetic section (usually the hook) and snaps it to a beat.
- Tell the user the chosen start time. In trending mode they need it to line up the sound in Instagram.

## 2. Lyrics: draft, user check, then timing
```
python scripts/lyrics.py WORK --lang hi        # draft transcript + sung regions (isolates vocals if demucs is installed)
```
- Sung lyrics transcribe badly, especially Hindi and Punjabi. **Always show the draft to the user** and get the real words: the lines they want on screen, romanized or in Devanagari, as they prefer.
- Write the confirmed lines to `WORK/lyrics.txt`, one sung line per line. Pin a line to a time range with `[5.6-6.3] Sez on the` if the automatic matching puts it in the wrong place.
- Then time each word to the vocals:
```
python scripts/lyrics.py WORK --text WORK/lyrics.txt
```
- Never put words on screen that the user hasn't confirmed.

## 3. Footage
```
python scripts/clips.py D:/path/to/photos D:/path/to/clips ... --out WORK
```
Look at `WORK/clips_sheet.jpg` and list the ids to exclude. **Always exclude:**
- **Sensitive images:** ID cards, documents, passwords or other private screens, chats, QR codes, bank details.
- **Not the user's own work:** screenshots, posters, flyers, collages, religious or other artwork, and photos that already have text on them.
- **Unusable shots:** sideways or broken images, and near-duplicates.
- **Other people:** if a shot is mainly other people, ask the user whether those people are OK with being posted.

## 4. Plan → preview → render → beat check
**The core rule of this style: every clip change lands on the music.**
- Cuts happen only on beats or even subdivisions of a beat. Beats are nudged onto the real drum hits.
- A held shot starts and ends on a beat, never when a lyric word starts.
- Flash bursts cut on every 1/8 beat (`--burst-div 4` for calmer).
- Never hand-edit a segment time to anything that isn't on the plan's `grid`.

```
python scripts/autoplan.py WORK --end-text "Kya?" [--end-at 10.1] --exclude 3,7,12
python scripts/render.py WORK/plan.json --preview 0.4,1.5,3,5,7,9,10.5
python scripts/render.py WORK/plan.json --mode trending --out WORK/out/v1   # v1_post.mp4 + v1_preview.mp4
python scripts/render.py WORK/plan.json --mode licensed --out WORK/out/v1   # v1.mp4 with the song
python scripts/beatcheck.py WORK/plan.json WORK/out/v1_preview.mp4 --clicks WORK/out/v1_clicks.mp4
```
- **Beat check:** `beatcheck.py` confirms every planned cut is on the beat grid and that the rendered video really cuts at that frame. It must print **`BEAT SYNC: PASS`** (all planned cuts on the grid, none missing). "Other big frame changes" are text pops, flicker and camera pans, not cuts. Add `--verbose` to list them. If it fails, fix the plan and re-render.
- **Click track:** `--clicks` adds a click on every cut. Listen: the clicks must sit on the drums.
- **End card:** `--end-text` must be a word from the confirmed lyrics. Leave it out for no end card. `--end-at` sets roughly when it starts; it snaps to a beat.
- **Tuning:** edit `WORK/plan.json` to swap clips, move or restyle text, or change holds and bursts. See `references/plan-schema.md`.
- **Preview first:** pick a time inside every lyric line and check the image before the full render, which takes about 1 minute per 10 s.

## 5. Done checklist
Check all of these before handing over:
- [ ] `beatcheck.py` prints `BEAT SYNC: PASS`, and the click video sounds on the beat.
- [ ] Every word on screen was confirmed by the user, and it appears when it is sung (watch `_preview.mp4`).
- [ ] No sensitive or private image appears in any frame, bursts included.
- [ ] No text covers a face or sits outside the safe area (y 250–1500).
- [ ] In trending mode, the user has `_post.mp4` (no music) and knows the song start time to set in Instagram.
- [ ] In licensed mode, the user has confirmed they own or have a licence for the song.
- [ ] Never overwrite a delivered version: save v2, v3 and so on.

More reading:
- `references/pitfalls.md`: known failure modes.
- `examples/README.md`: the reference reel this style is based on.
