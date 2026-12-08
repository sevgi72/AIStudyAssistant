"""Small text helpers shared by retrieval, search and the UI. No AI calls here."""
from __future__ import annotations

import re

# str.lower() turns "İ" into "i" + a combining dot, which breaks Azerbaijani words.
# For searching we also treat "ı" and "I" as the same letter as "i".
_FOLD = str.maketrans({"İ": "i", "I": "i", "ı": "i"})

_SLIDE_MARKER = re.compile(r"^--- Slide (\d+)(?: \(part \d+\))? ---$", re.MULTILINE)


def fold(text: str) -> str:
    """Lower-case for comparing. Keeps the length of the text unchanged."""
    return "".join(c if len(c.lower()) != 1 else c.lower() for c in text.translate(_FOLD))


def slide_numbers(chunks: list[str]) -> set[int]:
    """The slide numbers that appear in the "--- Slide N ---" markers."""
    return {int(n) for chunk in chunks for n in _SLIDE_MARKER.findall(chunk)}
