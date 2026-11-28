"""Render README feature cards -> docs/img/feat_*.png.

Each card is a 1120x720 illustration in the same cream/ink/gold language as
docs/img/banner.svg: dot grid, hairline frame, Georgia numerals, and the real
firmware cat sprites decoded straight out of kemiao_journal/sprites.h (RGB565,
0xF81F chroma key). No hand-drawn cat anywhere.
"""
import base64
import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/img"
SPRITES_H = ROOT / "kemiao_journal/sprites.h"
PAGE_HTML = ROOT / "tools/kemiao_stamp.html"
FONTS = Path("C:/Windows/Fonts")

INK = (31, 27, 22)
MUTED = (141, 135, 124)
SOFT = (180, 172, 158)
LINE = (228, 223, 212)
GOLD = (184, 137, 46)
BG = (250, 247, 239)
WHITE = (255, 255, 255)
SHADOW = (234, 226, 209)
DOT = (233, 225, 207)

W, H = 1120, 720


def yahei(sz):
    return ImageFont.truetype(str(FONTS / "msyh.ttc"), sz)


def yahei_b(sz):
    return ImageFont.truetype(str(FONTS / "msyhbd.ttc"), sz)


def georgia(sz):
    return ImageFont.truetype(str(FONTS / "georgia.ttf"), sz)


def georgia_b(sz):
    return ImageFont.truetype(str(FONTS / "georgiab.ttf"), sz)


def load_sprite(name):
    src = SPRITES_H.read_text(encoding="utf-8")
    m = re.search(
        rf"static const uint16_t {name}\[\d+\] PROGMEM = \{{(.*?)\}};", src, re.S
    )
    vals = [int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{4})", m.group(1))]
    assert len(vals) == 96 * 96, name
    img = Image.new("RGBA", (96, 96))
    px = img.load()
    for i, v in enumerate(vals):
        if v == 0xF81F:
            px[i % 96, i // 96] = (0, 0, 0, 0)
            continue
        r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
        px[i % 96, i // 96] = (r * 255 // 31, g * 255 // 63, b * 255 // 31, 255)
    return img


def sprite(name, scale):
    im = load_sprite(name)
    s = round(96 * scale)
    return im.resize((s, s), Image.LANCZOS)


def load_seal():
    m = re.search(r"SEAL_SRC = 'data:image/png;base64,([A-Za-z0-9+/=]+)'",
                  PAGE_HTML.read_text(encoding="utf-8"))
    im = Image.open(io.BytesIO(base64.b64decode(m.group(1))))
    return im.convert("RGBA")


def seal(im, size, xy):
    s = load_seal().resize((size, size), Image.LANCZOS)
    im.paste(s, xy, s)


def vgrad(w, h, c0, c1):
    col = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        col.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(c0, c1)))
    return col.resize((w, h))


def canvas(no, label):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for y in range(18, H, 36):
        for x in range(18, W, 36):
            d.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], fill=DOT)
    d.rectangle([13, 13, W - 14, H - 14], outline=LINE, width=2)
    d.text((46, 36), no, font=georgia_b(26), fill=GOLD)
    d.text((96, 43), label, font=georgia(15), fill=MUTED)
    return im


def tracked(d, xy, s, fnt, fill, track=0, center=False):
    widths = [d.textlength(ch, font=fnt) for ch in s]
    total = sum(widths) + track * (len(s) - 1)
    x = xy[0] - total / 2 if center else xy[0]
    for ch, w in zip(s, widths):
        d.text((x, xy[1]), ch, font=fnt, fill=fill, anchor="ls")
        x += w + track


def paste_rot(im, layer, angle, center):
    r = layer.rotate(angle, expand=True, resample=Image.BICUBIC)
    im.paste(r, (round(center[0] - r.width / 2), round(center[1] - r.height / 2)), r)


def photo_block(w, h):
    im = vgrad(w, h, (240, 233, 219), (226, 215, 195))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(216, 206, 186))
    return im


