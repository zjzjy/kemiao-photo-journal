"""Crop raw mock screenshots into phone-column deliverables (kemiao_min_*)."""
from PIL import Image

SHOTS = "build_assets/webui/shots"
IW = 732  # CSS innerWidth used for scale
X0, X1 = 104, 614  # wrap column + margin (CSS px)

JOBS = [
    ("raw_min6.png", "kemiao_min_hero.png", 0, 640),
    ("raw_min6.png", "kemiao_min_full.png", 0, None),
    ("flow_prev_min4.png", "kemiao_min_flow.png", 165, 640),
    ("flow_done_min4.png", "kemiao_min_done.png", 110, 665),
    ("modal_min2.png", "kemiao_min_modal.png", 42, 632, 152, 565),
]

for job in JOBS:
    src, dst, y0, y1 = job[:4]
    mx0, mx1 = (job[4], job[5]) if len(job) > 4 else (X0, X1)
    im = Image.open(f"{SHOTS}/{src}")
    s = im.width / IW
    box = (round(mx0 * s), round(y0 * s), round(mx1 * s),
           im.height if y1 is None else round(y1 * s))
    crop = im.crop(box)
    crop.save(f"{SHOTS}/{dst}")
    print(dst, im.size, "->", crop.size)
