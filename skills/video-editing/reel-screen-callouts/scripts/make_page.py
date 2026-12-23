"""Draw a tall PLACEHOLDER web page (fictional) for the demo plan: assets/demo/page.png in this skill's folder.
Usage: python scripts/make_page.py [OUT.png]
Replace it with a real full-page screenshot or a screen recording of your own site in real use."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
W, H = 1200, 3600
FONT = {"seguibl.ttf": ["seguibl.ttf", "ariblk.ttf", "Arial Black.ttf", "DejaVuSans-Bold.ttf"],
        "segoeui.ttf": ["segoeui.ttf", "arial.ttf", "Arial.ttf", "DejaVuSans.ttf"],
        "georgiab.ttf": ["georgiab.ttf", "Georgia Bold.ttf", "DejaVuSerif-Bold.ttf"],
        "georgiaz.ttf": ["georgiaz.ttf", "Georgia Bold Italic.ttf", "DejaVuSerif-BoldItalic.ttf", "georgiai.ttf"]}
F = lambda n, s: ImageFont.truetype(fx.find_font(FONT[n], "serif" if "georgia" in n else "bold"), s)
im = Image.new("RGB", (W, H), (246, 244, 238)); d = ImageDraw.Draw(im)
d.rectangle([0, 0, W, 90], fill=(20, 26, 22)); d.text((40, 24), "STYLE LIBRARY", font=F("seguibl.ttf", 36), fill=(230, 240, 232))
for i, t in enumerate(["Styles", "Skills", "Notes"]): d.text((W - 420 + i * 130, 32), t, font=F("segoeui.ttf", 28), fill=(190, 205, 195))
d.text((60, 170), "Pick a look.", font=F("georgiab.ttf", 110), fill=(20, 26, 22))
d.text((60, 300), "Copy the instruction.", font=F("georgiaz.ttf", 110), fill=(46, 140, 88))
d.text((60, 460), "Placeholder page drawn for a demo render.", font=F("segoeui.ttf", 34), fill=(90, 96, 92))
cols = [(228, 28, 38), (255, 214, 10), (238, 84, 28), (46, 140, 88), (70, 90, 200), (30, 30, 30)]
names = ["Kinetic", "Story", "Product", "Travel", "Manifesto", "Explainer"]
y = 600
for r in range(3):
    for c in range(2):
        k = r * 2 + c; x0 = 60 + c * 560; y0 = y + r * 900
        d.rounded_rectangle([x0, y0, x0 + 520, y0 + 840], 28, fill=(255, 255, 255), outline=(220, 220, 214), width=3)
        d.rounded_rectangle([x0 + 24, y0 + 24, x0 + 496, y0 + 560], 20, fill=cols[k])
        d.text((x0 + 40, y0 + 590), names[k], font=F("seguibl.ttf", 54), fill=(20, 26, 22))
        for j in range(3): d.rounded_rectangle([x0 + 40, y0 + 680 + j * 44, x0 + 480 - j * 90, y0 + 700 + j * 44], 8, fill=(226, 226, 220))
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(fx.SKILL_ROOT, "assets", "demo", "page.png")
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); im.save(out); print("wrote", out, im.size)
