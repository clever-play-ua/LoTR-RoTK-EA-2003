"""Characters <-> bytes for the patched text renderer (see tools/textpatch.asm).

Every language has a page of 128 characters written as single bytes 80h..FFh.
Characters of other pages are written as <page number><byte>.
"""
import functools
import unicodedata
from pathlib import Path

UKR, TUR, VIE, THA, ARA, MISC = 1, 2, 3, 4, 5, 6
KOR = (7, 8, 0x0B, 0x0C, 0x0E, *range(0x10, 0x1E))
LATIN2 = 0x1F  # Czech, Polish, Slovak, Hungarian
PAGE0 = 0x1E  # prefix that selects the original font page
BREAK = 0x0F  # zero-width line break opportunity
ZWSP = "\u200b"
ORNAMENTS = "£¥"  # pictures of the original font page, not currency signs

# tag: (page, right to left, name shown in the language menu)
LANGUAGES = {
    "UKR": (UKR, 0, "UK - Ukrainian - Українська"),
    "RUS": (UKR, 0, "RU - Russian - Русский"),  # the page holds all of cp1251
    "CZE": (LATIN2, 0, "CS - Czech - Čeština"),
    "IND": (TUR, 0, "ID - Indonesian - Bahasa Indonesia"),
    "TUR": (TUR, 0, "TR - Turkish - Türkçe"),
    "VIE": (VIE, 0, "VI - Vietnamese - Tiếng Việt"),
    "THA": (THA, 0, "TH - Thai - ไทย"),
    "ARA": (ARA, 1, "AR - Arabic - العربية"),
    "KOR": (KOR[0], 0, "KO - Korean - 한국어"),
}
# "language" in every one, for the entry of the main menu
LANGUAGE_WORDS = {"UKR": "Мова", "RUS": "Язык", "CZE": "Jazyk", "IND": "Bahasa", "TUR": "Dil", "VIE": "Ngôn ngữ",
                  "THA": "ภาษา", "ARA": "اللغة", "KOR": "언어"}


class TextError(Exception):
    pass


def _codepage(name):
    return [bytes((b,)).decode(name, "ignore") or None for b in range(0x80, 0x100)]


def _vietnamese():
    low = ("àáảãạăằắẳẵặâầấẩẫậ" "èéẻẽẹêềếểễệ" "ìíỉĩị" "òóỏõọôồốổỗộơờớởỡợ" "ùúủũụưừứửữự" "ỳýỷỹỵ" "đ")
    rare = "ỴỶỸẴẲỠ"
    return list(low) + [c for c in low.upper() if c not in rare], list(rare)


# Thai marks change place with the letter they sit on; these are the variants in
# the private use codes that Windows fonts used for the same purpose.
_THAI_LEFT = {"ิ": "\uf701", "ี": "\uf702", "ึ": "\uf703", "ื": "\uf704", "ั": "\uf710", "ํ": "\uf711", "็": "\uf712",
              "่": "\uf713", "้": "\uf714", "๊": "\uf715", "๋": "\uf716", "์": "\uf717"}
_THAI_LOW_LEFT = {"่": "\uf705", "้": "\uf706", "๊": "\uf707", "๋": "\uf708", "์": "\uf709"}
_THAI_LOW = {"่": "\uf70a", "้": "\uf70b", "๊": "\uf70c", "๋": "\uf70d", "์": "\uf70e",
             "ุ": "\uf718", "ู": "\uf719", "ฺ": "\uf71a"}
_THAI_BARE = {"ฐ": "\uf700", "ญ": "\uf70f"}
THAI_VARIANTS = {v: (kind, k) for kind, table in (("left", _THAI_LEFT), ("low left", _THAI_LOW_LEFT),
                                                 ("low", _THAI_LOW), ("bare", _THAI_BARE))
                 for k, v in table.items()}
_THAI_ABOVE, _THAI_BELOW, _THAI_TONE = set("ัิีึื็ํ"), set("ฺุู"), set("่้๊๋์")


def _thai():
    page = [c if c and c >= "\u0e00" else None for c in _codepage("tis-620")]
    free = [i for i, c in enumerate(page) if c is None]
    for i, c in zip(free, THAI_VARIANTS):
        page[i] = c
    return page


