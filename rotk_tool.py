"""Localization tool for The Lord of the Rings: The Return of the King (EA, 2003, PC).

    python rotk_tool.py check                 look for mistakes in the translation, write nothing
    python rotk_tool.py build --out DIR       write the changed game files to DIR
    python rotk_tool.py install               put them into the game (originals are kept)
    python rotk_tool.py restore               put the original files back
    python rotk_tool.py texts --out FILE      all texts of the installed game as JSON
    python rotk_tool.py pictures --out DIR    all textures of the game as PNG files
    python rotk_tool.py sounds --out DIR      all voices, music, film sound and short sounds as WAV files
    python rotk_tool.py voices --out DIR      original speech as WAV files and a table for the actors
    python rotk_tool.py list FILE.scw         contents of a container
    python rotk_tool.py unpack FILE.scw --out DIR     its resources as files
    python rotk_tool.py replace FILE.scw INDEX=FILE... --out NEW.scw

The game folder comes from --game or the variable ROTK_GAME, the translation from --project
(localization/project.json by default).
"""
import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from rotk import audio, build, exe, scw, subs, subt, texture, voice, voicenames

HERE = Path(__file__).resolve().parent


def _build(args):
    files, report = build.build(args.game, build.load_project(args.project))
    for line in report.lines:
        print("note:", line)
    return files


def cmd_check(args):
    files = _build(args)
    print(f"OK, {len(files)} files would change")


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".new")
    temp.write_bytes(data)
    os.replace(temp, path)


def cmd_build(args):
    for name, data in _build(args).items():
        _write(Path(args.out) / name, data)
        print(name)


def cmd_install(args):
    files, game = _build(args), Path(args.game)
    for name in files:  # all copies first, so that a full disk changes nothing
        saved = game / build.BACKUP / name
        if not saved.exists():
            _write(saved, (game / name).read_bytes())
    for name, data in files.items():
        _write(game / name, data)
    for saved in (game / build.BACKUP).rglob("*"):  # changed by an earlier installation only
        name = saved.relative_to(game / build.BACKUP).as_posix()
        if saved.is_file() and name not in files:
            _write(game / name, saved.read_bytes())
    print(f"installed {len(files)} files, the originals are in {game / build.BACKUP}")


def cmd_restore(args):
    game = Path(args.game)
    saved = [p for p in (game / build.BACKUP).rglob("*") if p.is_file()]
    if not saved:
        raise build.BuildError("nothing to restore")
    for path in saved:
        _write(game / path.relative_to(game / build.BACKUP), path.read_bytes())
    shutil.rmtree(game / build.BACKUP)
    print(f"restored {len(saved)} files")


def _containers(game):
    return [build.GLOBAL] + [p.relative_to(game).as_posix() for p in sorted((game / "Data/Game").glob("*/*.scw"))]


def cmd_texts(args):
    game, result = Path(args.game), {}
    for name in _containers(game):
        level = Path(name).stem.lower()
        container = scw.Scw.load(build.original(game, name))
        for kind in ("subT", "subF"):
            for r in container.find(kind):
                if not subt.is_text(r.data):
                    continue
                for b in subt.parse(r.data):
                    for key, value in b.texts.items():
                        id = key.decode("ascii") if isinstance(key, bytes) else f"{level}/{key:08x}"
                        result.setdefault(id, {"id": id})[b.tag] = value.decode(args.codepage, "replace")
    Path(args.out).write_text(json.dumps(list(result.values()), ensure_ascii=False, indent=2), "utf-8")
    print(f"{len(result)} texts")


def cmd_pictures(args):
    game, count = Path(args.game), 0
    for name in _containers(game):
        for r in scw.Scw.load(build.original(game, name)).resources:
            if not texture.is_set(r.data):
                continue
            folder = Path(args.out) / Path(name).stem.lower() / build.set_name(r)
            folder.mkdir(parents=True, exist_ok=True)
            for t in texture.parse(r.data):
                t.image().save(folder / f"{t.name}.png", compress_level=1)
                count += 1
    print(f"{count} pictures")


def _sounds(game, name, out):
    container = scw.Scw.load(build.original(game, name))
    folder = Path(out) / Path(name).stem.lower()
    folder.mkdir(parents=True, exist_ok=True)
    sound, samples = audio.Audio(container), audio.Samples(container)
    for id, s in sound.streams.items():
        audio.write_wav(folder / f"{id:08x}.wav", sound.get(id), s.rate)
    for i in range(len(samples)):
        audio.write_wav(folder / f"sample_{i:02}.wav", samples.get(i), samples.rate(i))
    return len(sound.streams) + len(samples)


