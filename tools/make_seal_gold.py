"""Gold-ring seal (cat in cream disc, gilded band, no text) -> assets/stamp/kemiao_seal_gold.png."""
import math
import random
from PIL import Image, ImageDraw

S = 2048
K = S / 512
CEN = (S // 2, S // 2)
CREAM = (250, 247, 239, 255)
GOLD_D = (146, 108, 42, 255)
GOLD = (198, 152, 66, 255)
GOLD_L = (240, 208, 132, 255)
GOLD_PALE = (250, 239, 205, 255)

rnd = random.Random(11)
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)


def ring_pts(r, jitter, seg=720):
    p1, p2 = rnd.uniform(0, 2 * math.pi), rnd.uniform(0, 2 * math.pi)
    pts = []
    for i in range(seg + 1):
        a = i / seg * 2 * math.pi
        rr = r + jitter * math.sin(2 * a + p1) + jitter * 0.55 * math.sin(5 * a + p2)
        pts.append((CEN[0] + rr * math.cos(a), CEN[1] + rr * math.sin(a)))
    return pts


def ring(r_mid, width, color, jitter=0.5):
    pts = ring_pts(r_mid * K, jitter * K)
    d.line(pts, fill=color, width=max(1, int(width * K)), joint="curve")


# cream disc
disc = []
for i in range(361):
    a = i / 360 * 2 * math.pi
    r = (234 * K) + rnd.gauss(0, 0.35 * K)
    disc.append((CEN[0] + r * math.cos(a), CEN[1] + r * math.sin(a)))
d.polygon(disc, fill=CREAM)

# cat, slightly low and tilted
cat = Image.open("assets/stamp/cat_art.png").convert("RGBA")
cw = int(316 * K)
cat = cat.resize((cw, cw), Image.LANCZOS)
cat = cat.rotate(-4, expand=True, resample=Image.BICUBIC)
img.alpha_composite(cat, (CEN[0] - cat.width // 2, int(268 * K) - cat.height // 2))

# gilded band: shadow -> body -> bright core = embossed tube
ring(225.0, 17, GOLD_D, 0.7)
ring(223.8, 12, GOLD, 0.62)
ring(222.9, 4.6, GOLD_L, 0.5)
ring(200.0, 2.6, GOLD_D, 0.45)

# glints on the band (upper-left light)
for a0 in (196, 214, 262):
    pts = []
    for i in range(13):
        a = math.radians(a0 + i * 0.9)
        pts.append((CEN[0] + 224.5 * K * math.cos(a), CEN[1] + 224.5 * K * math.sin(a)))
    d.line(pts, fill=GOLD_PALE, width=int(2.2 * K))

# carved chips on the band
for _ in range(40):
    ang = rnd.uniform(0, 2 * math.pi)
    r = rnd.uniform(210 * K, 238 * K)
    px, py = CEN[0] + r * math.cos(ang), CEN[1] + r * math.sin(ang)
    rx = rnd.uniform(0.7, 1.9) * K
    d.ellipse([px - rx, py - rx * rnd.uniform(0.5, 1), px + rx, py + rx * rnd.uniform(0.5, 1)], fill=CREAM)

img.resize((512, 512), Image.LANCZOS).save("assets/stamp/kemiao_seal_gold.png")
print("seal ok")
