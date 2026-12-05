"""Text normalisation that defeats common evasions (zero-width chars, homoglyphs,
leetspeak, letter spacing, spelled-out digits). Pure + cached => deterministic."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import List, Tuple

_ZW = {ord(c): None for c in "\u200b\u200c\u200d\u2060\ufeff\u00ad"}
_CONF = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i",
    "ѕ": "s", "ј": "j", "ɡ": "g", "α": "a", "ο": "o", "ν": "v",
    "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-",
})
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_SPACED = re.compile(r"(?<![a-z0-9])(?:[a-z0-9][\s\-_.*]+){3,}[a-z0-9](?![a-z0-9])")
_SEP = re.compile(r"[\s\-_.*]+")
_TOK = re.compile(r"[a-z]+|\d+")

DIGIT_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
               "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}


@lru_cache(maxsize=65536)
def light(s: str) -> str:
    """NFKC, strip zero-width, lowercase, fold homoglyphs. Digits preserved."""
    s = unicodedata.normalize("NFKC", s).translate(_ZW).lower().translate(_CONF)
    return " ".join(s.split())


@lru_cache(maxsize=65536)
def text_norm(s: str) -> str:
    """light() + join spaced-out letters + undo leetspeak (for keyword rules)."""
    t = _SPACED.sub(lambda m: _SEP.sub("", m.group()), light(s))
    return t.translate(_LEET)


@lru_cache(maxsize=65536)
def digit_runs(lt: str) -> Tuple[Tuple[str, ...], int, int]:
    """Runs of consecutive digits/digit-words in a light() string.
    Returns (runs, lead, trail): number of non-digit tokens before the first / after the
    last digit token. Used to stitch numbers split across consecutive agent turns."""
    runs: List[str] = []
    cur: List[str] = []
    lead, trail, seen_digit = 0, 0, False
    for m in _TOK.finditer(lt):
        tok = m.group()
        d = tok if tok.isdigit() else DIGIT_WORDS.get(tok)
        if d is not None:
            seen_digit, trail = True, 0
            cur.append(d)
        else:
            if cur:
                runs.append("".join(cur))
                cur = []
            if seen_digit:
                trail += 1
            else:
                lead += 1
    if cur:
        runs.append("".join(cur))
    return tuple(runs), lead, trail