def card_board():
    im = canvas("01", "ON THE DESK")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([406, 84, 726, 656], radius=32, fill=SHADOW)
    d.rounded_rectangle([400, 76, 720, 648], radius=32, fill=(36, 31, 26))
    d.rounded_rectangle([416, 92, 704, 632], radius=18, fill=BG)

    d.text((436, 124), "14:02", font=georgia(27), fill=INK, anchor="ls")
    d.text((684, 124), "78%", font=yahei(24), fill=INK, anchor="rs")

    cat = sprite("spr_idle", 2.0)
    im.paste(cat, (560 - cat.width // 2, 146), cat)

    d.text((560, 386), "今日 2 张", font=yahei_b(37), fill=INK, anchor="ms")
    d.text((560, 434), "累计 11 · 连续 3 天", font=yahei(25), fill=MUTED, anchor="ms")

    d.rounded_rectangle([452, 466, 668, 482], radius=8, outline=LINE, width=2)
    d.rounded_rectangle([454, 468, 454 + 89, 480], radius=6, fill=GOLD)
    d.text((560, 512), "距解锁 50", font=yahei(21), fill=MUTED, anchor="ms")

    d.text((560, 566), "10.0.0.23", font=georgia(22), fill=GOLD, anchor="ms")
    tracked(d, (560, 610), "克喵手账", yahei(16), MUTED, track=6, center=True)
    return im


def card_stamp():
    im = canvas("02", "SHARE & STAMP")
    d = ImageDraw.Draw(im)

    d.rounded_rectangle([118, 106, 398, 666], radius=36, fill=SHADOW)
    d.rounded_rectangle([110, 96, 390, 656], radius=36, fill=WHITE, outline=LINE, width=3)
    d.rounded_rectangle([126, 112, 374, 640], radius=22, fill=BG)

    tracked(d, (150, 172), "克喵日记", yahei_b(23), INK, track=7)

    ph = photo_block(204, 262)
    im.paste(ph, (148, 194))
    cat = sprite("spr_blink", 0.78)
    rot = cat.rotate(-8, expand=True, resample=Image.BICUBIC)
    im.paste(rot, (152, 194 + 262 - rot.height + 14), rot)

    d.rectangle([148, 492, 352, 544], fill=INK)
    tracked(d, (250, 526), "传一张照片", yahei(21), BG, track=6, center=True)
    d.rectangle([148, 554, 352, 606], outline=SOFT, width=2)
    tracked(d, (250, 588), "克喵的留影", yahei(21), INK, track=6, center=True)
    d.text((250, 628), "板子在线 · 累计 11", font=yahei(15), fill=MUTED, anchor="ms")

    # stamped polaroid, tilted
    pw, phh = 360, 480
    lay = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle([0, 0, pw - 1, phh - 1], fill=WHITE, outline=LINE)
    photo = photo_block(308, 356).convert("RGBA")
    lay.paste(photo, (26, 26))
    seal(lay, 118, (26 + 308 - 118 - 14, 26 + 356 - 118 - 32))
    ld.text((26 + 308 - 12, 26 + 356 - 12), "No.12", font=georgia(26), fill=INK, anchor="rs")
    paste_rot(im, lay, -6, (790, 366))

    return im


def polaroid(pw, phh, angle, center, im, photo_fn=None):
    lay = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rectangle([0, 0, pw - 1, phh - 1], fill=WHITE, outline=LINE)
    if photo_fn:
        photo_fn(lay, ld)
    paste_rot(im, lay, angle, center)


def card_wash():
    im = canvas("03", "DEVELOP")
    d = ImageDraw.Draw(im)

    def washing(lay, ld):
        px, py, pw, ph = 26, 26, 268, 280
        photo = photo_block(pw, ph).convert("RGBA")
        lay.paste(photo.crop((0, 0, pw, 96)), (px, py))
        ld.rectangle([px, py + 96, px + pw - 1, py + ph - 1], fill=(244, 238, 223))
        ld.rectangle([0, 0, 319, 379], outline=LINE)
        ld.rectangle([px, py, px + pw - 1, py + ph - 1], outline=LINE)
        ld.rectangle([px, py + 88, px + pw - 1, py + 93], fill=(239, 232, 214))
        ld.rectangle([px, py + 94, px + pw - 1, py + 96], fill=INK)
        ld.text((160, 338), "正在冲洗…", font=yahei(22), fill=MUTED, anchor="ms")

    def washed(lay, ld):
        px, py, pw, ph = 26, 26, 268, 280
        photo = photo_block(pw, ph).convert("RGBA")
        lay.paste(photo, (px, py))
        ld.rectangle([px, py, px + pw - 1, py + ph - 1], outline=(216, 206, 186))
        cx, cy = px + pw // 2, py + ph // 2
        for k in range(8):
            import math
            ang = k * 0.7854 + 0.35
            r = 108 + 10 * (k % 3)
            x = cx + round(math.cos(ang) * r)
            y = cy + round(math.sin(ang) * r * 0.8)
            if px + 10 < x < px + pw - 10 and py + 10 < y < py + ph - 10:
                ld.ellipse([x - 3, y - 3, x + 3, y + 3], fill=INK)
        ld.text((160, 338), "洗好啦！", font=yahei_b(22), fill=INK, anchor="ms")

    polaroid(320, 380, -4, (330, 350), im, washing)
    polaroid(320, 380, 3, (790, 350), im, washed)

    ax0, ax1, ay = 528, 592, 350
    d.line([ax0, ay, ax1 - 10, ay], fill=GOLD, width=4)
    d.polygon([(ax1, ay), (ax1 - 16, ay - 9), (ax1 - 16, ay + 9)], fill=GOLD)
    return im


def card_stats():
    im = canvas("04", "MEMORY")
    d = ImageDraw.Draw(im)

    d.text((110, 178), "累计 11 张", font=yahei_b(44), fill=INK, anchor="ls")
    d.text((110, 236), "连续 3 天 · 最长 9 天", font=yahei(26), fill=MUTED, anchor="ls")

    active = [1, 0, 1, 1, 0, 0, 1]
    x0 = 124
    for i, on in enumerate(active):
        cx = x0 + i * 54
        if on:
            d.ellipse([cx - 13, 287, cx + 13, 313], fill=INK)
        else:
            d.ellipse([cx - 13, 287, cx + 13, 313], outline=LINE, width=3)
    d.ellipse([x0 + 6 * 54 - 18, 282, x0 + 6 * 54 + 18, 318], outline=INK, width=3)
    d.text((110, 352), "近 7 天 · 共 9 张 · 4 天", font=yahei(20), fill=MUTED, anchor="ls")

    d.rounded_rectangle([560, 120, 1010, 600], radius=6, fill=WHITE, outline=LINE, width=2)
    d.text((584, 160), "近 30 天 · 共 27 张", font=yahei(22), fill=MUTED, anchor="ls")

    heights = [3, 6, 2, 7, 4, 0, 0, 5, 8, 3, 6, 9, 4, 7, 2, 5, 8, 4, 0, 6,
               9, 8, 5, 7, 10, 6, 4, 7, 9, 11]
    base_y, max_h, bw = 560, 300, 9
    step = (402 - bw) / 29
    for i, v in enumerate(heights):
        x = 584 + i * step
        if v:
            bh = max(6, v * max_h // 11)
            col = INK if i == len(heights) - 1 else GOLD
            d.rectangle([x, base_y - bh, x + bw, base_y], fill=col)
        else:
            d.rectangle([x, base_y - 2, x + bw, base_y], fill=LINE)
    d.line([584, base_y, 986, base_y], fill=LINE, width=2)
    return im


def card_gallery():
    im = canvas("05", "THE WALL")
    d = ImageDraw.Draw(im)
    cat = sprite("spr_idle", 0.62)
    rot = cat.rotate(-8, expand=True, resample=Image.BICUBIC)

    entries = [
        ("No.10", "10月3日"), ("No.11", "10月4日"), ("No.12", "11月2日"),
        ("No.13", "11月9日"), ("No.14", "11月16日"), ("No.15", "11月28日"),
    ]
    centers = [(205, 220), (560, 220), (915, 220), (205, 520), (560, 520), (915, 520)]
    for (no, date), (cx, cy) in zip(entries, centers):
        pw, phh = 240, 290
        lay = Image.new("RGBA", (pw, phh), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        hl = no == "No.12"
        ld.rectangle([0, 0, pw - 1, phh - 1], fill=WHITE,
                     outline=GOLD if hl else LINE, width=2)
        photo = photo_block(204, 210).convert("RGBA")
        lay.paste(photo, (18, 16))
        ld.rectangle([18, 16, 18 + 203, 16 + 209], outline=(216, 206, 186))
        seal(lay, 42, (18 + 204 - 42 - 8, 16 + 210 - 42 - 10))
        ld.text((18, 258), no, font=georgia(20), fill=GOLD, anchor="ls")
        ld.text((222, 258), date, font=yahei(14), fill=MUTED, anchor="rs")
        if hl:
            lay.alpha_composite(rot, (22, 16 + 210 - rot.height + 8))
        paste_rot(im, lay, 0, (cx, cy))
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = {
        "feat_board": card_board,
        "feat_stamp": card_stamp,
        "feat_wash": card_wash,
        "feat_stats": card_stats,
        "feat_gallery": card_gallery,
    }
    for name, fn in cards.items():
        path = OUT / f"{name}.png"
        fn().save(path, optimize=True)
        print(f"{path.name} {path.stat().st_size // 1024}KB")


if __name__ == "__main__":
    main()
