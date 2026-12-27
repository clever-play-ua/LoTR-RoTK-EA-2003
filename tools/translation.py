"""Work files for a translator, and a quick check of a translation (no game needed).

    python tools/translation.py source --game DIR    write localization/translations/source/
    python tools/translation.py check TAG            check and collect translations/TAG/*.tsv
    python tools/translation.py terms TAG            is every name and term translated the same way?
    python tools/translation.py both TAG FILE        source and translation side by side
    python tools/translation.py width TAG            menu texts that may not fit on the screen

A translator gets menu_N.tsv and speech_N.tsv from the source folder and writes files of the
same name with two columns, number and translation, into translations/TAG.  `check` lists the
mistakes and writes menu.json and levels.json there, which a project file can use.

source/terms.json has the terms (name: regular expression for the Ukrainian text).  `terms` compares
with translations/TAG/terms.tsv: name<tab>form|form..., the beginnings of words or parts of them
that a translation of this term contains.  It lists all lines with the term and none of its forms.
"""
import argparse
import functools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rotk import build, scw, subs, subt, text  # noqa: E402

FOLDER = ROOT / "localization/translations"
SOURCE = FOLDER / "source"
ROWS = 160  # of a work file


def _read(path):
    return json.loads(path.read_text("utf-8-sig"))


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")


def _base(game):
    """The original bytes of all texts: {"menu": {id: hex}, "levels": {level/key: hex}}"""
    result = {"menu": {}, "levels": {}}
    names = [build.GLOBAL] + [p.relative_to(game).as_posix() for p in sorted((game / "Data/Game").glob("*/*.scw"))]
    for name in names:
        container, level = scw.Scw.load(build.original(game, name)), Path(name).stem.lower()
        for r in (r for kind in ("subT", "subF") for r in container.find(kind) if subt.is_text(r.data)):
            for key, value in subt.parse(r.data)[0].texts.items():
                if name == build.GLOBAL:
                    result["menu"][key.decode("ascii")] = value.hex()
                else:
                    result["levels"][f"{level}/{key:08x}"] = value.hex()
    return result


def cmd_source(args):
    SOURCE.mkdir(parents=True, exist_ok=True)
    _write(SOURCE / "base.json", _base(Path(args.game)))
    speakers = _read(ROOT / "localization/speakers.json")
    english = dict(line.split("\t", 1) for line in Path(args.english).read_text("utf-8").splitlines())
    numbers, menu, speech = {}, {}, []
    for e in _read(ROOT / "localization/lotr_strings.json"):
        menu.setdefault((e["ua"], e["string"]), []).append(e["id"])
    rows = []
    for (ua, ru), ids in menu.items():
        n = f"m{len(numbers) + 1}"
        numbers[n] = ids
        rows.append([n, ids[0], ua, ru])
    for e in _read(ROOT / "localization/lotr_level_strings.json"):
        id = e["ids"][0]
        n = f"s{len(speech) + 1}"
        numbers[n] = e["ids"]
        who = next(filter(None, (speakers.get(id), speakers.get(id[:-2]), speakers.get(id[:-4]))), "")
        speech.append([n, id, who, next((english[i] for i in e["ids"] if english.get(i)), ""), e["ua"], e["string"]])
    _write(SOURCE / "numbers.json", numbers)
    films = [row for row in speech if "/20" in row[1]]
    with open(SOURCE / "films.tsv", "w", encoding="utf-8", newline="") as f:
        f.writelines("\t".join(c.replace("\n", "\\n") for c in row) + "\n" for row in films)
    for kind, table, head in (("menu", rows, ["n", "id", "ukrainian", "russian"]),
                              ("speech", speech, ["n", "id", "speaker", "english", "ukrainian", "russian"])):
        for i in range(0, len(table), ROWS):
            with open(SOURCE / f"{kind}_{i // ROWS + 1}.tsv", "w", encoding="utf-8", newline="") as f:
                f.write("\t".join(head) + "\n")
                for row in table[i:i + ROWS]:
                    f.write("\t".join(c.replace("\n", "\\n") for c in row) + "\n")
    print(f"{len(rows)} menu texts, {len(speech)} lines of speech")


def _translated(folder):
    """{number: translation}"""
    result = {}
    for path in sorted(folder.glob("*.tsv")):
        for line in path.read_text("utf-8-sig").splitlines() if path.name != "terms.tsv" else ():
            n, _, value = line.partition("\t")
            result[n] = value.strip()
    return result


def cmd_terms(args):
    folder = FOLDER / args.tag.upper()
    got, forms, source = _translated(folder), {}, {}
    for line in (folder / "terms.tsv").read_text("utf-8-sig").splitlines():
        name, _, value = line.partition("\t")
        forms[name] = [f.strip().casefold() for f in value.split("|") if f.strip()]
    for path in [*SOURCE.glob("menu_*.tsv"), *SOURCE.glob("speech_*.tsv")]:
        for line in path.read_text("utf-8").splitlines()[1:]:
            cells = line.split("\t")
            source[cells[0]] = cells[-2]
    wrong = 0
    for name, pattern in _read(SOURCE / "terms.json").items():
        rows = [n for n in source if re.search(pattern, source[n]) and n in got]
        if not rows:
            continue
        if not forms.get(name):
            print(f"{name}: no form in terms.tsv, used in {len(rows)} texts, e.g. {rows[0]} {got[rows[0]]!r}")
            continue
        for n in rows:
            if not any(f in got[n].casefold() for f in forms[name]):
                wrong += 1
                print(f"{n}  {name} ({'|'.join(forms[name])}): {source[n]!r} -> {got[n]!r}")
    names = {source[n]: n for n in source if n[0] == "m"}
    for n in sorted(source, key=lambda n: (n[0], int(n[1:]))):
        for name in re.findall("«([^»]+)»", source[n]) if n in got else ():
            if name in names and got.get(names[name], "").casefold() not in got[n].casefold():
                wrong += 1
                print(f"{n}  names the text {names[name]} {got.get(names[name])!r}, but says {got[n]!r}")
    print(f"{args.tag.upper()}: {wrong} lines without the chosen form of a term")


