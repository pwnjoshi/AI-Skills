"""Cross-platform smoke test: run every video skill's example plans in --preview mode on generated media.

python tools/smoke_test.py                 # all skills
python tools/smoke_test.py reel-word-stacks reel-fast-doc
Needs ffmpeg + each skill's requirements. Makes fake footage, music, images and a transcript (no Whisper download),
so it checks that renderers, fonts, paths and ffmpeg filters work on this OS - not how good the edit looks.
Exit code 1 if any preview fails."""
import glob, json, os, re, shutil, subprocess, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills", "video-editing")
KIT = {"fx.py", "check.py", "gen_sfx.py", "check_env.py"}
HELPERS = re.compile(r"^(make_|cut\.py|fix\.py|mix\.py|qa\.py)")
SKIP = {"reel-paper-lime"}          # multi-step pipeline (cut -> plan -> render); covered by check_env only
VID, AUD, IMG = (".mp4", ".mov", ".mkv"), (".wav", ".mp3", ".m4a", ".aac"), (".png", ".jpg", ".jpeg")
SPEECH = ("Most people pay $2,000 to walk in here and I have walked in twice completely free. Last year, I came here on "
          "All Builders Welcome Grant. This year, they brought me back as an alumni advisor to mentor those grantees. "
          "The conference pass cost alone over $2,000. One, two, three, this tells you what to build next.").split()
HINDI = "मैंने यह रील कोड से बनाई है और यह पूरी तरह मुफ़्त है आज हम सीखेंगे कि रील कैसे बनती है".split()

def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def make_video(p, dur=60):
    ff("-f", "lavfi", "-i", f"testsrc2=size=720x1280:rate=30:duration={dur}", "-f", "lavfi", "-i",
       f"sine=frequency=220:sample_rate=48000:duration={dur}", "-af", "volume=0.3", "-shortest",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", p)
def make_audio(p, dur=200):   # a beat every 0.5 s over a low tone, so beat detection has something to find
    expr = "0.6*sin(2*PI*60*t)*exp(-25*mod(t,0.5))+0.15*sin(2*PI*220*t)"
    ff("-f", "lavfi", "-i", f"aevalsrc='{expr}|{expr}':s=48000:d={dur}", p)
def make_image(p, alpha=False):
    w, h = (900, 900) if alpha else (1290, 2796)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0) if alpha else (40, 70, 120, 255)); d = ImageDraw.Draw(im)
    if alpha: d.ellipse((100, 100, w - 100, h - 100), fill=(200, 60, 60, 255))
    else:
        for y in range(0, h, 120): d.rectangle((60, y + 20, w - 60, y + 90), fill=(230, 230, 240, 255) if (y // 120) % 3 else (250, 200, 40, 255))
    (im if p.lower().endswith(".png") else im.convert("RGB")).save(p)

def words_for(plan, hindi=False):
    base = HINDI if hindi else SPEECH
    extra = []
    for a in re.findall(r'"(?:at|from|to|word|on)":\s*"([^"]+)"', json.dumps(plan, ensure_ascii=False)):
        a = a.split("#")[0].strip()
        if a and not re.match(r"^[\d:.\-]+$", a) and a.lower() not in {w.lower().strip(".,") for w in base + extra}: extra.append(a)
    toks = (base + extra) * 3; t = 0.3; out = []
    for w in toks: out.append({"w": w, "t0": round(t, 3), "t1": round(t + 0.26, 3)}); t += 0.3
    return out

def prepare(plan, d):
    fd = plan.get("footage_dir") or ""
    def walk(x, key=""):
        if isinstance(x, dict): [walk(v, k) for k, v in x.items()]
        elif isinstance(x, list): [walk(v, key) for v in x]
        elif isinstance(x, str) and not os.path.isabs(x) and key != "out":
            ext = os.path.splitext(x)[1].lower()
            if ext not in VID + AUD + IMG: return
            rel = os.path.join(fd, x) if key == "src" and fd and not x.startswith(("takes/", "assets/")) else x
            p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            if os.path.exists(p): return
            if ext in VID: make_video(p)
            elif ext in AUD: make_audio(p)
            else: make_image(p, alpha=key in ("img", "imgs") or "hoodie" in x or "icon" in x or "ticket" in x)
    walk(plan)

def renderer(skill):
    c = [f for f in os.listdir(os.path.join(SKILLS, skill, "scripts")) if f.endswith(".py") and f not in KIT and not HELPERS.match(f)]
    if len(c) != 1: raise SystemExit(f"{skill}: can't tell the renderer from {c}")
    return os.path.join(SKILLS, skill, "scripts", c[0])

def main():
    want = sys.argv[1:] or sorted(s for s in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, s)))
    tmp = tempfile.mkdtemp(prefix="skill_smoke_"); results = []; env0 = dict(os.environ, PYTHONIOENCODING="utf-8")
    for skill in want:
        chk = subprocess.run([sys.executable, os.path.join(SKILLS, skill, "scripts", "gen_sfx.py")], capture_output=True, text=True, env=env0)
        chk = subprocess.run([sys.executable, os.path.join(SKILLS, skill, "scripts", "check_env.py")], capture_output=True, text=True, env=env0)
        ready = chk.returncode == 0
        results.append((skill, "check_env", ready, "" if ready else chk.stdout[-600:]))
        if skill in SKIP or not ready: continue
        for plan_path in sorted(glob.glob(os.path.join(SKILLS, skill, "examples", "*.json"))):
            name = f"{skill}/{os.path.basename(plan_path)}"; d = os.path.join(tmp, skill, os.path.splitext(os.path.basename(plan_path))[0])
            os.makedirs(d, exist_ok=True); plan = json.load(open(plan_path, encoding="utf-8"))
            try: prepare(plan, d)
            except Exception as e: results.append((name, "preview", False, f"media generation failed: {e}")); continue
            shutil.copy(plan_path, os.path.join(d, "plan.json"))
            wj = os.path.join(d, "words.json"); json.dump({"words": words_for(plan, "hindi" in skill)}, open(wj, "w", encoding="utf-8"), ensure_ascii=False)
            env = dict(env0, REEL_WORDS_JSON=wj, REEL_OUT=os.path.join(d, "out"))
            t = time.time()
            try:
                r = subprocess.run([sys.executable, renderer(skill), "plan.json", "--preview"], cwd=d, env=env, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=900)
                sheets = glob.glob(os.path.join(d, "out", "**", "*.jpg"), recursive=True)
                ok = r.returncode == 0 and bool(sheets)
                results.append((name, f"preview {time.time() - t:.0f}s", ok, "" if ok else (r.stdout[-800:] + "\n" + r.stderr[-1500:])))
            except subprocess.TimeoutExpired: results.append((name, "preview", False, "timed out after 900 s"))
    bad = [r for r in results if not r[2]]
    for n, what, ok, log in results: print(f"{'PASS' if ok else 'FAIL'}  {n:55} {what}")
    for n, what, ok, log in bad: print(f"\n----- {n} ({what}) -----\n{log.strip()}")
    print(f"\n{len(results) - len(bad)}/{len(results)} passed on {sys.platform}  (work files: {tmp})")
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
