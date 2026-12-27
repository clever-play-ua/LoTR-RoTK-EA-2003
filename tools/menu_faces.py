"""Faces of the heroes in the circle next to the health bar, from the mod Age of the Ring.

    python tools/menu_faces.py AGE_OF_THE_RING/aotr

The pictures are those of the mod's MappedImage lists (192x192).  With localization/menu/hud.json the
game shows the upper left part of the texture, SPOT, as an oval of 105x66 on a 1280x720 screen, the place of
the ring, and in the circle of the companions (upper right corner).  Writes localization/menu/globscen/txfg-c8/*.png.
Needs Pillow and numpy.
"""
import pathlib
import re
import sys

import numpy as np
from PIL import Image

OUT = pathlib.Path(__file__).parents[1] / "localization/menu/globscen/txfg-c8"
SPOT, SIZE, SHAPE, INSIDE = (0, 0, 168, 165), 256, 66 / 105, 0.93  # in a texture of 256x256; the original has 64x64
# texture of the game -> picture of the mod, centre of the face and width to take, in 1/130 of the picture
FACES = {"aragorn": ("HEAragornnew", 65, 50, 122), "gandalf": ("HPMPGandalf", 65, 50, 122),
         "legolas": ("HPCoELegolas", 67, 48, 118), "gimli": ("HPTBoPFGimli", 65, 54, 126),
         "frodo": ("HEFrodonew", 64, 52, 118), "sam": ("HESamnew", 70, 56, 118), "merry": ("HPCoEMerry", 65, 49, 118),
         "pippin": ("HEPippinnew", 67, 52, 122), "faramir": ("HPTBGFaramir", 62, 52, 118)}


def pictures(mod):
    """name -> (texture file, box)"""
    files = {p.stem.lower(): p for p in (mod / "art").rglob("*") if p.suffix.lower() in (".dds", ".tga")}
    found = {}
    for path in [p for p in mod.rglob("*") if p.suffix.lower() in (".ini", ".inc")]:
        for m in re.finditer(r"(?is)MappedImage\s+(\S+)\s.*?Texture\s*=\s*(\S+).*?Coords\s*=\s*Left:(\d+)\s+Top:(\d+)"
                             r"\s+Right:(\d+)\s+Bottom:(\d+)", path.read_text("latin1")):
            file = files.get(m[2].lower().rsplit(".", 1)[0])
            if file:
                found[m[1].lower()] = file, tuple(int(v) for v in m.groups()[2:])
    return found


def main(mod):
    found = pictures(pathlib.Path(mod))
    OUT.mkdir(parents=True, exist_ok=True)
    w, h = SPOT[2] - SPOT[0], SPOT[3] - SPOT[1]
    v, u = np.mgrid[:h, :w]
    far = np.hypot((u + 0.5) / w * 2 - 1, (v + 0.5) / h * 2 - 1)
    oval = np.clip((INSIDE - far) / 0.03, 0, 1)
    for name, (source, x, y, width) in FACES.items():
        file, box = found[source.lower()]
        with Image.open(file) as picture:
            picture = picture.convert("RGBA").crop(box)
        ground = Image.new("RGBA", picture.size, (6, 8, 12, 255))
        ground.alpha_composite(picture)
        k = picture.width / 130
        x, y = (min(max(c, half), 130 - half) for c, half in ((x, width / 2), (y, width * SHAPE / 2)))
        part = ground.resize((w, h), Image.LANCZOS, ((x - width / 2) * k, (y - width * SHAPE / 2) * k,
                                                     (x + width / 2) * k, (y + width * SHAPE / 2) * k))
        a = np.dstack([np.asarray(part.convert("RGB")), (oval * 255).astype(np.uint8)])
        out = np.zeros((SIZE, SIZE, 4), np.uint8)
        out[SPOT[1]:SPOT[3], SPOT[0]:SPOT[2]] = a
        Image.fromarray(out, "RGBA").save(OUT / f"{name}.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