def _arabic_forms():
    """{letter or ligature: {"isolated"|"final"|"initial"|"medial": presentation form}}"""
    forms = {}
    for cp in (*range(0xFB50, 0xFBFF + 1), *range(0xFE80, 0xFEFC + 1)):
        parts = unicodedata.decomposition(chr(cp)).split()
        if parts and parts[0].startswith("<") and " " not in parts[1:]:
            base = "".join(chr(int(x, 16)) for x in parts[1:])
            forms.setdefault(base, {}).setdefault(parts[0][1:-1], chr(cp))
    return forms


ARABIC = _arabic_forms()
_PERSIAN = "پچژکگی"


@functools.lru_cache(None)
def pages():
    """{page number: list of 128 characters or None}"""
    viet, viet_rare = _vietnamese()
    misc = ["ـ"] + [f for c in _PERSIAN for f in ARABIC[c].values()]
    misc = misc + [None] * (64 - len(misc)) + viet_rare + list("₫₺₴•…“”‘’–—«»©®™°")
    hangul = [bytes((a, b)).decode("euc_kr") for a in range(0xB0, 0xC9) for b in range(0xA1, 0xFF)]
    hangul += list("、。·「」『』〈〉《》～！？，．：；（）")
    result = {UKR: _codepage("cp1251"), TUR: _codepage("cp1254"), VIE: viet, THA: _thai(), LATIN2: _codepage("cp1250"),
              ARA: [chr(c) for c in range(0xFE80, 0xFEFD)] + list("،؛؟"), MISC: misc}
    for i, p in enumerate(KOR):
        result[p] = hangul[128 * i:128 * i + 128]
    for p, chars in result.items():
        assert len(chars) <= 128, p
        chars += [None] * (128 - len(chars))
    return result


@functools.lru_cache(None)
def _codes():
    table = {}
    for page, chars in pages().items():
        for i, c in enumerate(chars):
            if c and c not in "\x98\xa0\xad":
                table.setdefault(c, []).append((page, 0x80 + i))
    return table


def char_of(code):
    """Character of glyph code page<<8|byte, None if unassigned."""
    return pages().get(code >> 8, [None] * 128)[(code & 0xFF) - 0x80]


# ---- shaping ----------------------------------------------------------------


def shape_arabic(s):
    s = unicodedata.normalize("NFC", s)
    s = "".join(str(unicodedata.digit(c)) if "٠" <= c <= "٩" or "۰" <= c <= "۹" else c
                for c in s if not unicodedata.combining(c))
    letters, i = [], 0
    while i < len(s):  # lam + alef is always written as one sign
        n = 2 if s[i] == "ل" and s[i:i + 2] in ARABIC else 1
        letters.append(s[i:i + n])
        i += n

    def joins_next(c):
        return c == "ـ" or "initial" in ARABIC.get(c, ())

    def joins_prev(c):
        return c == "ـ" or "final" in ARABIC.get(c, ())

    out = []
    for i, c in enumerate(letters):
        forms = ARABIC.get(c)
        if not forms:
            out.append(c)
            continue
        before = i > 0 and joins_next(letters[i - 1]) and joins_prev(c)
        after = i + 1 < len(letters) and joins_next(c) and joins_prev(letters[i + 1])
        out.append(forms[("isolated", "initial", "final", "medial")[2 * before + after]])
    return "".join(out)


def _is_rtl(c):
    return "\ufb50" <= c <= "\ufefc" or c in "ـ،؛؟"


def visual_order(line):
    """The reordering done by the patch for right-to-left languages."""
    if not any(map(_is_rtl, line)):
        return line
    ltr = [not _is_rtl(c) and (c.isalnum() if c < "\x80" else True) for c in line]
    out, i = [], 0
    while i < len(line):
        if ltr[i]:
            end = j = i
            while j < len(line) and not _is_rtl(line[j]):
                j += 1
                if ltr[j - 1]:
                    end = j
            out.append(line[i:end])
            i = end
        else:
            out.append({"(": ")", ")": "(", "[": "]", "]": "["}.get(line[i], line[i]))
            i += 1
    return "".join(reversed(out))


def _inside_ltr(line):
    """Right-to-left words in a line that begins with Latin letters keep their place, only their letters turn."""
    first = next((c for c in line if c.isalpha()), "")
    if not first or _is_rtl(first):
        return visual_order(line)
    at = [i for i, c in enumerate(line) if _is_rtl(c)]
    return line[:at[0]] + visual_order(line[at[0]:at[-1] + 1]) + line[at[-1] + 1:] if at else line