def cmd_both(args):
    got = _translated(FOLDER / args.tag.upper())
    for line in (SOURCE / f"{args.file}.tsv").read_text("utf-8").splitlines():
        cells = line.split("\t")
        if cells[0] in got:
            print(*[c for c in cells[:-1] if c], got[cells[0]], sep=" | ")


def cmd_width(args):
    """Menu texts that are much wider than the Ukrainian ones, which fit."""
    from rotk import font
    project = build.load_project(ROOT / f"localization/project_{args.tag.lower()}.json")
    got, rows = _translated(FOLDER / args.tag.upper()), []

    @functools.lru_cache(None)
    def advance(c):
        glyph = font.draw(project.faces, c, 30)
        return glyph.advance if glyph else 0

    def width(s, tag):
        return max(sum(map(advance, line)) for line in text.prepare(s, tag).replace("\u200b", "").split("\n"))

    for path in SOURCE.glob("menu_*.tsv"):
        for line in path.read_text("utf-8").splitlines()[1:]:
            n, id, ukrainian, russian = line.split("\t")
            if n in got and ukrainian.strip():
                old = max(width(ukrainian.replace("\\n", "\n"), "UKR"), width(russian.replace("\\n", "\n"), "UKR"))
                new = width(got[n].replace("\\n", "\n"), args.tag.upper())
                if new > 1.15 * old + 25:
                    rows.append((new / old, n, id, ukrainian, got[n]))
    for ratio, n, id, ukrainian, value in sorted(rows, reverse=True):
        print(f"{n}  {ratio:.2f} times as wide  {id}: {ukrainian!r} -> {value!r}")
    print(f"{args.tag.upper()}: {len(rows)} wide menu texts")


def cmd_check(args):
    tag, folder, numbers = args.tag.upper(), FOLDER / args.tag.upper(), _read(SOURCE / "numbers.json")
    base = _read(SOURCE / "base.json")
    blank = {n for n, ids in numbers.items() if ids[0] in base["menu"] and not bytes.fromhex(base["menu"][ids[0]]).strip()}
    got, errors = {}, []
    for path in sorted(p for p in folder.glob("*.tsv") if p.name != "terms.tsv"):
        for i, line in enumerate(path.read_text("utf-8-sig").splitlines(), 1):
            n, _, value = line.partition("\t")
            if n == "n" or not line.strip():
                continue
            if n in blank:
                continue
            if n not in numbers or not value.strip():
                errors.append(f"{path.name}:{i}: expected NUMBER<tab>TRANSLATION, got {line[:60]!r}")
            else:
                got[n] = value.strip().replace("\\n", "\n") if value.strip() != "\\" else "\\"
    got.update((n, " ") for n in blank)
    language = build.Language(tag, text.LANGUAGES[tag][2])
    for n, value in got.items():
        for id in numbers[n]:
            (language.menu if n[0] == "m" else language.levels)[id] = value
    project, report = build.Project([language], []), build.Report()
    menu = [subt.Block(tag, {k.encode(): bytes.fromhex(v) for k, v in base["menu"].items() if k in language.menu})]
    build.menu_blocks(menu, project, report)
    levels = {}
    for id, value in base["levels"].items():
        if id in language.levels:
            levels.setdefault(id.split("/")[0], {})[int(id.split("/")[1], 16)] = bytes.fromhex(value)
    for level, texts in levels.items():
        build.level_blocks([subt.Block(tag, texts)], project, level, report)
    back = {id: n for n, ids in numbers.items() for id in ids}
    for line in report.errors:
        words = line.replace(":", " ").split()
        errors.append(next((back[w] + " " for w in words if w in back), "") + line)
    for n in got:
        if n[0] != "s":
            continue
        new = len(subs.plain(text.encode(got[n], tag, "cp1252"))) if not any(n in e for e in errors) else 0
        old = max(len(subs.plain(bytes.fromhex(base["levels"][i]))) for i in numbers[n] if i in base["levels"])
        if new > 1.6 * old + 12:
            errors.append(f"{n}: {new} bytes, the original has {old}: make it shorter")
    missing = [n for n in numbers if n not in got and n not in blank]
    _write(folder / "menu.json", [{"id": k, "text": v} for k, v in language.menu.items()])
    _write(folder / "levels.json", [{"ids": numbers[n], "text": got[n]} for n in got if n[0] == "s"])
    print(*errors[:40], sep="\n")
    print(f"{tag}: {len(got)} of {len(numbers)} texts, {len(errors)} mistakes; missing: {' '.join(missing[:12])}"
          + (" ..." if len(missing) > 12 else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("source")
    p.add_argument("--game", required=True)
    p.add_argument("--english", default=ROOT / "localization/english.tsv", help="tsv file: level/key, the English line")
    p.set_defaults(run=cmd_source)
    p = commands.add_parser("check")
    p.add_argument("tag")
    p.set_defaults(run=cmd_check)
    p = commands.add_parser("terms")
    p.add_argument("tag")
    p.set_defaults(run=cmd_terms)
    p = commands.add_parser("both")
    p.add_argument("tag")
    p.add_argument("file", help="menu_1, speech_3, films ...")
    p.set_defaults(run=cmd_both)
    p = commands.add_parser("width")
    p.add_argument("tag")
    p.set_defaults(run=cmd_width)
    args = parser.parse_args()
    args.run(args)
