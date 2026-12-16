# Video editing skills

| Skill | Input | Output |
|---|---|---|
| [reel-paper-lime](reel-paper-lime/) | Raw talking-head / selfie takes (phone video) | 1080x1920 reel: tight cuts at 1.1x speed, A_clean grade, karaoke captions, head shots alternating with paper line-art scenes, lime cards, end card, mix at -14 LUFS |

## reel-paper-lime pipeline

```
setup.ps1 → cut.py → qa.py / fix.py → plan.json → render.py (--check, --preview) → mix.py
                                                    └── --start/--end --splice re-renders only the part you changed
```

**Requirements:**
- Windows, Python 3.10+, ffmpeg.
- Python packages: faster-whisper, numpy, opencv-python, pillow, librosa.
- Fonts: Arial Bold and Segoe UI Symbol. On other systems, change the paths in `style.json`.

**Music and sound effects:** use only tracks you own or have a licence for. The example plan expects them in `assets/` next to your `plan.json`.
