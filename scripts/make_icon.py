"""Draws this app's icon with Pillow (dev-only: pip install pillow). Run: python scripts/make_icon.py"""
import math  # noqa: F401
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = 1024


def base(top, bottom):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,))
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([52, 66, S - 36, S - 26], radius=210, fill=(0, 0, 0, 120))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(20)))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([44, 44, S - 44, S - 44], radius=210, fill=255)
    img.paste(grad, (0, 0), mask)
    return img


def save(img, svg, pkg):
    a = ROOT / "assets"
    a.mkdir(exist_ok=True)
    img.save(a / "icon-1024.png")
    img.resize((512, 512), Image.LANCZOS).save(a / "icon.png")
    img.save(a / "icon.icns")
    img.save(a / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    (a / "icon.svg").write_text(svg)
    static = ROOT / pkg / "static" / "assets"
    static.mkdir(parents=True, exist_ok=True)
    shutil.copy(a / "icon.png", static / "icon.png")

img = base((40, 44, 52), (12, 14, 20))
d = ImageDraw.Draw(img)
# shield
d.polygon([(512, 150), (800, 250), (780, 560), (512, 880), (244, 560), (224, 250)], fill=(198, 160, 82, 255))
d.polygon([(512, 205), (750, 290), (733, 545), (512, 815), (291, 545), (274, 290)], fill=(30, 34, 44, 255))
# gavel
d.rounded_rectangle([360, 330, 600, 430], radius=26, fill=(230, 214, 176, 255), )
d.line([(480, 400), (640, 640)], fill=(230, 214, 176, 255), width=46)
d.rounded_rectangle([370, 650, 650, 700], radius=18, fill=(230, 214, 176, 255))
# watchful eye dot / alert
d.ellipse([640, 300, 740, 400], fill=(232, 72, 72, 255))
svg = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1024 1024'><defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#282c34'/><stop offset='1' stop-color='#0c0e14'/></linearGradient></defs>
<rect x='44' y='44' width='936' height='936' rx='210' fill='url(#g)'/><polygon points='512,150 800,250 780,560 512,880 244,560 224,250' fill='#c6a052'/><polygon points='512,205 750,290 733,545 512,815 291,545 274,290' fill='#1e222c'/>
<rect x='360' y='330' width='240' height='100' rx='26' fill='#e6d6b0'/><line x1='480' y1='400' x2='640' y2='640' stroke='#e6d6b0' stroke-width='46'/><rect x='370' y='650' width='280' height='50' rx='18' fill='#e6d6b0'/><circle cx='690' cy='350' r='50' fill='#e84848'/></svg>"""

save(img, svg, "docketsentinel")
print("icons written to", ROOT / "assets")
