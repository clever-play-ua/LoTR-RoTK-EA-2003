"""Timing and splitting of spoken / film subtitles, as the game does them.

A subtitle is cut into parts of at most 102 bytes that are shown one after another, and a part
into lines of at most 59 bytes; a third line is lost.  Cuts are made at the first `|`, otherwise
at the space nearest to the middle.  A part stays on screen for

    0.5 s + 0.07 s per byte + 0.2 s per `+` - 0.2 s per `~`

(the marks are counted as bytes, too, and are not shown).  `fit` gives a translation the same
duration as the original line, so translators need no marks at all.
"""
PART, LINE, LINES = 102, 59, 2
_PLUS, _MINUS = 0.27, 0.13  # seconds that one mark really changes


class SubtitleError(ValueError):
    pass


def split(s, limit):
    """The pieces the game makes of `s`."""
    out = []
    while len(s) > limit:
        at = s.find(b"|")
        if at < 0:
            middle = len(s) // 2
            for step in range(len(s)):
                at = middle + (step // 2 if step % 2 == 0 else -(step // 2) - 1)
                if at <= 1 or at >= len(s) - 2:
                    raise SubtitleError("no space to split at")
                if s[at] in b" \t\n" and s[at + 1] not in b"!?":
                    break
        if at <= 1 or at >= len(s) - 2:
            raise SubtitleError("no space to split at")
        out += split(s[:at], limit)
        s = s[at + 1:]
    return out + [s]


def plain(s):
    return s.replace(b"+", b"").replace(b"~", b"")


def plain_text(s):
    """The same for a text that is not encoded yet."""
    return s.replace("+", "").replace("~", "").replace("|", " ")


def seconds(s):
    return sum(0.5 + 0.07 * len(p) + 0.2 * (p.count(b"+") - p.count(b"~")) for p in split(s, PART))


def check(s):
    """Raise SubtitleError if a part of the subtitle would not be shown."""
    for part in split(s, PART):
        if len(split(plain(part), LINE)) > LINES:
            raise SubtitleError("a part has more than two lines")


def _marks(part, wanted):
    delta = wanted - 0.5 - 0.07 * len(part)
    n = round(delta / _PLUS) if delta > 0 else round(-delta / _MINUS)
    return part + (b"+" if delta > 0 else b"~") * min(n, PART - len(part))


def fit(s, original):
    """Encoded translation `s` with marks for the duration of the encoded line `original`."""
    wanted = seconds(original)
    parts = split(plain(s), PART)
    total = sum(map(len, parts)) or 1
    old = split(original, PART)
    each = [seconds(p) for p in old] if len(old) == len(parts) else [wanted * len(p) / total for p in parts]
    out = b"|".join(_marks(p, w) for p, w in zip(parts, each))
    check(out)
    return out
