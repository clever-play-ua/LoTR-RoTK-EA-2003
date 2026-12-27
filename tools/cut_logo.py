"""Cut a golden logo out of a pure green (#00FF00) background.

    python tools/cut_logo.py PICTURE.png LOGO.png

Needs numpy, opencv-python and Pillow.
"""
import sys

import cv2
import numpy as np
from PIL import Image


def main(picture, out):
    old = np.asarray(Image.open(picture).convert("RGB")).astype(float)
    red, green = old[..., 0], old[..., 1]
    alpha = np.clip((1 - (green - 0.82 * red) / 255 - 0.04) / 0.92, 0, 1)
    new = (old - (1 - alpha)[..., None] * np.array([0, 255, 0])) / np.maximum(alpha, 0.05)[..., None]
    new = np.clip(new, 0, 255)
    # warm gold: no green tint, white highlights stay
    new[..., 1] = np.minimum(new[..., 1], 0.79 * new[..., 0] + 0.2 * new[..., 2])
    # bleed the colours outwards so that scaling never shows green
    solid = (alpha > 0.6).astype(np.uint8)
    edge = (alpha <= 0.6) & (cv2.dilate(solid, np.ones((9, 9))) > 0)
    new = cv2.inpaint(new.astype(np.uint8), edge.astype(np.uint8), 3, cv2.INPAINT_TELEA)
    logo = Image.fromarray(np.dstack([new, (alpha * 255).round().astype(np.uint8)]), "RGBA")
    x0, y0, x1, y1 = logo.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox()
    logo.crop((x0 - 6, y0 - 6, x1 + 6, y1 + 6)).save(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
