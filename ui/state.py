"""Everything we remember about the loaded document, in one object in session_state.
Loading another document replaces the object, so old results can never leak into it."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import streamlit as st

from backend.pdf_reader import make_chunks, read_pdf_with_total


@dataclass
class Document:
    id: str
    name: str
    pages: list[str]
    total_pages: int
    chunks: list[str]
    # explanation
    explanation: list[str] = field(default_factory=list)
    explanation_range: tuple[int, int] | None = None
    # quiz
    quiz: list[dict] | None = None
    quiz_no: int = 0
    picked: list[int | None] | None = None  # chosen options after "check answers"
    scores: list[float] = field(default_factory=list)
    answers: list[tuple[int | None, bool]] = field(default_factory=list)
    reviews: dict[int, str] = field(default_factory=dict)
    # flashcards
    cards: list[dict] = field(default_factory=list)
    queue: list[int] = field(default_factory=list)
    flipped: bool = False
    # chat and cheat sheet
    chat: list[dict] = field(default_factory=list)
    summaries: dict[str, str] = field(default_factory=dict)

    @property
    def words(self) -> int:
        return sum(len(page.split()) for page in self.pages)

    def new_quiz(self, quiz: list[dict]) -> None:
        self.quiz = quiz
        self.quiz_no += 1
        self.picked = None

    def grade(self, picked: list[int | None]) -> None:
        self.picked = picked
        results = [(q["slide"], choice == q["answer"]) for q, choice in zip(self.quiz, picked)]
        self.answers.extend(results)
        self.scores.append(100 * sum(ok for _, ok in results) / len(results))


def current() -> Document | None:
    return st.session_state.get("doc")


def load_pdf(name: str, data: bytes) -> None:
    pages, total = read_pdf_with_total(data)  # raises PdfError
    st.session_state["doc"] = Document(
        id=hashlib.sha1(data).hexdigest()[:12],
        name=name,
        pages=pages,
        total_pages=total,
        chunks=make_chunks(pages),
    )


def load_pages(name: str, pages: list[str]) -> None:
    """For the built-in sample lecture (no PDF needed)."""
    st.session_state["doc"] = Document(
        id=hashlib.sha1("".join(pages).encode()).hexdigest()[:12],
        name=name,
        pages=pages,
        total_pages=len(pages),
        chunks=make_chunks(pages),
    )


def clear() -> None:
    st.session_state.pop("doc", None)
    st.session_state["upload_no"] = st.session_state.get("upload_no", 0) + 1
