"""Putting a localization into the game files.  The project file is described in README.md."""
import importlib.util
import json
import re
import struct
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from . import audio, exe, font, langscreen, screens, subs, subt, text, texture, voice
from .scw import Scw, new_resource

GLOBAL, LOAD_ONCE, EXE = "Data/Game/GlobScen.scw", "Data/LoadOnce.scw", "ROTK.exe"
TITLE = "txfg-f", "layer1"  # the title picture in fro03.scw
CREDITS = 2  # number of the English credits
MAIN_MENU = "mainback"  # the background of the main menu in the same set
MAX_LANGUAGES = langscreen.COUNT  # buttons on the language screen; the original has five
EVERY_LEVEL = "levels"  # pictures for this "level" replace the texture wherever it is
BACKUP = "_localization_backup"


class BuildError(Exception):
    pass


@dataclass
class Language:
    tag: str
    name: str = ""
    keep: str = ""  # use the texts of this language in the game files
    title: Path = None  # its own title picture
    main_menu: Path = None  # its own background of the main menu
    menu: dict = field(default_factory=dict)  # id -> text
    levels: dict = field(default_factory=dict)  # "level/key" -> text


@dataclass
class Project:
    languages: list
    faces: list
    heights: tuple = font.HEIGHTS
    audio: str = "ENG"
    subtitle_color: str = None  # "#RRGGBB", None = the yellow of the game
    images: dict = field(default_factory=dict)  # "level/set/texture" -> picture file
    screens: list = field(default_factory=list)  # changes in the texts of the menu screens, see screens.py
    hud: list = field(default_factory=list)  # the same for the pictures of the battle screen, which every level has
    voices: Path = None  # folder with a folder of recordings for each level
    sounds: Path = None  # folder with a folder of other sounds for each level
    voice_original: float = 0.3  # the original below a voice is so much quieter, 0 = replace it


def _read_json(path):
    try:
        return json.loads(Path(path).read_text("utf-8-sig"))
    except (OSError, ValueError) as e:
        raise BuildError(f"{path}: {e}") from None


def load_project(path):
    path = Path(path)
    data, here = _read_json(path), path.parent
    languages = []
    for item in data["languages"]:
        tag, what = item["tag"], item.get("text", "text")
        language = Language(tag, item.get("name") or text.LANGUAGES.get(tag, (0, 0, tag))[2], item.get("keep", ""),
                            *(here / item[k] if item.get(k) else None for k in ("title", "main_menu")))
        if not language.keep:
            language.menu = {e["id"]: e[what] for e in _read_json(here / item["menu"]) if what in e}
            language.levels = {i: e[what] for e in _read_json(here / item["levels"]) if what in e for i in e["ids"]}
        languages.append(language)
    if not 1 <= len(languages) <= MAX_LANGUAGES or len({l.tag for l in languages}) != len(languages):
        raise BuildError(f"a project needs 1 to {MAX_LANGUAGES} different languages")
    if any(not re.fullmatch("[A-Z]{3}", l.tag) for l in languages):
        raise BuildError("a language tag is three capital letters")
    faces = []
    for item in data["fonts"]:
        item = {"file": item} if isinstance(item, str) else dict(item)
        file = here / item.pop("file")
        if not file.exists():
            file = Path("C:/Windows/Fonts") / file.name
        if not file.exists():
            raise BuildError(f"font not found: {file.name}")
        faces.append(font.Face(str(file), **item))
    # a folder of level/set/texture.png, then single pictures
    images = {f"{p.parent.parent.name}/{p.parent.name}/{p.stem}": p
              for p in sorted((here / data["pictures"]).glob("*/*/*.png"))} if data.get("pictures") else {}
    images.update((k, here / v) for k, v in data.get("images", {}).items())
    looks = [here / data["pictures"] / name if data.get("pictures") else None for name in ("screens.json", "hud.json")]
    return Project(languages, faces, tuple(data.get("heights", font.HEIGHTS)), data.get("audio", "ENG"),
                   data.get("subtitle_color"), images, *(_read_json(p) if p and p.exists() else [] for p in looks),
                   here / data["voices"] if data.get("voices") else None,
                   here / data["sounds"] if data.get("sounds") else None, data.get("voice_original", 0.3))


# ---- texts ------------------------------------------------------------------


class Report:
    def __init__(self):
        self.lines, self.errors = [], []

    def warn(self, line):
        self.lines.append(line)


