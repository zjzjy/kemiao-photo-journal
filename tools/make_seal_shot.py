"""Render a high-res close-up of the stamped photo corner (seal No.11 + pill)."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

PHOTO = "build_assets/webui/night_portrait.jpg"
SEAL = "assets/stamp/kemiao_seal.png"
FONT = "build_assets/fonts/ZCOOLKuaiLe-Regular.ttf"
OUT = "build_assets/webui/shots/seal_macro.png"

FRAC, MARGIN, GAP, DEG, ALPHA = 0.20, 0.035, 0.015, -8, 0.96
CREAM, INK = (250, 247, 239), (31, 27, 22)

img = Image.open(PHOTO).convert("RGB")
W, H = 3072, 4096
img = img.resize((W, H), Image.LANCZOS)
img = img.filter(ImageFilter.UnsharpMask(radius=2.2, percent=80, threshold=2))

short = min(W, H)
m = round(short * MARGIN)
s = round(short * FRAC)
gap = round(short * GAP)
px = round(short * 0.040)

overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(overlay)

label = "No.11"
font = ImageFont.truetype(FONT, px)
cx = W - m - s // 2
tw = d.textlength(label, font=font)
pw = max(tw + px * 0.95, s * 0.55)
ph = px * 1.55
py = H - m - ph
a = int(255 * ALPHA)
d.rounded_rectangle([cx - pw / 2, py, cx + pw / 2, py + ph], radius=ph / 2,
                    fill=CREAM + (a,), outline=INK + (a,), width=max(3, round(s * 0.012)))
d.text((cx, py + ph / 2 + px * 0.03), label, font=font, fill=INK + (a,), anchor="mm")

seal = Image.open(SEAL).convert("RGBA").resize((s, s), Image.LANCZOS)
seal = seal.rotate(DEG, expand=True, resample=Image.BICUBIC)
sa = seal.getchannel("A").point(lambda v: int(v * ALPHA))
seal.putalpha(sa)
cy = py - gap - s / 2
overlay.alpha_composite(seal, (round(cx - seal.width / 2), round(cy - seal.height / 2)))

img = Image.alpha_composite(img.convert("RGBA"), overlay)

crop = img.crop((1847, 1216, 3467, 4096))  # 1620x2880, seal at ~50% width
crop.convert("RGB").save(OUT, quality=92)
crop.convert("RGB").resize((540, 960), Image.LANCZOS).save("build_assets/webui/shots/seal_macro_small.jpg", quality=88)
print("ok", crop.size)
