---
name: reel-paper-lime
description: Edit raw talking-head phone takes into a 9:16 Instagram/LinkedIn/Shorts reel in the "paper-lime" style - tight cough- and filler-free cuts, 1.1x speed, karaoke captions with lime keywords, head shots alternating with off-white paper line-art scenes (giant gradient words, checklists, counters, application document with a stamp), pop-in cards and a music + SFX mix at -14 LUFS. Use when someone gives selfie or talking-head clips and asks for an edited reel in this style.
---

# paper-lime reel

See `examples/preview.jpg` for the look (8 frames of a finished reel).

Paths below are relative to this skill's folder. Use `python3` instead of `python` on macOS and Linux.
All tunable values (colours, fonts, caption sizes, grade, cut padding, audio levels) live in `style.json`.

## 0. Setup (once)
- Windows: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- macOS / Linux: `bash scripts/setup.sh`

Both setups end with `scripts/check_env.py`. Continue only when it prints `READY`.

## 1. Cut
```
python scripts/cut.py --out WORK [--mirror] [--grade none] take1.mp4 take2.mp4 ...
```
- **Takes:** pass them in speaking order.
- **`--mirror`:** use it for front-camera clips where text in the shot reads backwards.
- **`--grade none`:** use it for dark or indoor footage, because the default grade is for bright outdoor footage.
- **Output:** `WORK/base.mov`, `WORK/voice.wav` and `WORK/timeline.json` (take boundaries plus word timings of the final audio).

## 2. QA the cut (never skip)
```
python scripts/qa.py WORK                        # transcript, loud non-word sounds, repeated words
python scripts/qa.py WORK --spec 0-2 11.8-13.5   # spectrogram image of suspicious ranges
python scripts/fix.py WORK 0.0-0.33 12.8-13.2    # remove ranges (backs up *_prevN)
```
- Repeat until the report is clean.
- Also remove stutters, repeated phrases and words that belong to another take.
- See `references/qa-guide.md` for how to read the spectrogram and how much margin to leave.

## 3. Write `WORK/plan.json`
- Read `references/plan-schema.md` and start from `examples/reel1_plan.json`.
- Hard rules:
  - **Only facts the speaker said.** No invented numbers, names, dates or claims on screen.
  - **One scene per take**, about half head and half paper scenes.
  - **Captions cover every spoken word,** in order.
- Then check how the captions line up with the speech:
```
python scripts/render.py WORK/plan.json --check
```
- The difference list must contain only spelling or word-split differences.
- `<not heard>` means the plan has words nobody said. Fix the plan.

## 4. Preview, render, mix
```
python scripts/render.py WORK/plan.json --preview 1.2,4,8.5,... --out WORK/preview.jpg
python scripts/render.py WORK/plan.json --out WORK/out/v1_video.mp4
python scripts/mix.py WORK/plan.json --video WORK/out/v1_video.mp4 --out WORK/out/v1.mp4
```
- **Preview:** pick one time inside every scene and look at the image before the full render, which takes minutes.
- **Mix:** use only music and SFX the user owns or has licensed. If there are none, ask; never download random tracks.

## 5. Fix only what changed
```
python scripts/render.py WORK/plan.json --start 23.5 --end 27 --splice WORK/out/v1_video.mp4 --out WORK/out/v2_video.mp4
python scripts/mix.py WORK/plan.json --video WORK/out/v2_video.mp4 --out WORK/out/v2.mp4
```
- If the cut itself changed (`fix.py`), every later time shifts, so do a full render.
- Never overwrite a delivered version: save v2, v3 and so on.

## 6. Done checklist
Check all of these before handing over:
- [ ] `qa.py` shows no unexplained loud sounds and no repeats.
- [ ] `--check` shows only spelling or split differences.
- [ ] The preview shows no card covering the face, no text off-screen, and captions on the chest area.
- [ ] The final file plays to the end, and its length matches the `total` in `WORK/events.json`.
- [ ] Every number on screen appears in the transcript.

More reading:
- `references/pitfalls.md`: known failure modes.
- `references/cover-and-caption.md`: when asked for a thumbnail or post caption.