def _encode(value, tag, where, report):
    try:
        return text.encode(value, tag)
    except text.TextError as e:
        report.errors.append(f"{where}: {e}")
        return b"?"


def _placeholders(value):
    return re.findall(rb"%[-+ 0-9.]*[a-zA-Z%]", value)


def _pick(blocks, tag):
    for b in blocks:
        if b.tag == tag:
            return b.texts
    raise BuildError(f"the game files have no {tag} text")


def menu_blocks(blocks, project, report):
    base = blocks[0].texts
    result = []
    for lang in project.languages:
        if lang.keep:
            texts = dict(_pick(blocks, lang.keep))
        else:
            texts, missing = {}, []
            for key, old in base.items():
                name = key.decode("ascii")
                if name not in lang.menu:
                    missing.append(name)
                    texts[key] = old if max(old, default=0) < 0x80 else key
                    continue
                new = texts[key] = _encode(lang.menu[name], lang.tag, f"{lang.tag} {name}", report)
                if _placeholders(new) != _placeholders(old):
                    report.errors.append(f"{lang.tag} {name}: %-marks differ from {old.decode('cp1251')!r}")
            missing = [m for m in missing if m not in text.LANGUAGES and m != "ENG"]
            if missing:
                report.warn(f"{lang.tag}: {len(missing)} menu texts are not translated: {', '.join(missing[:5])} ...")
        texts.update((l.tag.encode(), _encode(l.name, lang.tag, "language name", report)) for l in project.languages)
        if len(project.languages) > 1:  # shown before a language is chosen
            texts[b"chooseLang"] = b"SELECT LOCALIZATION"
            word = text.LANGUAGE_WORDS.get(lang.tag)
            texts[langscreen.ENTRY_TEXT.encode()] = _encode(f"{word} / Language" if word else "Language", lang.tag, "language entry", report)
        result.append(subt.Block(lang.tag, texts))
    return result


def level_blocks(blocks, project, level, report):
    base = blocks[0].texts
    result = []
    for lang in project.languages:
        if lang.keep:
            result.append(subt.Block(lang.tag, dict(_pick(blocks, lang.keep))))
            continue
        texts = {}
        for key, old in base.items():
            name = f"{level}/{key:08x}"
            texts[key] = old
            if not old.strip():
                continue
            if name not in lang.levels:
                report.warn(f"{lang.tag}: {name} is not translated")
                continue
            new = _encode(lang.levels[name], lang.tag, f"{lang.tag} {name}", report)
            try:
                if b"+" in new or b"~" in new:
                    subs.check(new)
                else:
                    new = subs.fit(new, old)
            except subs.SubtitleError as e:
                report.errors.append(f"{lang.tag} {name}: {e}")
            texts[key] = new
        result.append(subt.Block(lang.tag, texts))
    return result


# ---- files ------------------------------------------------------------------


def _font(job):
    faces, codes, slot, height, kinds = job
    return font.build(faces, codes, font.SLOTS[slot], height, kinds)


def _codes(project, menu, levels, report):
    """{code: character} of the languages and of the signs their texts take from other pages."""
    codes = font.codes_for([l.tag for l in project.languages])
    for b in (*menu, *levels):
        if b.tag not in text.LANGUAGES:
            continue
        for value in b.texts.values():
            for code in text.glyph_codes(value, b.tag) - codes.keys():
                char = text.char_of(code) if code >> 8 else None
                if char:
                    codes[code] = char
                else:
                    report.warn(f"{b.tag}: no picture for the code {code:X}")
    return codes


def _characters(codes, project, menu, levels):
    """There are too many Korean syllables for all sizes: leave out what no text uses, and tell
    in what kind of text the others occur.  -> (codes, {Korean code: kind})"""
    if not any(l.tag == "KOR" for l in project.languages):
        return codes, {}
    kinds = {}
    for b in (*menu, *levels):
        for key, value in b.texts.items():
            used = text.glyph_codes(value, b.tag)
            if isinstance(key, bytes):
                kind = font.LONG if key.endswith(b"Desc") or len(value) > 40 else font.SHORT
            else:
                kind = font.LONG if key >> 24 == 0x30 else font.SPEECH
            for c in used:
                kinds[c] = min(kind, kinds.get(c, kind))
    codes = {c: v for c, v in codes.items() if c >> 8 not in text.KOR or c in kinds}
    return codes, {c: k for c, k in kinds.items() if c >> 8 in text.KOR}


