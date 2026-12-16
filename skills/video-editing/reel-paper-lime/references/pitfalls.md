# Known pitfalls

- **Long ffmpeg filter scripts:** use `-/vf file`. Some builds reject `-filter_script:v`.
- **Splice seams:** `--start`/`--end` are rounded to frames. If a splice shows a 1-frame jump, use multiples of 1/30 s.
- **Anchors shift:** when chunks are added or removed, every later `k:j` anchor moves. Re-run `--check`.
- **Text overflow:** long card or row text is not wrapped. Keep card lines short and look at the preview.
- **Grade:** the default grade darkens bright outdoor footage. On indoor footage use `cut.py --grade none` or replace `grade.chain` in `style.json`.
- **Fonts:** if a symbol (✈ ⌂ ↗ →) renders as a box, the symbols font is missing. Run `check_env.py`.
- **Render time:** a full render is roughly 10–15 min per minute of video on a laptop CPU. Use `--preview` and `--splice` while iterating.
