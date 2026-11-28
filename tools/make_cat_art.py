"""Draw the Kemiao cat (black blob + top hat + ring eyes) -> assets/stamp/cat_art.png."""
import math
from PIL import Image, ImageDraw, ImageFilter

OUT = 720
S = OUT * 3
K = S / 720.0
CREAM = (244, 237, 220, 255)
INK = (18, 15, 13, 255)


def box(cx, cy, rx, ry):
    return [(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K]


def wobble_poly(cx, cy, r, width_px, seed_phase, jitter=0.006, seg=160):
    pts = []
    for i in range(seg + 1):
        a = i / seg * 2 * math.pi
        rr = r * K * (1 + jitter * math.sin(3 * a + seed_phase) + 0.5 * jitter * math.sin(7 * a + 2 * seed_phase))
        pts.append((cx * K + rr * math.cos(a), cy * K + rr * math.sin(a)))
    return pts


def wobble_ring(cx, cy, r_mid, width, phase):
    band = Image.new("L", (S, S), 0)
    db = ImageDraw.Draw(band)
    db.polygon(wobble_poly(cx, cy, r_mid + width / 2, width, phase), fill=255)
    db.polygon(wobble_poly(cx, cy, r_mid - width / 2, width, phase), fill=0)
    band = band.filter(ImageFilter.GaussianBlur(0.8 * K)).point(lambda v: 255 if v > 120 else 0)
    return band

# --- body silhouette: smooth envelope of three ellipses ---
mask = Image.new("L", (S, S), 0)
dm = ImageDraw.Draw(mask)
for cx, cy, rx, ry in ((360, 560, 292, 150), (360, 452, 256, 206), (360, 322, 218, 208)):
    dm.ellipse(box(cx, cy, rx, ry), fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(7 * K)).point(lambda v: 255 if v > 128 else 0)

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
img.paste(Image.new("RGBA", (S, S), INK), (0, 0), mask)
d = ImageDraw.Draw(img)

# --- ears: bowed small triangles poking above the blob, behind the hat brim ---
def bez(p0, p1, p2, n=16):
    out = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * p1[1] + t * t * p2[1]
        out.append((x * K, y * K))
    return out

for mir in (1, -1):
    def mx(p):
        return (360 + mir * (p[0] - 360), p[1])

    edge_out = bez(mx((176, 192)), mx((142, 118)), mx((198, 62)))
    edge_in = bez(mx((198, 62)), mx((242, 96)), mx((302, 128)))
    d.polygon(edge_out + edge_in[1:], fill=INK)

# --- top hat, tilted slightly ---
hat = Image.new("RGBA", (S, S), (0, 0, 0, 0))
dh = ImageDraw.Draw(hat)
dh.rounded_rectangle([298 * K, 36 * K, 472 * K, 174 * K], radius=24 * K, fill=INK)
dh.rounded_rectangle([282 * K, 148 * K, 480 * K, 180 * K], radius=15 * K, fill=CREAM)
dh.rounded_rectangle([266 * K, 174 * K, 502 * K, 214 * K], radius=19 * K, fill=INK)
hat = hat.rotate(-6, resample=Image.BICUBIC, center=(380 * K, 122 * K))
img.alpha_composite(hat)

# --- ring eyes: hand-wobbled annulus, tilted a touch ---
for cx, cy, rot, phase in ((266, 352, -6, 0.7), (454, 352, 5, 2.4)):
    band = wobble_ring(cx, cy, 78, 22, phase)
    eye = Image.new("RGBA", (S, S), (255, 253, 246, 255))
    eye.putalpha(band)
    eye = eye.rotate(rot, resample=Image.BICUBIC, center=(cx * K, cy * K))
    img.alpha_composite(eye)
    d.ellipse([(cx - 34) * K, (cy + 30) * K, (cx - 16) * K, (cy + 48) * K], fill=(255, 253, 246, 255))

img = img.resize((OUT, OUT), Image.LANCZOS)
img.save("assets/stamp/cat_art.png")
print("cat_art.png", img.size)