def shape_thai(s):
    s = s.replace("ำ", "ํา")
    for tone in _THAI_TONE:
        s = s.replace(tone + "ํา", "ํ" + tone + "า")
    out, above, below = [], 3, 0  # above: 0 plain letter, 1 tall letter, 2 tall + mark, 3 done
    for c in s:
        if "ก" <= c <= "ฮ":
            above = 1 if c in "ปฝฟฬ" else 0
            below = 1 if c in _THAI_BARE else 2 if c in "ฎฏ" else 0
        elif c in _THAI_BELOW:
            if below == 1:
                out[-1] = _THAI_BARE.get(out[-1], out[-1])
            elif below == 2:
                c = _THAI_LOW[c]
        elif c in _THAI_ABOVE:
            if above == 1:
                c = _THAI_LEFT[c]
            above = 2 if above == 1 else 3
        elif c in _THAI_TONE:
            table = {0: _THAI_LOW, 1: _THAI_LOW_LEFT, 2: _THAI_LEFT}.get(above, {})
            c = table.get(c, c)
            above = 2 if above == 1 else 3
        out.append(c)
    return "".join(out)


def _has(s, first, last):
    return any(first <= c <= last for c in s)


@functools.lru_cache(None)
def _thai_words():
    """The dictionary of pythainlp with the names from thai_names.txt."""
    from pythainlp.corpus import thai_words
    from pythainlp.util import dict_trie
    names = (Path(__file__).parent / "thai_names.txt").read_text("utf-8").split("\n")
    return dict_trie(set(thai_words()) | {n.strip() for n in names if n.strip() and n[0] != "#"})


def add_thai_breaks(s):
    """Mark word borders if pythainlp is installed; translators can also type U+200B."""
    if ZWSP in s:
        return s
    try:
        from pythainlp.tokenize import word_tokenize
    except ImportError:
        return s
    words = word_tokenize(s, custom_dict=_thai_words(), keep_whitespace=True)
    return "".join(w if i == 0 or w.isspace() or words[i - 1].isspace() else ZWSP + w for i, w in enumerate(words))


def prepare(s, tag):
    """Unicode text -> the characters that are stored for language `tag`."""
    s = unicodedata.normalize("NFC", s)
    if _has(s, "\u0600", "\u06ff"):
        s = shape_arabic(s)
        if not LANGUAGES.get(tag, (0, 0))[1]:  # the renderer will not reorder it
            s = "\n".join(map(_inside_ltr, s.split("\n")))
    if _has(s, "\u0e00", "\u0e7f"):
        s = shape_thai(add_thai_breaks(s))
    return s


# ---- bytes ------------------------------------------------------------------


def encode(s, tag, base="cp1252"):
    """Text for language `tag`.  `base` is the code page of the original font."""
    page = LANGUAGES.get(tag, (0,))[0]
    out, bad = bytearray(), []
    for c in prepare(s, tag):
        if c == ZWSP:
            out.append(BREAK)
            continue
        if c >= "\x80" and out[-2:] in (b"%s", b"%c"):
            out.append(BREAK)  # ROTK Fix may put a button picture (10h..1Fh) here; it is no prefix
        if c < "\x80":
            if c < " " and c != "\n":
                raise TextError(f"control character {c!r} in {s!r}")
            out.append(ord(c))
            continue
        if c == "\xa0":
            out.append(0x20)
            continue
        if c in ORNAMENTS:
            out += bytes((PAGE0, ord(c)) if page else (ord(c),))
            continue
        codes = _codes().get(c, [])
        own = [b for p, b in codes if p == page]
        if own:
            out.append(own[0])
            continue
        old = c.encode(base, "ignore")
        if old and not page:
            out += old
        elif codes:
            out += bytes(codes[0])
        else:
            bad.append(c)
    if bad:
        raise TextError(f"{tag}: no code for {' '.join(f'{c} (U+{ord(c):04X})' for c in dict.fromkeys(bad))} in {s!r}")
    return bytes(out)


def glyph_codes(data, tag):
    """Glyph codes used by encoded text (the same walk as in the patch)."""
    page, codes, i = LANGUAGES.get(tag, (0,))[0], set(), 0
    while i < len(data):
        b = data[i]
        if b >= 0x80:
            codes.add(page << 8 | b)
        elif b < 0x20:
            if b not in (9, 10, 13, BREAK, 0x1F) and i + 1 < len(data) and data[i + 1] >= 0x80:
                codes.add((0 if b == PAGE0 else b) << 8 | data[i + 1])
                i += 1
        else:
            codes.add(b)
        i += 1
    return codes
