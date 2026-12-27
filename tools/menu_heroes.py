"""Backgrounds of the hero, shop and results screens in the look of the settings screen.

    python tools/menu_heroes.py GAME/Data/Game/fro/fro03.scw

Frames, buttons and colours come from localization/menu/globscen/txfg-2/comonopt.png.  The portraits
are cut out of the original pictures and stay as they are.  Writes localization/menu/fro03/.
Needs Pillow, numpy and opencv-python.  Coordinates are those of a 1280x720 screen.
"""
import pathlib
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from menu_sprites import restyle  # noqa: E402
from rotk import texture  # noqa: E402
from rotk.build import set_name  # noqa: E402
from rotk.scw import Scw  # noqa: E402

MENU = ROOT / "localization/menu"
W, H = 2048, 1024
# rough outlines of the portraits: size of the drawing, points
OUTLINES = {
    "aragback": (690, 690, "20,310 60,180 90,125 130,118 165,150 175,230 160,290 195,380 215,480 235,560 0,560 0,360"),
    "frodback": (690, 690, "30,290 33,180 60,130 110,118 157,160 167,230 145,310 180,370 190,470 200,600 0,600 0,380"),
    "samback": (690, 690, "45,210 48,150 90,118 140,118 165,170 165,260 145,300 195,350 215,440 225,590 0,590 10,400 40,320"),
    "fellback": (520, 710, "0,170 20,110 45,105 62,130 62,200 85,180 105,195 110,240 185,155 190,165 110,270 130,300 135,380 150,480 150,590 0,600"),
    "gandback": (520, 710, "0,330 30,230 60,150 95,126 118,170 122,300 118,400 165,395 190,355 185,295 215,287 217,330 200,390 190,470 175,520 120,545 0,540"),
    "gimlback": (520, 710, "30,210 40,145 80,123 114,145 120,200 110,260 140,300 165,390 175,500 150,560 0,570 0,400 25,330"),
    "legoback": (520, 710, "35,180 42,130 80,110 112,140 118,230 105,290 95,330 150,370 175,450 180,560 0,560 5,380 40,320"),
    "merrback": (520, 710, "28,220 30,150 60,118 100,120 127,160 125,260 110,310 140,350 160,440 160,560 0,560 0,370 40,310"),
    "pippback": (520, 710, "35,200 42,140 80,123 117,150 130,200 125,260 110,310 150,350 165,440 160,560 0,560 0,360 50,290"),
    "faraback": (520, 710, "12,230 28,160 60,123 95,128 114,180 118,270 100,300 135,350 155,440 160,560 0,560 0,330"),
    "codebkgd": (520, 710, "60,112 55,230 75,320 105,440 130,540 175,585 215,580 260,520 310,440 325,380 355,340 366,275 350,270 330,320 340,112"),
    "coopbkgd": None}
STAFF = "212,298 190,372 175,492"  # of Gandalf, too thin for the automatic cut
NAME, LEVEL, LEFT, RIGHT = (100, 540), (985, 1225), (85, 400), (915, 1205)  # frames, from x to x


def px(x0, y0, x1, y1):
    return slice(round(y0 * H / 720), round(y1 * H / 720)), slice(round(x0 * W / 1280), round(x1 * W / 1280))


def plain(look):
    """The background of the settings without its frames."""
    use = np.ones((H, W), np.float32)
    for box in ((0, 66, 1280, 86), (420, 0, 860, 110), (40, 160, 1240, 616), (0, 636, 1280, 650), (130, 640, 455, 712), (845, 640, 1165, 712)):
        use[px(*box)] = 0
    small = cv2.resize(look * use[..., None], (512, 256), interpolation=cv2.INTER_AREA)
    weight = cv2.resize(use, (512, 256), interpolation=cv2.INTER_AREA)
    base = cv2.GaussianBlur(small, (0, 0), 45) / cv2.GaussianBlur(weight, (0, 0), 45)[..., None]
    base = cv2.resize(base, (W, H), interpolation=cv2.INTER_CUBIC)
    noise = np.random.default_rng(3).normal(size=(H, W)).astype(np.float32)
    turn = cv2.getRotationMatrix2D((W / 2, H / 2), 14, 1.6)
    streaks = cv2.warpAffine(cv2.GaussianBlur(noise, (0, 0), 160, sigmaY=22), turn, (W, H), borderMode=cv2.BORDER_REFLECT)
    v, u = np.mgrid[:H, :W].astype(np.float32)
    edge = 1 - 0.45 * np.clip(np.hypot((u - W / 2) / (W / 2), (v - H / 2) / (H / 2)) - 0.35, 0, 1)
    return base * (1 + 0.18 * streaks / streaks.std())[..., None].clip(0.35, 1.8) * edge[..., None]