def title_numbers(project):
    """{tag: n}: the title picture of a language is "title<n>", 0 = the one of the game."""
    return {l.tag: n for n, l in enumerate((l for l in project.languages if l.title or l.main_menu), 1)}


def add_titles(scw, project):
    """More pictures of the title and the main menu next to those of the game; the patch of ROTK.exe picks one by the language."""
    resource = next(r for r in scw.resources if set_name(r) == TITLE[0])
    textures = texture.parse(resource.data)
    numbers = title_numbers(project)
    for original, name, which in ((TITLE[1], "title", "title"), (MAIN_MENU, "main", "main_menu")):
        old = next(t for t in textures if t.name == original)
        for l in project.languages:
            if l.title or l.main_menu:
                entry = bytearray(old.entry)
                entry[:8] = f"{name}{numbers[l.tag]}".encode().ljust(8, b"\0")
                struct.pack_into("<I", entry, 72, len(textures))
                new = texture.Texture(bytes(entry), old.data)
                if getattr(l, which):
                    with Image.open(getattr(l, which)) as picture:
                        new.replace(picture)
                textures.append(new)
    resource.data = texture.build(textures)


def add_credits(scw):
    """The credits are one text per language of the original game.  For any other language the program asks for
    number 0, which does not exist, so the screen stays black: it gets a copy of the English one."""
    english = next(r for r in scw.find("crtx") if r.id == CREDITS)
    lines = english.data[:english.data.rfind(b"\n") + 1]  # a rest of another file follows
    lines = re.sub(rb"[\x80-\xff]", lambda m: bytes((text.PAGE0,)) + m[0], lines)  # letters of the original font
    lines = re.sub(rb"\x1e\xa7;?", lambda m: text.encode("\u2122", "KOR"), lines)  # its code of the trade mark sign
    segment = next(s for s in scw.segments if english in s.items)
    segment.items.insert(segment.items.index(english), new_resource(english, 0, lines + b"\0"))
    segment.changed = True


def replace_images(scw, project, level):
    """Puts the pictures of the project into the texture sets of one container."""
    wanted = {k.split("/", 1)[1]: v for k, v in project.images.items() if k.split("/")[0] in (level, EVERY_LEVEL)}
    optional = {k.split("/", 1)[1] for k in project.images if k.split("/")[0] == EVERY_LEVEL}
    for r in scw.resources if wanted else ():
        names = [k for k in wanted if k.split("/")[0] == set_name(r)]
        if not names:
            continue
        textures = texture.parse(r.data)
        for name in names:
            found = [t for t in textures if t.name == name.split("/")[1]]
            for t in found:
                with Image.open(wanted[name]) as picture:
                    t.replace(picture)
            if found:
                del wanted[name]
        r.data = texture.build(textures)
    missing = [name for name in wanted if name not in optional]
    if missing:
        raise BuildError(f"no such texture: {level}/{missing[0]}")


def replace_sounds(scw, project, level, report):
    if project.sounds and (project.sounds / level).is_dir():
        try:
            voice.replace(scw, project.sounds / level, report.warn)
        except audio.AudioError as e:
            report.errors.append(f"{level}: {e}")


def set_name(resource):
    return f"{resource.ext}-{resource.id:x}"


def global_file(data, project, report, all_blocks=()):
    scw = Scw(data)
    replace_images(scw, project, "globscen")
    replace_sounds(scw, project, "globscen", report)
    old = scw.find("font")
    segment = next(s for s in scw.segments if old[0] in s.items)
    texts = next(r for r in scw.find("subT") if subt.is_text(r.data))
    blocks = menu_blocks(subt.parse(texts.data), project, report)
    texts.data = subt.build(blocks)
    if any(l.tag == "THA" for l in project.languages) and not importlib.util.find_spec("pythainlp"):
        report.warn("pythainlp is not installed: Thai lines will break inside words")
    codes, kinds = _characters(_codes(project, blocks, all_blocks, report), project, blocks, all_blocks)
    jobs = [(bit | n, (project.faces, codes, n, h, kinds)) for h, bit in font.sets(project.heights) for n in font.SLOTS]
    with ProcessPoolExecutor() as pool:
        built = list(pool.map(_font, [j for _, j in jobs]))
    missing = "".join(dict.fromkeys(built[0][1]))
    if missing:
        report.warn("not in the fonts: " + " ".join(f"{c} (U+{ord(c):04X})" for c in missing))
    at = segment.items.index(old[0])
    segment.items = [i for i in segment.items if i not in old]
    segment.items[at:at] = [new_resource(old[0], id, data) for (id, _), (data, _) in zip(jobs, built)]
    segment.changed = True
    return scw.build()


