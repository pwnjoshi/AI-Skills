"""Check everything the reel-paper-lime scripts need. Exit code 0 = ready."""
import importlib, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ok = True
for tool in ('ffmpeg', 'ffprobe'):
    print(f"{tool:14} {'OK' if shutil.which(tool) else 'MISSING (install ffmpeg)'}"); ok &= bool(shutil.which(tool))
for mod in ('numpy', 'PIL', 'cv2', 'faster_whisper', 'librosa'):
    try: importlib.import_module(mod); print(f'{mod:14} OK')
    except ImportError: print(f'{mod:14} MISSING (pip install -r scripts/requirements.txt)'); ok = False
fonts = json.load(open(os.path.join(HERE, '..', 'style.json'), encoding='utf-8'))['fonts']
for key in ('text', 'symbols'):
    hit = next((p for p in fonts[key] if os.path.exists(p if os.path.isabs(p) else os.path.join(HERE, '..', p))), None)
    print(f"font {key:9} {hit or 'MISSING (put a .ttf at assets/fonts/' + key + '.ttf)'}"); ok &= bool(hit)
print('READY' if ok else 'NOT READY'); sys.exit(0 if ok else 1)