def frame(out, look, source, target, y, corner):
    """Copies a frame; its middle gets longer or shorter, the corners stay."""
    x0, y0, x1, y1 = source
    a = look[px(*source)]
    c, width = round(corner * W / 1280), round((target[1] - target[0]) * W / 1280)
    middle = cv2.resize(a[:, c:-c], (width - 2 * c, a.shape[0]), interpolation=cv2.INTER_LINEAR)
    a = np.hstack([a[:, :c], middle, a[:, -c:]])
    top, left = round(y * H / 720), round(target[0] * W / 1280)
    out[top:top + a.shape[0], left:left + width] = a


def portrait(image, outline, line=None):
    """How much of the original stays, 0 ... 1."""
    w, h, points = outline
    points = np.array([[float(v) for v in p.split(",")] for p in points.split()]) * (1024 / w, 1024 / h)
    rough = cv2.fillPoly(np.zeros((1024, 1024), np.uint8), [points.astype(np.int32)], 1)
    disk = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    padded = cv2.copyMakeBorder(rough, 60, 60, 60, 60, cv2.BORDER_REPLICATE)
    mask = np.full((1024, 1024), cv2.GC_BGD, np.uint8)
    mask[cv2.dilate(rough, disk(35)) > 0] = cv2.GC_PR_BGD
    mask[rough > 0] = cv2.GC_PR_FGD
    mask[cv2.erode(padded, disk(61))[60:-60, 60:-60] > 0] = cv2.GC_FGD
    if line:
        line = np.array([[float(v) for v in p.split(",")] for p in line.split()]) * (1024 / w, 1024 / h)
        cv2.polylines(mask, [line.astype(np.int32)], False, cv2.GC_FGD, 20)
        cv2.circle(mask, tuple(int(v) for v in line[1]), 26, cv2.GC_FGD, -1)
    mask[:160] = cv2.GC_BGD
    cv2.setRNGSeed(1)
    cv2.grabCut(image[..., ::-1].astype(np.uint8), mask, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    keep = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
    keep = cv2.morphologyEx(cv2.morphologyEx(keep, cv2.MORPH_CLOSE, disk(25)), cv2.MORPH_OPEN, disk(9))
    keep = cv2.GaussianBlur(cv2.erode(keep, disk(5)).astype(np.float32), (0, 0), 4)
    fade = np.clip((0.80 - (np.arange(1024) + 0.5) / 1024) / 0.18, 0, 1)
    if outline is OUTLINES["codebkgd"]:  # his head goes on behind the title
        fade = np.minimum(fade, np.clip(((np.arange(1024) + 0.5) / 1024 - 0.15) / 0.16, 0, 1))
    return keep * (fade * fade * (3 - 2 * fade))[:, None]


def main(path):
    look = np.asarray(Image.open(MENU / "globscen/txfg-2/comonopt.png").convert("RGB")).astype(np.float32)
    resources = {set_name(r): r for r in Scw(pathlib.Path(path).read_bytes()).resources if r.ext.startswith("txf")}
    (MENU / "fro03/txfg-f").mkdir(parents=True, exist_ok=True)
    (MENU / "fro03/txfz-3").mkdir(parents=True, exist_ok=True)
    empty = plain(look)
    line = look[px(60, 70, 61, 83)]
    for t in texture.parse(resources["txfg-f"].data):
        if t.name not in OUTLINES:
            continue
        out, outline = empty.copy(), OUTLINES[t.name]
        out[px(0, 0, 1280, 98)] *= 0.55
        if outline:
            old = np.asarray(t.image().convert("RGB")).astype(np.float32)
            keep = cv2.resize(portrait(old, outline, STAFF if t.name == "gandback" else None), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
            out = out * (1 - keep) + cv2.resize(old, (W, H), interpolation=cv2.INTER_CUBIC) * keep
        at = px(0, 95, 1280, 95)[0].start
        out[at:at + line.shape[0]] = np.maximum(out[at:at + line.shape[0]], line.mean(1, keepdims=True))
        if t.name.endswith("back"):
            frame(out, look, (443, 7, 837, 94), (NAME[0], 700) if t.name == "fellback" else NAME, 30, 24)
            if t.name != "fellback":
                frame(out, look, (443, 7, 837, 94), LEVEL, 30, 24)
            for target in (LEFT, RIGHT):
                frame(out, look, (148, 647, 437, 700), target, 605, 24)
        Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8)).save(MENU / f"fro03/txfg-f/{t.name}.png")
    for t in texture.parse(resources["txfz-3"].data):
        if t.name in ("cstar", "cornamen"):  # the icon in steel, the swirls gone
            image = restyle(t.image())
            if t.name == "cornamen":
                image.putalpha(0)
            image.save(MENU / f"fro03/txfz-3/{t.name}.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
