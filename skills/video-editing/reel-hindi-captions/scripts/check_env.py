"""Check everything this skill's renderer needs. Exit code 0 = ready."""
import importlib, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE); ok = True
for tool in ('ffmpeg', 'ffprobe'):
    print(f"{tool:14} {'OK' if shutil.which(tool) else 'MISSING (install ffmpeg)'}"); ok &= bool(shutil.which(tool))
for mod in ('numpy', 'PIL', 'cv2', 'faster_whisper', 'librosa', 'fontTools'):
    try: importlib.import_module(mod); print(f'{mod:14} OK')
    except ImportError: print(f'{mod:14} MISSING (pip install -r scripts/requirements.txt)'); ok = False
if ok:
    import fx
    for sf in sorted(f for f in os.listdir(ROOT) if f.startswith('style') and f.endswith('.json')):
        for kind, names in json.load(open(os.path.join(ROOT, sf), encoding='utf-8')).get('fonts', {}).items():
            if isinstance(names, str): names = [names]
            try: print(f"font {kind:12} {os.path.basename(fx.find_font(names, kind))}")
            except SystemExit as e: print(f"font {kind:12} MISSING - {e}"); ok = False
if ok:   # this skill shapes Devanagari with ffmpeg drawtext and needs a font that has Devanagari glyphs
    import subprocess
    f = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True).stdout
    has_dt = ' drawtext ' in f; print(f"{'ffmpeg drawtext':14} {'OK' if has_dt else 'MISSING (use an ffmpeg build with libfreetype + libharfbuzz)'}"); ok &= has_dt
    from fontTools.ttLib import TTCollection, TTFont
    st = json.load(open(os.path.join(ROOT, 'style.json'), encoding='utf-8')); fp = fx.find_font(st['fonts']['devanagari'], 'devanagari')
    faces = TTCollection(fp).fonts if fp.lower().endswith(('.ttc', '.otc')) else [TTFont(fp)]
    deva = any(0x915 in (x.getBestCmap() or {}) for x in faces)
    print(f"{'devanagari':14} {'OK' if deva else 'MISSING - ' + os.path.basename(fp) + ' has no Devanagari glyphs; install Noto Sans Devanagari or put one in assets/fonts/'}"); ok &= deva
sfx = os.path.join(ROOT, 'assets', 'sfx')
print(f"sound effects  {'OK' if os.path.isdir(sfx) and os.listdir(sfx) else 'none yet (python scripts/gen_sfx.py) - optional'}")
print('READY' if ok else 'NOT READY'); sys.exit(0 if ok else 1)
