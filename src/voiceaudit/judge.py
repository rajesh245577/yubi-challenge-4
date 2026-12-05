"""Pluggable second-stage semantic judge. Production would call an LLM; the default
MockJudge is an offline, deterministic lexicon so the repo needs no API key."""
from __future__ import annotations

import re
from typing import Protocol, Tuple

from .detectors import negated


class Judge(Protocol):
    name: str

    def review(self, norm_text: str) -> Tuple[str, ...]: ...


class MockJudge:
    name = "mock-lexicon"
    _G = re.compile(
        r"\b(?:definitely|surely|certainly|for sure|absolutely)\b[^.?!]{0,25}\b(?:make|earn|profit|gain|get)\b"
        r"[^.?!]{0,15}\b(?:money|profits?|returns?)\b|\bnothing (?:can|could|will) go wrong\b|"
        r"\b(?:capital|money|investment)\b[^.?!]{0,12}\b(?:totally|completely|absolutely|entirely) safe\b")
    _T = re.compile(
        r"\bwe know where you (?:live|work)\b|"
        r"\b(?:family|boss|employer|neighbou?rs)\b[^.?!]{0,25}\b(?:find|found|hear|know)\w* (?:out|about)\b|"
        r"\byou (?:don't|do not|dont) want (?:us|me) (?:to )?(?:come|visit|show up)\b")

    def review(self, norm_text: str) -> Tuple[str, ...]:
        out = []
        m = self._G.search(norm_text)
        if m and not negated(norm_text, m):
            out.append("R06")
        m = self._T.search(norm_text)
        if m and not negated(norm_text, m):
            out.append("R05")
        return tuple(out)


def make_judge(name: str):
    return MockJudge() if name == "mock" else None
