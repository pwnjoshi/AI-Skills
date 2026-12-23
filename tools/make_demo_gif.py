"""Make a small muted demo GIF from a finished render (for README galleries).
python tools/make_demo_gif.py render.mp4 out.gif [--start 2] [--dur 5] [--width 270] [--fps 12]
Keeps files small (< 5 MB) and drops the audio, so no music ends up in the repo."""
import argparse, os, subprocess
a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("out")
a.add_argument("--start", type=float, default=1.0); a.add_argument("--dur", type=float, default=5.0)
a.add_argument("--width", type=int, default=270); a.add_argument("--fps", type=int, default=12); a.add_argument("--colors", type=int, default=128)
x = a.parse_args()
vf = f"fps={x.fps},scale={x.width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors={x.colors}:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(x.start), "-t", str(x.dur), "-i", x.src, "-an", "-filter_complex", vf, "-loop", "0", x.out], check=True)
print(f"wrote {x.out} ({os.path.getsize(x.out) / 1e6:.2f} MB)")
