"""Study features that need no AI call: reading the explanation into slides, finding
cited slides, keyword search, mastery tracking and flashcard export."""
from __future__ import annotations

import csv
import html
import io
import re

from backend.text_utils import fold

_HEADING = re.compile(r"^#{1,4}\s*\**\s*(?:Slide|Slayd)\s+(\d+).*$", re.MULTILINE | re.IGNORECASE)
_ENGLISH = re.compile(r"^[ \t]*\**[ \t]*English[ \t]*\**[ \t]*:[ \t]*\**", re.MULTILINE)
_AZERI = re.compile(r"^[ \t]*\**[ \t]*Az[əe]rbaycanca[ \t]*\**[ \t]*:[ \t]*\**", re.MULTILINE)
_SOURCE = re.compile(r"(?:Sources?|Mənbə(?:lər)?)\s*\**\s*:(.*)", re.IGNORECASE)


def parse_explanation(parts: list[str]) -> list[dict]:
    """Turn the Markdown explanation into [{"slide": 3, "en": "...", "az": "..."}].

    Returns [] if any part does not follow the expected format, so the UI can show the
    raw text instead of silently losing some of it."""
    slides: dict[int, dict] = {}
    for part in parts:
        headings = list(_HEADING.finditer(part))
        if not headings or part[: headings[0].start()].strip():
            return []
        ends = [h.start() for h in headings[1:]] + [len(part)]
        for heading, end in zip(headings, ends):
            body = part[heading.end():end].strip().removesuffix("---").strip()
            en_mark, az_mark = _ENGLISH.search(body), _AZERI.search(body)
            if not en_mark or not az_mark or az_mark.start() < en_mark.end():
                return []
            if body[: en_mark.start()].strip():
                return []
            number = int(heading.group(1))
            item = slides.setdefault(number, {"slide": number, "en": "", "az": ""})
            # a long slide can arrive in two parts: join them
            item["en"] = f"{item['en']}\n\n{body[en_mark.end():az_mark.start()].strip()}".strip()
            item["az"] = f"{item['az']}\n\n{body[az_mark.end():].strip()}".strip()
    return [slides[n] for n in sorted(slides)]


def cited_slides(answer: str, total: int) -> list[int]:
    """Slide numbers named in the "Source:" / "Mənbə:" line of an answer."""
    found: list[int] = []
    for line in _SOURCE.findall(answer or ""):
        for number in map(int, re.findall(r"\d+", line)):
            if 1 <= number <= total and number not in found:
                found.append(number)
    return found


def search_slides(pages: list[str], query: str) -> list[tuple[int, int]]:
    """(slide number, number of matches) for every slide containing the words."""
    needle = fold(query.strip())
    if not needle:
        return []
    results = []
    for number, text in enumerate(pages, start=1):
        count = fold(text).count(needle)
        if count:
            results.append((number, count))
    return results


def highlight(text: str, query: str) -> str:
    """Safe HTML of the slide text with the matches inside <mark>."""
    needle = fold(query.strip())
    if not needle:
        return html.escape(text)
    haystack = fold(text)  # same length as text, so positions are the same
    out, position = [], 0
    while (found := haystack.find(needle, position)) >= 0:
        end = found + len(needle)
        out.append(html.escape(text[position:found]))
        out.append(f"<mark>{html.escape(text[found:end])}</mark>")
        position = end
    out.append(html.escape(text[position:]))
    return "".join(out)


def mastery(answers: list[tuple[int | None, bool]]) -> dict[int, tuple[int, int]]:
    """{slide: (correct, asked)} from quiz answers."""
    result: dict[int, tuple[int, int]] = {}
    for slide, correct in answers:
        if slide is None:
            continue
        right, asked = result.get(slide, (0, 0))
        result[slide] = (right + int(correct), asked + 1)
    return result


def weak_slides(answers: list[tuple[int | None, bool]]) -> list[int]:
    """Slides whose LATEST answer was wrong (answering right later removes them)."""
    latest = {slide: correct for slide, correct in answers if slide is not None}
    return sorted(slide for slide, correct in latest.items() if not correct)


def flashcards_csv(cards: list[dict]) -> bytes:
    """CSV with a front and a back column, ready to import into Anki or Quizlet."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for card in cards:
        front = card["term_en"]
        back = f"{card['term_az']}\n{card['definition_en']}\n{card['definition_az']}"
        # a cell starting with = + - @ would be run as a formula by Excel
        writer.writerow([f"'{v}" if v[:1] in "=+-@" else v for v in (front, back)])
    return buffer.getvalue().encode("utf-8-sig")  # BOM: Excel shows ə, ş, ğ correctly
