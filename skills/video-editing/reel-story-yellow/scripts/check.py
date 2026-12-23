"""python scripts/check.py video.mp4 [n] -> <video>_frames.jpg (n frames) + duration/size/loudness printout"""
import sys, subprocess, re, numpy as np, cv2, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fx
v = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 8; d = fx.duration(v)
ts = [d * (i + 0.5) / n for i in range(n)]
fx.sheet([fx.grab(v, t, 1080, 1920) for t in ts], v.replace(".mp4", "_frames.jpg"), 4, [f"{t:.1f}s" for t in ts])
e = subprocess.run(["ffmpeg", "-hide_banner", "-i", v, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
I = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]; P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1]
print(f"{os.path.basename(v)} {d:.2f}s  I={I} LUFS  peak={P} dBFS")
