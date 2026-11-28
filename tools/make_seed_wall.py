"""Seed thumbnails (already-stamped wall) -> build_assets/webui/seed_wall.json.

Uses only the user's real photos: the two new demo shots (pink flower,
lovebird) on top, then the market cat and the night kayak scene.
Matches the page's canvas stamp: seal 14% of short side at alpha 0.90,
No.N as small ink type with a cream outline (no pill).
"""
import base64
import io
import json
from PIL import Image, ImageDraw, ImageFont

CREAM = (250, 247, 239, 255)
INK = (26, 24, 21, 255)
FONT = "C:/Windows/Fonts/arial.ttf"
SEAL = Image.open("assets/stamp/kemiao_seal_meme.png")

seed = [
    ("assets/实拍/微信图片_20261128222513_306_22.jpg", 11, "2026-11-28"),
    ("assets/实拍/微信图片_20261128222512_305_22.jpg", 10, "2026-11-28"),
    ("assets/实拍/微信图片_20261128220732_304_22.jpg", 9, "2026-11-27"),
    ("assets/实拍/6311e6ed2b0ec6eda6729d55c7f59f87.jpg", 8, "2026-11-26"),
]

out = []
for path, no, day in seed:
    im = Image.open(path).convert("RGB")
    im.thumbnail((480, 480))
    w, h = im.size
    short = min(w, h)
    m = round(short * 0.035)
    s = round(short * 0.14)
    gap = round(short * 0.012)
    px = round(short * 0.024)
    cx = w - m - s // 2

    font = ImageFont.truetype(FONT, px)
    label = f"No.{no}"
    ImageDraw.Draw(im).text((w - m, h - m), label, font=font, fill=INK, anchor="rs",
                            stroke_width=max(1, round(px * 0.22)), stroke_fill=CREAM)
    ty = h - m - px
    cy = ty - gap - s // 2

    sm = SEAL.resize((s, s), Image.LANCZOS).rotate(-8, expand=True, resample=Image.BICUBIC)
    a = sm.getchannel("A").point(lambda v: int(v * 0.90))
    sm.putalpha(a)
    im.paste(sm, (cx - sm.width // 2, cy - sm.height // 2), sm)

    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    out.append({"n": no, "d": day, "src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
    print(path.split("/")[-1], im.size, len(buf.getvalue()) // 1024, "KB")

open("build_assets/webui/seed_wall.json", "w", encoding="utf-8").write(json.dumps(out))
print("seed_wall.json", sum(len(o["src"]) for o in out) // 1024, "KB")
