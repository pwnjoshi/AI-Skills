"""Check everything reel-lyric-dump needs. Exit code 0 = ready."""
import importlib, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ST, find_font
ok = True
def row(name, good, msg): print(f'{name:16} {"OK" if good else msg}')
for tool in ('ffmpeg', 'ffprobe'):
    row(tool, shutil.which(tool), 'MISSING (install ffmpeg)'); ok &= bool(shutil.which(tool))
if shutil.which('ffmpeg'):
    v = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True).stdout
    hb = '--enable-libharfbuzz' in v; row('ffmpeg harfbuzz', hb, 'MISSING (Devanagari and other complex scripts will render broken; use a full ffmpeg build)')
for mod in ('numpy', 'PIL', 'cv2', 'faster_whisper', 'librosa'):
    try: importlib.import_module(mod); row(mod, True, '')
    except ImportError: row(mod, False, 'MISSING (pip install -r scripts/requirements.txt)'); ok = False
try: importlib.import_module('demucs'); row('demucs (opt.)', True, '')
except ImportError: row('demucs (opt.)', False, 'not installed - lyric timing works but is less accurate (pip install -r scripts/requirements-vocals.txt)')
for key in ST['fonts']:
    if key.startswith('_'): continue
    f = find_font(key); row(f'font {key}', f, f'MISSING (put a .ttf at assets/fonts/{key}.ttf)'); ok &= bool(f)
print('READY' if ok else 'NOT READY'); sys.exit(0 if ok else 1)
