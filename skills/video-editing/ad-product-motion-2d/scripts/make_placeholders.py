"""Draw simple placeholder product cutouts (hoodie silhouettes, transparent PNG) for testing this style.
Writes <skill>/assets/demo/hoodie_{black,cream,navy,grey}.png (or the folder given as the first argument).
Real use: replace them with your own transparent PNG cutouts of the product.
  python scripts/make_placeholders.py [OUT_DIR]"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "demo")
os.makedirs(OUT, exist_ok=True)
COLS = {"black": (34, 34, 38), "cream": (236, 226, 204), "navy": (40, 52, 86), "grey": (150, 152, 156)}
def hoodie(col, w=600, h=660):
    S = 2; im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    s = lambda pts: [(x * S, y * S) for x, y in pts]
    dark = tuple(max(0, int(c * 0.72)) for c in col); light = tuple(min(255, int(c * 1.12) + 8) for c in col)
    d.polygon(s([(150, 170), (40, 300), (10, 560), (95, 580), (130, 360), (150, 640), (450, 640), (470, 360), (505, 580), (590, 560), (560, 300), (450, 170)]), fill=col + (255,))
    d.ellipse([195 * S, 40 * S, 405 * S, 260 * S], fill=dark + (255,))                       # hood back
    d.ellipse([225 * S, 85 * S, 375 * S, 250 * S], fill=tuple(int(c * 0.45) for c in col) + (255,))  # hood opening
    d.polygon(s([(195, 160), (300, 250), (405, 160), (450, 175), (300, 290), (150, 175)]), fill=light + (255,))
    d.rounded_rectangle([200 * S, 450 * S, 400 * S, 560 * S], radius=30 * S, outline=dark + (255,), width=6 * S)   # pocket
    d.line([(285 * S, 250 * S), (280 * S, 360 * S)], fill=dark + (255,), width=5 * S); d.line([(315 * S, 250 * S), (320 * S, 360 * S)], fill=dark + (255,), width=5 * S)
    d.rectangle([150 * S, 615 * S, 450 * S, 640 * S], fill=dark + (255,))
    im = im.resize((w, h), Image.LANCZOS)
    return im
for k, c in COLS.items(): hoodie(c).save(os.path.join(OUT, f"hoodie_{k}.png"))
print("placeholders ->", OUT)
