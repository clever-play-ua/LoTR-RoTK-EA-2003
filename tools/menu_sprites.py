"""Small pictures of the menus in the look of the new backgrounds.

    python tools/menu_sprites.py GAME/Data/Game/GlobScen.scw

Draws the star of the buttons (localization/menu/star.png) in the places of the old compass icons with their
swirls, and turns the brown stone of sliders and frames from the original file into steel.  Writes
localization/menu/globscen/txfg-2/*.png and fro03/txfz-3/*.png.  Needs Pillow and numpy.
"""
import pathlib
import sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from rotk import texture  # noqa: E402
from rotk.build import set_name  # noqa: E402
from rotk.scw import Scw  # noqa: E402

MENU = ROOT / "localization/menu"
STEEL = np.array([0.80, 1.06, 1.22])
STONE = ("gammasli", "volumn01", "gammathu", "volumnth", "mouses01", "mousethu", "mapkeypo", "keyboa02", "resolu02")
# places of the star: size of the original texture, centre in it, pixels of a 1280x720 screen for one of its pixels
BACK, TAB, HERO, FLASH = ((256, 64), (75.5, 30), (0.86, 0.84)), ((128, 64), (38, 27), (1.33, 1.03)), \
    ((128, 64), (28.5, 16.5), (2.42, 1.75)), ((64, 64), (21.3, 18.3), (2.42, 1.75))
RADIUS, FINER = 21, 4  # on the screen; the new textures have so many times more pixels
STARS = {"globscen/txfg-2": {"back1lab": (BACK, 0), "resetlab": (BACK, 0), "back1fla": (BACK, 1), "resetfla": (BACK, 1),
                             "gotocont": (TAB, 0), "gotoaudi": (TAB, 0), "gotovide": (TAB, 0),
                             "gotoco01": (TAB, 1), "gotoau01": (TAB, 1), "gotovi01": (TAB, 1)},
         "fro03/txfz-3": {"tier": (HERO, 0), "cflash": (FLASH, 1)}}


def star(place, lit):
    (w, h), (x, y), scale = place
    picture = Image.open(MENU / "star.png")
    rx, ry = (RADIUS / s * FINER for s in scale)
    picture = picture.resize((round(2 * rx), round(2 * ry)), Image.LANCZOS)
    out = Image.new("RGBA", (w * FINER, h * FINER))
    at = round(x * FINER - rx), round(y * FINER - ry)
    if lit:  # brighter, with a glow around it
        a = np.asarray(picture).astype(float)
        a[..., :3] = a[..., :3] * 1.25 + (0, 14, 34)
        picture = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
        v, u = np.mgrid[:out.height, :out.width]
        far = np.hypot((u + 0.5 - x * FINER) / rx, (v + 0.5 - y * FINER) / ry)
        glow = np.zeros((out.height, out.width, 4), np.uint8)
        glow[..., :3] = 110, 175, 225
        glow[..., 3] = np.clip((1.38 - far) / 0.38, 0, 1) ** 1.6 * 170
        out = Image.fromarray(glow, "RGBA")
    out.alpha_composite(picture, at)
    return out


def restyle(image):
    a = np.asarray(image.convert("RGBA")).astype(float)
    a[..., :3] = (a[..., :3] @ (0.3, 0.59, 0.11))[..., None] * STEEL
    return Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8), "RGBA")


def main(path):
    for folder, stars in STARS.items():
        (MENU / folder).mkdir(parents=True, exist_ok=True)
        for name, (place, lit) in stars.items():
            star(place, lit).save(MENU / folder / f"{name}.png")
    resource = next(r for r in Scw(pathlib.Path(path).read_bytes()).resources if set_name(r) == "txfg-2")
    for t in texture.parse(resource.data):
        if t.name in STONE:
            restyle(t.image()).save(MENU / f"globscen/txfg-2/{t.name}.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