def level_file(data, project, level, report):
    """(new file or None, its text blocks)"""
    scw, all_blocks = Scw(data), []
    for kind in ("subT", "subF"):
        for r in scw.find(kind):
            if subt.is_text(r.data):
                blocks = level_blocks(subt.parse(r.data), project, level, report)
                r.data = subt.build(blocks)
                all_blocks += blocks
    replace_images(scw, project, level)
    if level == langscreen.LEVEL and title_numbers(project):
        add_titles(scw, project)
    replace_sounds(scw, project, level, report)
    recordings = voice.recordings(project.voices, level) if project.voices else {}
    if recordings:
        texts = {int(k.split("/")[1], 16): v for k, v in project.languages[0].levels.items() if k.startswith(level + "/")}
        try:
            voice.apply(scw, level, recordings, texts, project.voice_original, report.warn)
        except audio.AudioError as e:
            report.errors.append(f"{level}: {e}")
    for r in scw.find("igc") if project.hud else ():
        if b"playerhuda\0" in r.data:
            try:
                r.data = screens.apply(r.data, project.hud)
            except screens.LookError as e:
                report.errors.append(f"{level}: {e}")
    if level == langscreen.LEVEL:
        add_credits(scw)
        menu = next(r for r in scw.find("igc") if langscreen.SCREEN.encode() in r.data)
        try:
            if project.screens:
                menu.data = screens.apply(menu.data, project.screens)
            if len(project.languages) > 1:
                menu.data = langscreen.add_entry(menu.data)
            if len(project.languages) > langscreen.ORIGINAL:
                menu.data = langscreen.extend(menu.data)
        except (screens.LookError, langscreen.ScreenError) as e:
            report.errors.append(f"{level}: {e}")
    changed = any(r.changed for r in scw.resources)
    return (scw.build() if changed else None), all_blocks


def language_list(data, project):
    scw = Scw(data)
    listing = next(r for r in scw.find("subT") if not subt.is_text(r.data))
    lines = [f"audio:{project.audio}"] + [f"text:{l.tag}" for l in project.languages]
    listing.data = ("\r\n".join(lines) + "\r\n").encode("ascii") + b"\0\0"
    return scw.build()


def patched_exe(data, project, trailer=True):
    languages = []
    for l in project.languages:
        page, rtl, _ = text.LANGUAGES.get(l.tag, (0, 0, "")) if not l.keep else (0, 0, "")
        languages.append((l.tag, page, rtl, title_numbers(project).get(l.tag, 0)))
    return exe.patch(data, languages, font.sets(project.heights), [s.strikes for s in font.SLOTS.values()],
                     project.subtitle_color, trailer)


def original(game, name):
    """Original version of a game file, also after an installation."""
    game = Path(game)
    saved = game / BACKUP / name
    return saved if saved.exists() else game / name


def build(game, project):
    """({relative path: new contents}, Report)"""
    game, report, result = Path(game), Report(), {}
    if not (game / EXE).exists() or not (game / GLOBAL).exists():
        raise BuildError(f"{game} is not the folder of the game")
    all_blocks = []
    for path in sorted((game / "Data/Game").glob("*/*.scw")):
        name = path.relative_to(game).as_posix()
        data, blocks = level_file(original(game, name).read_bytes(), project, path.stem.lower(), report)
        all_blocks += blocks
        if data:
            result[name] = data
    if report.errors:
        raise BuildError("\n".join(report.errors))
    result[GLOBAL] = global_file(original(game, GLOBAL).read_bytes(), project, report, all_blocks)
    result[LOAD_ONCE] = language_list(original(game, LOAD_ONCE).read_bytes(), project)
    trailer = any((game / "Data/Movies").glob("rts_trailer.*"))
    result[EXE] = patched_exe(original(game, EXE).read_bytes(), project, trailer)
    if report.errors:
        raise BuildError("\n".join(report.errors))
    return result, report
