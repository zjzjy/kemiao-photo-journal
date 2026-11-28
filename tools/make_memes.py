"""Crop meme cats from user screenshots -> transparent stickers with white outline.

Sources are phone screenshots (600x1238): status bar at top, art band in the
middle, handwritten captions below (or beside) the art. We crop the art only,
key the paper white to alpha, add a white sticker outline, trim and export.
"""
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'assets' / 'memes_src'
OUT = ROOT / 'assets' / 'stamp' / 'memes'
OUT.mkdir(parents=True, exist_ok=True)

INK = (16, 14, 12)
KEY_HI, KEY_LO = 232.0, 96.0
OUTLINE_R = 7
MAX_SIDE = 340

# name -> crop box (left, top, right, bottom) in source pixels
CROPS = {
    'm1_hat':   (110, 396, 490, 676),
    'm3_crazy': (78, 340, 528, 828),
    'm4_tietie': (60, 486, 545, 742),
    'm5_tsu':   (95, 448, 500, 730),
    'm6_money': (52, 415, 548, 815),
}


def key_alpha(rgb):
    lum = rgb.convert('L')
    a = np.array(lum, dtype=np.float32)
    alpha = np.clip((KEY_HI - a) / (KEY_HI - KEY_LO) * 255.0, 0, 255)
    return Image.fromarray(alpha.astype(np.uint8), 'L')


def make(name, box):
    im = Image.open(SRC / f'{name}.png').convert('RGB').crop(box)
    alpha = key_alpha(im)
    art = Image.new('RGBA', im.size, INK + (0,))
    art.putalpha(alpha)

    grown = alpha.filter(ImageFilter.MaxFilter(OUTLINE_R * 2 + 1))
    outline = Image.new('RGBA', im.size, (255, 255, 255, 0))
    outline.putalpha(grown)

    sticker = Image.alpha_composite(outline, art)
    bbox = sticker.getbbox()
    sticker = sticker.crop(bbox)

    s = min(1.0, MAX_SIDE / max(sticker.size))
    if s < 1.0:
        sticker = sticker.resize((round(sticker.width * s), round(sticker.height * s)), Image.LANCZOS)

    png = OUT / f'{name}.png'
    sticker.save(png)
    webp = OUT / f'{name}.webp'
    sticker.save(webp, 'WEBP', quality=82, method=6)
    print(f'{name}: {sticker.size}  png {png.stat().st_size // 1024}KB  webp {webp.stat().st_size // 1024}KB')
    return sticker


def preview(stickers):
    pad, cell = 18, 200
    cream = Image.new('RGB', (pad + len(stickers) * (cell + pad), cell * 2 + pad * 3), (247, 245, 239))
    dark = Image.new('RGB', (cream.width, cell), (24, 24, 26))
    cream.paste(dark, (0, cell + pad * 2))
    for i, (name, st) in enumerate(stickers.items()):
        t = st.copy()
        t.thumbnail((cell, cell), Image.LANCZOS)
        x = pad + i * (cell + pad)
        cream.paste(t, (x + (cell - t.width) // 2, pad + (cell - t.height) // 2), t)
        cream.paste(t, (x + (cell - t.width) // 2, pad * 2 + cell + (cell - t.height) // 2), t)
    cream.save(ROOT / 'assets' / 'stamp' / 'memes_preview.png')
    print('preview saved')


if __name__ == '__main__':
    stickers = {name: make(name, box) for name, box in CROPS.items()}
    preview(stickers)
