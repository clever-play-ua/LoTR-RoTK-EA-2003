"""Builds languages into a test copy of the game and photographs its screens on a hidden desktop.

    python tools/gametest/run.py setup --game DIR     make the test copy (2 GB, game/ next to this file)
    python tools/gametest/run.py IND:level,film THA   build and tour; without routes: all four
    python tools/gametest/run.py HD                   high-resolution film through ROTKFix/movies (needs ffmpeg); HD:1920 one size
    python tools/gametest/run.py SOUNDS               do replaced short sounds reach the game?

Routes (routes.txt): menu, shop, level, film; also saves, lang (language screen), pick2 ... pick8 (choose language
number N), picked (a level in number 8).  FIVE and ALL are the builds with five and eight languages.  Results: out/TAG/*.jpg, log.txt and contact sheets out/TAG_1.jpg ...  The installed game is only read.
Needs: pip install pillow numpy fonttools pythainlp keystone-engine
"""
import argparse, os, re, shutil, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; GAME, OUT = HERE / "game", HERE / "out"
sys.path[:0] = [str(ROOT), str(HERE)]
INI = {"DisplayMode": "windowed", "Width": 1280, "Height": 720, "MSAA": 0, "AnisotropicFiltering": 4, "Invulnerable": 1,
       "MuteInBackground": 1, "UnlockAll": 0, "SkipOpeningLogos": 0, "Detailed": 0}


def setup(game):
    from rotk import build
    game = Path(game)
    shutil.copytree(game, GAME, ignore=shutil.ignore_patterns(build.BACKUP), dirs_exist_ok=True)
    shutil.rmtree(GAME / "ROTKFix/movies", ignore_errors=True)
    if (game / build.BACKUP).is_dir():  # start from the original files
        shutil.copytree(game / build.BACKUP, GAME, dirs_exist_ok=True)
    ini = (GAME / "ROTKFix.ini").read_text("latin1")
    for key, value in INI.items():
        ini = re.sub(rf"(?m)^({key}\s*=\s*).*$", rf"\g<1>{value}", ini)
    (GAME / "ROTKFix.ini").write_text(ini, "latin1")
    shutil.copytree(GAME / "Data", HERE / "game/original/Data", ignore=shutil.ignore_patterns("Movies"), dirs_exist_ok=True)
    shutil.copy2(GAME / "ROTK.exe", HERE / "game/original/ROTK.exe")
    print("ready:", GAME)


def make(project):
    from rotk import build
    import mktest
    files, report = build.build(GAME / "original", build.load_project(project))
    for name, data in files.items():
        name, data = ("ROTK_ua.exe", mktest.make(data)) if name == build.EXE else (name, data)
        (GAME / name).write_bytes(data)
        if name == "ROTK_ua.exe":  # the same game with other saves, so that two can run at once
            data = data.replace("(tm) Test".encode("utf-16le"), "(tm) Tes2".encode("utf-16le")).replace(b"EA LotR: Tes1", b"EA LotR: Tes2")
            (GAME / "ROTK_ub.exe").write_bytes(data)
    print(project, len(files), "files", *report.lines[:5])


def tour(tag, routes):
    routes = sorted(routes.split(","), key=lambda r: ("shop", "menu", "level", "film").index(r) if r in ("shop", "menu", "level", "film") else -1)
    games = []
    for part, exe, saves in ((routes[::2], "ROTK_ua.exe", "Test"), (routes[1::2], "ROTK_ub.exe", "Tes2")):
        if part:
            games.append(subprocess.Popen([sys.executable, str(HERE / "tour.py"), tag, exe, ",".join(part)], cwd=HERE,
                                          env={**os.environ, "ROTK_SAVES": saves}))
    for game in games:
        game.wait()


def sheets(tag):
    from PIL import Image, ImageDraw
    pictures = sorted((OUT / tag).glob("*.jpg"))
    for n in range(0, len(pictures), 12):
        part = pictures[n:n + 12]; w, h = 640, 360
        sheet = Image.new("RGB", (3 * w, h * -(-len(part) // 3)))
        for i, p in enumerate(part):
            at = i % 3 * w, i // 3 * h
            sheet.paste(Image.open(p).resize((w, h), Image.LANCZOS), at); ImageDraw.Draw(sheet).text((at[0] + 5, at[1] + 3), p.stem, fill="red")
        sheet.save(OUT / f"{tag}_{n // 12 + 1}.jpg", quality=88)


def films(width=""):
    make(ROOT / "localization/project_cze.json")  # one language: no language screen before the film
    movies = GAME / "ROTKFix/movies"; movies.mkdir(exist_ok=True); target = movies / "logos.avi"
    for w, h in ((1024, 960), (1440, 1088), (1920, 1088)):  # a grid of single pixels in the upper left quarter
        if width and w != int(width):
            continue
        grid = f"scale={w}:{h}:flags=lanczos,geq=lum='if(lt(X,{w//2})*lt(Y,{h//2}),if(mod(X,2),235,16),lum(X,Y))':cb='cb(X,Y)':cr='cr(X,Y)'"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(GAME / "Data/Movies/logos.avi"), "-t", "12", "-vf", grid, "-an",
                        "-c:v", "mpeg4", "-vtag", "DXGM", "-bf", "0", "-q:v", "3", str(target)], check=True)
        (GAME / "ROTKFix.log").write_text("")
        tour(f"HD{w}", "logos"); sheets(f"HD{w}")
        print(w, h, *[l for l in (GAME / "ROTKFix.log").read_text("latin1").splitlines() if "replacement" in l], sep="\n")
    target.unlink()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="+"); p.add_argument("--game", default=os.environ.get("ROTK_GAME")); a = p.parse_args()
    if a.what == ["setup"]:
        setup(a.game); sys.exit()
    OUT.mkdir(exist_ok=True)
    for item in a.what:
        tag, _, routes = item.partition(":"); start = time.time()
        if tag == "HD":
            films(routes)
        elif tag == "SOUNDS":
            subprocess.run([sys.executable, str(HERE / "sndprep.py")], check=True); make(OUT / "project_snd.json")
            subprocess.run([sys.executable, str(HERE / "sndtest.py")], cwd=HERE)
        else:
            make(ROOT / "localization" / ("project.json" if tag == "UKR" else f"project_{tag.lower()}.json"))
            tour(tag, routes or ("lang,menu,shop,level" if tag == "FIVE" else ",".join(f"pick{n}" for n in range(2, 9)) + ",picked" if tag == "ALL" else "menu,shop,level,film")); sheets(tag)
        print(tag, f"{time.time() - start:.0f} s", flush=True)