def cmd_sounds(args):
    game = Path(args.game)
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        jobs = [pool.submit(_sounds, game, name, args.out) for name in _containers(game)]
        print(f"{sum(j.result() for j in jobs)} sounds")


def cmd_voices(args):
    game, project, rows = Path(args.game), build.load_project(args.project), []
    texts, speakers = project.languages[0].levels, Path(args.project).with_name("speakers.json")
    speakers = json.loads(speakers.read_text("utf-8")) if speakers.exists() else {}
    english = Path(args.project).with_name("english.tsv")
    english = dict(l.split("\t", 1) for l in english.read_text("utf-8").splitlines()) if english.exists() else {}
    for name in _containers(game)[1:]:
        level, container = Path(name).stem.lower(), scw.Scw.load(build.original(game, name))
        sound, folder = audio.Audio(container), Path(args.out) / level

        def add(kind, id, start, seconds, samples, rate):
            text = subs.plain_text(texts.get(f"{level}/{id:08x}", ""))
            if text:
                folder.mkdir(parents=True, exist_ok=True)
                audio.write_wav(folder / f"{id:08x}.wav", samples.mean(0, keepdims=True).astype("int16"), rate)
                who = [speakers.get(f"{level}/{key}") for key in (f"{id:08x}", f"{id:08x}"[:6], f"{id:08x}"[:4], kind)]
                rows.append([level, f"{id:08x}", next(filter(None, who), "?"), kind, start, f"{seconds:.2f}", text,
                             english.get(f"{level}/{id:08x}", "")])

        for id, s in sorted(sound.streams.items()):
            if f"{level}/{id:08x}" in texts:
                add("battle", id, "", s.seconds, sound.get(id), s.rate)
        where = voice.film_streams(container, sound, level)
        for film, lines in voice.films(container).items():
            if film not in where or not lines:
                continue
            id, begin = where[film]
            samples, rate = sound.get(id), sound.streams[id].rate
            for (start, id), (end, _) in zip(lines, lines[1:] + [(lines[-1][0] + 8, 0)]):
                end = min(end, start + 12, samples.shape[1] / rate - begin)
                part = samples[:, int(max(begin + start - 0.5, 0) * rate):int((begin + end) * rate)]
                add(film, id, f"{start:.2f}", end - start, part, rate)
    voicenames.arrange(args.out, rows)
    print(f"{len(rows)} lines, {len({r[6] for r in rows})} different texts")


def _resources(path):
    return list(scw.Scw.load(path).resources)


def cmd_list(args):
    for i, r in enumerate(_resources(args.file)):
        print(f"{i:4} {r.ext} {r.id:08x} {len(r.data):10}")


def cmd_unpack(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(_resources(args.file)):
        (out / f"{i:04}_{r.id:08x}.{r.ext.strip()}").write_bytes(r.data)


def cmd_replace(args):
    container = scw.Scw.load(args.file)
    resources = list(container.resources)
    for item in args.items:
        index, _, file = item.partition("=")
        resources[int(index)].data = Path(file).read_bytes()
    _write(Path(args.out), container.build())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def command(name, function, *arguments, game=True):
        c = sub.add_parser(name)
        c.set_defaults(run=function)
        if game:
            c.add_argument("--game", default=os.environ.get("ROTK_GAME"))
        for flags, options in arguments:
            c.add_argument(flags, **options)

    project = "--project", {"default": HERE / "localization/project.json"}
    out, file = ("--out", {"required": True}), ("file", {})
    command("check", cmd_check, project)
    command("build", cmd_build, project, out)
    command("install", cmd_install, project)
    command("restore", cmd_restore)
    command("texts", cmd_texts, out, ("--codepage", {"default": "cp1252"}))
    command("pictures", cmd_pictures, out)
    command("sounds", cmd_sounds, out)
    command("voices", cmd_voices, project, out)
    command("list", cmd_list, file, game=False)
    command("unpack", cmd_unpack, file, out, game=False)
    command("replace", cmd_replace, file, ("items", {"nargs": "+", "metavar": "INDEX=FILE"}), out, game=False)
    args = p.parse_args()
    if "game" in args and not args.game:
        p.error("give the game folder with --game")
    try:
        args.run(args)
    except (audio.AudioError, build.BuildError, exe.ExeError, scw.ScwError, texture.TextureError, OSError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
