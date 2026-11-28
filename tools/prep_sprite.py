#!/usr/bin/env python3
"""把参考图清理成 96x96 透明底精灵。
用法: python prep_sprite.py <in.png> <out.png> [--crop l,t,r,b]
"""
import sys
from PIL import Image, ImageDraw


def clean(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    w, h = im.size
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        try:
            ImageDraw.floodfill(im, corner, (0, 0, 0, 0), thresh=60)
        except Exception:
            pass
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    side = max(im.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
    inner = int(96 * 0.92)
    square = square.resize((inner, inner), Image.LANCZOS)
    out = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    out.paste(square, ((96 - inner) // 2, (96 - inner) // 2), square)
    return out


def main() -> None:
    args = sys.argv[1:]
    crop = None
    if "--crop" in args:
        i = args.index("--crop")
        crop = tuple(int(v) for v in args[i + 1].split(","))
        del args[i:i + 2]
    if len(args) != 2:
        print("usage: prep_sprite.py <in> <out> [--crop l,t,r,b]")
        sys.exit(2)
    im = Image.open(args[0]).convert("RGBA")
    if crop:
        im = im.crop(crop)
    clean(im).save(args[1])
    print(f"saved {args[1]}")


if __name__ == "__main__":
    main()