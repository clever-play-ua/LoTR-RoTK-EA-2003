"""Title picture of the game, or the background of the main menu, with another logo.

    python tools/title_picture.py LOGO.png OUT.jpg
    python tools/title_picture.py --menu LOGO.png OUT.jpg

LOGO is a transparent picture (tools/cut_logo.py makes one).  The backgrounds in localization/title are
fro03/txfg-f/layer1 of the game with the old logo painted out, and fro03/txfg-f/mainback as it is.  The game
stretches the pictures over the screen; the logo keeps its shape on a 16:9 screen.  Needs Pillow.
"""
import pathlib
import sys

from PIL import Image, ImageFilter

FOLDER = pathlib.Path(__file__).parents[1] / "localization/title"
# background, size of the result, then in parts of the screen: greatest width and height of the logo, its
# center, its bottom (title) or middle (menu); shadows: blur, x, y in pixels, strength
TITLE = "background.png", (2048, 2048), (712 / 1024, 1), 0.5, (846 / 1024, None), ((26, 0, 6, 0.55), (5, 4, 6, 0.8))
MENU = "background_menu.png", (2048, 1024), (0.40, 0.30), 0.765, (None, 0.25), ((50, 0, 0, 1.7), (12, 0, 4, 1.5), (4, 3, 4, 1))


def main(logo, out, look=TITLE):
    background, (w, h), (most_w, most_h), center, (bottom, middle), shadows = look
    picture = Image.open(FOLDER / background).convert("RGB").resize((w, h), Image.LANCZOS).convert("RGBA")
    logo = Image.open(logo).convert("RGBA")
    logo = logo.crop(logo.getbbox()) if look is MENU else logo
    shape = logo.height / logo.width * 16 / 9  # height / width in parts of the screen
    width = min(most_w, most_h / shape)
    size = round(width * w), round(width * shape * h)
    logo = logo.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
    x = round(center * w - size[0] / 2)
    y = round(bottom * h) - size[1] if bottom else round(middle * h - size[1] / 2)
    for blur, dx, dy, strength in shadows:
        shadow = Image.new("L", picture.size)
        shadow.paste(logo.getchannel("A"), (x + dx, y + dy))
        shadow = shadow.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, int(v * strength)))
        picture.paste((12, 6, 2, 255), (0, 0), shadow)
    picture.alpha_composite(logo, (x, y))
    picture.convert("RGB").save(out, quality=95, subsampling=0)


if __name__ == "__main__":
    args = sys.argv[1:]
    menu = args[:1] == ["--menu"]
    main(*args[menu:], look=MENU if menu else TITLE)
