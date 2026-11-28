"""Gold-ring seal with a cropped meme cat head (no text) -> assets/stamp/kemiao_seal_meme.png."""
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
S = 2048
K = S / 512
CEN = (S // 2, S // 2)
CREAM = (250, 247, 239, 255)
GOLD_D = (146, 108, 42, 255)
GOLD = (198, 152, 66, 255)
GOLD_L = (240, 208, 132, 255)
GOLD_PALE = (250, 239, 205, 255)
INK = (16, 14, 12)

HEAD_CROP = (186, 430, 392, 700)   # m6 source pixels: head only, side captions excluded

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


disc = []
for i in range(361):
    a = i / 360 * 2 * math.pi
    r = (234 * K) + rnd.gauss(0, 0.35 * K)
    disc.append((CEN[0] + r * math.cos(a), CEN[1] + r * math.sin(a)))
d.polygon(disc, fill=CREAM)

# meme cat head keyed to black-on-transparent; stray caption strokes are dropped
# by keeping only the largest connected dark blob (the cat itself)
from collections import deque

src = Image.open(ROOT / 'assets' / 'memes_src' / 'm6_money.png').convert('RGB').crop(HEAD_CROP)
lum = np.array(src.convert('L'), dtype=np.float32)
alpha = np.clip((232.0 - lum) / (232.0 - 96.0) * 255.0, 0, 255).astype(np.uint8)

mask = alpha > 60
h, w = mask.shape
seen = np.zeros_like(mask, dtype=bool)
best = None
for sy in range(0, h, 3):
    for sx in range(0, w, 3):
        if mask[sy, sx] and not seen[sy, sx]:
            q = deque([(sy, sx)])
            seen[sy, sx] = True
            comp = []
            while q:
                y, x = q.popleft()
                comp.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if best is None or len(comp) > len(best):
                best = comp
keep = np.zeros_like(mask)
for y, x in best:
    keep[y, x] = True
alpha[~keep] = 0

art = Image.new('RGBA', src.size, INK + (0,))
art.putalpha(Image.fromarray(alpha, 'L'))

max_w, max_h = int(312 * K), int(290 * K)
s = min(max_w / art.width, max_h / art.height)
art = art.resize((round(art.width * s), round(art.height * s)), Image.LANCZOS)
img.alpha_composite(art, (CEN[0] - art.width // 2, int(266 * K) - art.height // 2))

ring(225.0, 17, GOLD_D, 0.7)
ring(223.8, 12, GOLD, 0.62)
ring(222.9, 4.6, GOLD_L, 0.5)
ring(200.0, 2.6, GOLD_D, 0.45)

for a0 in (196, 214, 262):
    pts = []
    for i in range(13):
        a = math.radians(a0 + i * 0.9)
        pts.append((CEN[0] + 224.5 * K * math.cos(a), CEN[1] + 224.5 * K * math.sin(a)))
    d.line(pts, fill=GOLD_PALE, width=int(2.2 * K))

for _ in range(40):
    ang = rnd.uniform(0, 2 * math.pi)
    r = rnd.uniform(210 * K, 238 * K)
    px, py = CEN[0] + r * math.cos(ang), CEN[1] + r * math.sin(ang)
    rx = rnd.uniform(0.7, 1.9) * K
    d.ellipse([px - rx, py - rx * rnd.uniform(0.5, 1), px + rx, py + rx * rnd.uniform(0.5, 1)], fill=CREAM)

out = ROOT / 'assets' / 'stamp' / 'kemiao_seal_meme.png'
img.resize((512, 512), Image.LANCZOS).save(out)

# preview: seal + a photo with the seal at FRAC like the page
prev = Image.new('RGB', (1080, 560), (247, 245, 239))
seal = Image.open(out).resize((512, 512), Image.LANCZOS)
prev.paste(seal, (24, 24), seal)
photo = Image.open(ROOT / 'assets' / '实拍' / '6311e6ed2b0ec6eda6729d55c7f59f87.jpg').convert('RGB')
photo.thumbnail((500, 512), Image.LANCZOS)
r = 0.20
st = photo.copy()
stamp = seal.resize((int(st.width * r), int(st.width * r)), Image.LANCZOS).rotate(-8, expand=True, resample=Image.BICUBIC)
m = int(st.width * 0.035)
st.paste(stamp, (st.width - stamp.width - m, st.height - stamp.height - m), stamp)
prev.paste(st, (560, 24 + (512 - st.height) // 2))
prev.save(ROOT / 'build_assets' / 'webui' / 'shots' / 'seal_meme_preview.png')
print('seal ok', out.stat().st_size // 1024, 'KB')
