"""Names and order of the exported voice lines: folders in the order of the story, and in each one a
folder for the opening film, the battle (by speaker) and the closing film.

    00_HelmsDeep/1_Cinematic_Intro/000_Gandalf__hel01_20000002.wav

The end of the name, <level>_<id>, is what the build needs to put a recording into the game (voice.py).
The game splits into three paths after Helm's Deep, here they follow each other: wizard, king, hobbits.
"""
import csv
from pathlib import Path

LEVELS = {  # in the order of the story, by the conditions that open the levels ("...LockDesc")
    "hel01": "HelmsDeep",
    "ise01": "RoadToIsengard", "min00": "MinasTirith_Wall", "min04": "MinasTirith_Courtyard",
    "pat01": "PathsOfTheDead", "pat02": "KingOfTheDead", "pat03": "PathsOfTheDead_Escape",
    "min02": "SouthernGate", "pel02": "PelennorFields",
    "osg01": "EscapeFromOsgiliath", "she01": "ShelobsLair", "cir00": "CirithUngol",
    "bla01": "BlackGate", "cra01": "CrackOfDoom",
    "pal01": "Bonus_Palantir", "fro03": "Bonus_Interviews",
}
ELSEWHERE = {"helmfmv3": "hel01"}  # stored with the menus, leads from Helm's Deep to the three paths
ENDINGS = {"helmfmv2", "helmfmv3", "isenfmv2", "mtydfmv2", "pat1fmv2", "osgifmv2", "gatefmv2", "endfmv1"}
SPEAKERS = {
    "Ґендальф": "Gandalf", "Араґорн": "Aragorn", "Леґолас": "Legolas", "Ґімлі": "Gimli", "Фродо": "Frodo", "Сем": "Sam",
    "Ґолум": "Gollum", "Меррі": "Merry", "Піпін": "Pippin", "Меррі або Піпін": "MerryOrPippin", "Фарамир": "Faramir",
    "Деревобород": "Treebeard", "Саруман": "Saruman", "Король мертвих": "KingOfTheDead", "Назґул": "Nazgul",
    "Речник Саурона": "MouthOfSauron", "Теоден": "Theoden", "Еовін або Меррі": "EowynOrMerry", "Еомер": "Eomer",
    "Денетор": "Denethor", "Ґаладріель": "Galadriel", "Елронд": "Elrond", "орки": "Orcs", "урук-хаї": "UrukHai",
    "урук-хай": "UrukHai", "гарадрими": "Haradrim", "солдати Ґондору": "GondorSoldiers",
    "солдати Ґондору та орки": "GondorSoldiersAndOrcs", "солдати Рогану й Ґондору": "RohanAndGondorSoldiers",
    "інтерв’ю: Енді Серкіс (Ґолум)": "AndySerkis", "інтерв’ю: Домінік Монаган (Меррі)": "DominicMonaghan",
    "інтерв’ю: актори хобітів": "HobbitActors", "інтерв’ю: Шон Астін (Сем)": "SeanAstin",
    "інтерв’ю: Девід Венем (Фарамир)": "DavidWenham", "інтерв’ю: Крістофер Лі (Саруман)": "ChristopherLee",
    "інтерв’ю: Біллі Бойд (Піпін)": "BillyBoyd", "інтерв’ю: Елайджа Вуд (Фродо)": "ElijahWood",
    "інтерв’ю: Ієн Маккеллен (Ґендальф)": "IanMcKellen", "": "Unknown",
}
HEADER = ["level", "id", "speaker", "where", "second of the film", "seconds available", "text", "original (recognised)", "file"]


def speaker(name):
    """English name for speakers.json; "?" at the end: not certain."""
    return SPEAKERS.get(name.rstrip("?"), "Unknown") + ("?" if name.endswith("?") and name != "?" else "")


def names(rows):
    """Rows (level, id, speaker, where, second, ...) -> [(row, "level/part/name.wav")] in the order of the story."""
    folders, order = {}, list(LEVELS)
    for row in rows:
        level, film, who = ELSEWHERE.get(row[3], row[0]), row[3], speaker(row[2]).rstrip("?")
        if level == "fro03":
            part = f"Interview_{who}_{film[-1]}"
        else:
            part = ("2_Battle" if film == "battle" else "4_Cinematic_ThreePaths" if film in ELSEWHERE else
                    "3_Cinematic_Ending" if film in ENDINGS else "1_Cinematic_Intro")
        folders.setdefault((order.index(level), part), []).append((row, who))
    result = []
    for (level, part), lines in sorted(folders.items()):
        first = {}
        for row, who in lines:  # speakers of the battle in the order of their first line
            first[who] = min(first.get(who, "z"), row[1])
        lines.sort(key=lambda x: (0, first[x[1]], x[1], x[0][1]) if x[0][3] == "battle" else (float(x[0][4]), "", "", x[0][1]))
        for n, (row, who) in enumerate(lines):
            result.append((row, f"{level:02}_{LEVELS[order[level]]}/{part}/{n:03}_{who}__{row[0]}_{row[1]}.wav"))
    return result


def arrange(out, rows):
    """Gives <out>/<level>/<id>.wav their names and writes voices.csv."""
    out, named = Path(out), names(rows)
    assert len({n for _, n in named}) == len(named)
    with open(out / "voices.csv", "w", encoding="utf-8-sig", newline="") as f:
        table = csv.writer(f, delimiter=";")
        table.writerow(HEADER)
        table.writerows([*row[:2], speaker(row[2]), *row[3:], name] for row, name in named)
    for row, name in named:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / row[0] / f"{row[1]}.wav").replace(out / name)
    for level in {row[0] for row in rows}:
        if (out / level).is_dir() and not any((out / level).iterdir()):
            (out / level).rmdir()
