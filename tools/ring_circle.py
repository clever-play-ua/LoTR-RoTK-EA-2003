"""The shining circle with the inscription of the Ring, which the game puts on the ground.

    python tools/ring_circle.py [OUT.png]

Bends localization/title/ring_inscription.svg ("One Ring inscription.svg" by Ssolbergj, Wikimedia Commons,
CC BY-SA 4.0) around a circle, in the places of the original texture txfi-a/circle, which has only 128x128 pixels.
The game adds the picture to the ground, black is invisible.  Needs numpy, opencv and fonttools.
"""
import pathlib
import re
import sys

import cv2
import numpy as np
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

LOCALIZATION = pathlib.Path(__file__).parents[1] / "localization"
OUT = LOCALIZATION / "menu/levels/txfi-a/circle.png"
SIZE, OVER = 1024, 2  # of the texture; drawn larger and reduced
CENTER, RING, LETTERS = (515 / 1024, 519 / 1024), (326 / 1024, 341 / 1024), (353 / 1024, 482 / 1024)
STARTS, SPAN = (-93, -3, 87, 177), 86  # degrees of the four parts, clockwise from the right


def inscription(scale=1.0):
    """The two lines of the inscription as pictures, white on black."""
    svg = (LOCALIZATION / "title/ring_inscription.svg").read_text("utf-8")
    width, height = (float(v) for v in re.search(r'viewBox="0 0 (\S+) (\S+)"', svg).groups())
    picture = np.zeros((round(height * scale), round(width * scale)), np.uint8)
    for path in re.findall(r'<path[^>]*\sd="([^"]+)"', svg):
        pen, shapes, now = RecordingPen(), [], None
        parse_path(path, pen)
        for what, points in pen.value:
            p = [np.array(v, float) for v in points]
            if what == "moveTo":
                shapes.append([p[0]])
            elif what == "lineTo":
                shapes[-1].append(p[0])
            elif what == "curveTo":
                t, a = np.linspace(0, 1, 13)[1:, None], shapes[-1][-1]
                shapes[-1].extend((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * p[0] + 3 * (1 - t) * t * t * p[1] + t ** 3 * p[2])
            elif what == "qCurveTo":
                t, a = np.linspace(0, 1, 13)[1:, None], shapes[-1][-1]
                shapes[-1].extend((1 - t) ** 2 * a + 2 * (1 - t) * t * p[0] + t * t * p[1])
        layer = np.zeros_like(picture)
        cv2.fillPoly(layer, [np.round(np.array(s) * scale * 16).astype(np.int32) for s in shapes if len(s) > 2], 255, cv2.LINE_AA, 4)
        picture = np.maximum(picture, layer)
    return picture


def parts(picture):
    """The two lines, each cut at the widest gap near the middle of its upper half; no letter is cut."""
    rows = np.flatnonzero(picture.max(1) > 40)
    ink = (picture > 40).sum(1)
    third = len(ink) // 3
    cut = third + int(np.argmin(cv2.blur(ink[third:2 * third].astype(np.float32).reshape(-1, 1), (1, 9))))
    result = []
    for line in (picture[rows[0]:cut], picture[cut:rows[-1] + 1]):
        upper = line[:line.shape[0] * 45 // 100]
        empty, best, run, w = upper.max(0) < 40, (0, 0), 0, line.shape[1]
        for x in range(w):
            run = run + 1 if empty[x] else 0
            if 0.35 * w < x < 0.65 * w and run > best[0]:
                best = run, x - run // 2
        count, labels, stats, _ = cv2.connectedComponentsWithStats((line > 8).astype(np.uint8))
        labels[stats[labels, cv2.CC_STAT_AREA] < 150] = 0  # ends of letters of the other line
        v, u = np.nonzero(labels)
        at = labels[v, u]
        top = np.full(count, line.shape[0])
        np.minimum.at(top, at, v)
        near = v < top[at] + 60  # a letter belongs to the side of its upper end
        middle = np.bincount(at[near], u[near], count) / np.maximum(np.bincount(at[near], minlength=count), 1)
        for side in (middle < best[1], middle >= best[1]):
            part = np.where(side[labels] & (labels > 0), line, 0).astype(np.uint8)
            used = np.flatnonzero(part.max(0) > 40)
            result.append(part[:, used[0]:used[-1] + 1])
    return result


def main(out=OUT):
    n = SIZE * OVER
    v, u = np.mgrid[:n, :n].astype(np.float32)
    x, y = (u + 0.5) / n - CENTER[0], (v + 0.5) / n - CENTER[1]
    radius, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    crisp = np.zeros((n, n), np.float32)
    pieces = parts(cv2.dilate(inscription(), np.ones((5, 5), np.uint8)))
    tall = max(p.shape[0] for p in pieces)
    for part, start in zip(pieces, STARTS):
        part = cv2.copyMakeBorder(part, tall - part.shape[0], 0, 0, 0, cv2.BORDER_CONSTANT, value=0)
        along = ((angle - start) % 360) / SPAN * part.shape[1]
        up = (LETTERS[1] - radius) / (LETTERS[1] - LETTERS[0]) * tall
        crisp = np.maximum(crisp, cv2.remap(part, along.astype(np.float32), up.astype(np.float32), cv2.INTER_LINEAR,
                                            borderMode=cv2.BORDER_CONSTANT, borderValue=0) / 255)
    edge = 1.0 / n
    band = lambda a, b: np.clip((radius - a) / edge, 0, 1) * np.clip((b - radius) / edge, 0, 1)
    crisp = np.maximum(crisp, np.maximum(band(RING[0] + 0.004, RING[1]) * 0.95, band(RING[0] - 0.006, RING[0] - 0.003) * 0.6))
    glow = cv2.GaussianBlur(crisp, (0, 0), 0.006 * n) * 0.35 + cv2.GaussianBlur(crisp, (0, 0), 0.0025 * n) * 0.25
    light = np.clip(crisp * 0.9 + glow, 0, 1)
    light = cv2.resize(light, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    light[:2], light[-2:], light[:, :2], light[:, -2:] = 0, 0, 0, 0
    picture = np.dstack([light * 235] * 3).round().astype(np.uint8)
    cv2.imencode(".png", picture)[1].tofile(str(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
