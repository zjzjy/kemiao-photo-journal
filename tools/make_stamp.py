"""Generate assets/stamp/kemiao_seal.png — hand-carved cute round seal."""
import math
import random
from PIL import Image, ImageDraw, ImageFont

S = 2048  # 4x supersample of 512
K = S / 512
CEN = (S // 2, S // 2)
RED = (176, 46, 38)
RED_SOFT = (146, 62, 54, 235)
CREAM = (250, 247, 239, 255)
FONT = "build_assets/fonts/ZCOOLKuaiLe-Regular.ttf"

rnd = random.Random(23)
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)


def wobbly_ring(r, width, jitter, seg=720):
    # smooth periodic wobble so the seam closes cleanly
    p1, p2, p3, p4 = (rnd.uniform(0, 2 * math.pi) for _ in range(4))

    def radius(a):
        return r + jitter * math.sin(2 * a + p1) + jitter * 0.55 * math.sin(5 * a + p2)

    pts = []
    for i in range(seg + 1):
        a = i / seg * 2 * math.pi
        jr = radius(a)
        pts.append((CEN[0] + jr * math.cos(a), CEN[1] + jr * math.sin(a)))
    for i in range(seg):
        a = (i / seg) * 2 * math.pi
        w = max(1, int(width * (1 + 0.08 * math.sin(3 * a + p3))))
        # ink load varies along the stroke
        alpha = max(150, min(255, int(240 + 12 * math.sin(4 * a + p4))))
        d.line([pts[i], pts[i + 1]], fill=RED + (alpha,), width=w)


# cream paper disc, barely irregular
disc = []
for i in range(361):
    a = i / 360 * 2 * math.pi
    r = 232 * K + rnd.gauss(0, 0.35 * K)
    disc.append((CEN[0] + r * math.cos(a), CEN[1] + r * math.sin(a)))
d.polygon(disc, fill=CREAM)

# hand-carved double ring
wobbly_ring(218 * K, int(10 * K), 0.55 * K)
wobbly_ring(202 * K, int(2.4 * K), 0.45 * K)

# whole kemiao, gently tilted, standing above the title
cat = Image.open("assets/sprites/idle.png").convert("RGBA")
cw = int(150 * K)
cat = cat.resize((cw, int(cat.height * cw / cat.width)), Image.LANCZOS)
cat = cat.rotate(-3, expand=True, resample=Image.BICUBIC)
img.alpha_composite(cat, (CEN[0] - cat.width // 2, int(292 * K) - cat.height))

# title with letter spacing
font = ImageFont.truetype(FONT, int(58 * K))
title = "克喵手账"
sp = int(7 * K)
widths = [d.textlength(ch, font=font) for ch in title]
x = CEN[0] - (sum(widths) + sp * (len(title) - 1)) / 2
y = int(344 * K)
for ch, w in zip(title, widths):
    d.text((x, y), ch, font=font, fill=RED, anchor="lm")
    x += w + sp

# little paw print
py = int(391 * K)
d.ellipse([CEN[0] - 7 * K, py - 4 * K, CEN[0] + 7 * K, py + 11 * K], fill=RED)
for dx, dy in ((-15, -9), (0, -16), (15, -9)):
    d.ellipse(
        [CEN[0] + (dx - 4.5) * K, py + (dy - 3.5) * K, CEN[0] + (dx + 4.5) * K, py + (dy + 3.5) * K],
        fill=RED,
    )

# latin subtitle
f2 = ImageFont.truetype(FONT, int(15 * K))
d.text((CEN[0], int(426 * K)), "KEMIAO JOURNAL", font=f2, fill=RED_SOFT, anchor="mm")

# worn ink speckles, mostly on the ring band
for _ in range(150):
    ang = rnd.uniform(0, 2 * math.pi)
    r = rnd.uniform(195 * K, 228 * K) if rnd.random() < 0.8 else rnd.uniform(60 * K, 195 * K)
    px = CEN[0] + r * math.cos(ang)
    pyx = CEN[1] + r * math.sin(ang)
    rad = rnd.uniform(0.4, 1.3) * K
    d.ellipse([px - rad, pyx - rad, px + rad, pyx + rad], fill=CREAM)

# carved chips punched out of the ring band only
chip = Image.new("L", (S, S), 0)
dc = ImageDraw.Draw(chip)
for _ in range(46):
    ang = rnd.uniform(0, 2 * math.pi)
    r = rnd.uniform(203 * K, 228 * K)
    px = CEN[0] + r * math.cos(ang)
    pyx = CEN[1] + r * math.sin(ang)
    rx = rnd.uniform(0.8, 2.2) * K
    ry = rx * rnd.uniform(0.5, 1.0)
    dc.ellipse([px - rx, pyx - ry, px + rx, pyx + ry], fill=255)
alpha = img.getchannel("A")
alpha = alpha.point(lambda v: 0 if v < 100 else 255)
alpha = Image.composite(Image.new("L", (S, S), 0), alpha, chip)
img.putalpha(alpha)

img.resize((512, 512), Image.LANCZOS).save("assets/stamp/kemiao_seal.png")
print("ok")
