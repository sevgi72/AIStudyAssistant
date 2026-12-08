"""Tests for the study features and for bugs that were fixed. No real AI calls."""
import json

import pytest

from backend import ai_client, config
from backend.ai_client import AIError
from backend.pdf_reader import chunks_for_range, make_chunks, read_pdf, read_pdf_with_total
from backend.retrieval import find_relevant_chunks
from backend.study_tools import (cited_slides, flashcards_csv, highlight, mastery, parse_explanation,
                                 search_slides, weak_slides)
from tests.test_backend_units import FakeAPIError, FakeClient, make_pdf, no_sleep  # noqa: F401


def question(slide=1, **changes):
    item = {"question": "Q?", "options": ["a", "b", "c", "d"], "answer": 2,
            "explanation_en": "en", "explanation_az": "az", "slide": slide}
    item.update(changes)
    return item


# ---------- fixed bugs ----------

def test_question_on_big_pdf_uses_keyword_search():
    """Used to crash: prompts.KEYWORDS_PROMPT did not exist."""
    pages = ["filler words " * 400] * 20 + ["deadlock happens when processes wait " * 20]
    chunks = make_chunks(pages)
    assert sum(len(c) for c in chunks) > config.FULL_TEXT_LIMIT
    fake = FakeClient(["deadlock waiting", "It happens when..."])
    ai_client.set_client(fake)
    assert ai_client.answer_question(chunks, "Deadlock nədir?", "Azerbaijani") == "It happens when..."
    assert "--- Slide 21 ---" in fake.models.prompts[1]


def test_follow_up_question_sends_history():
    fake = FakeClient(["because"])
    ai_client.set_client(fake)
    ai_client.answer_question(["text"], "why?", history=[("What is a stack?", "A LIFO list.")])
    assert "What is a stack?" in fake.models.prompts[0]


def test_long_range_is_never_cut(monkeypatch):
    """Used to explain only the first 8 pieces and drop the other slides silently."""
    monkeypatch.setattr(config, "MAX_EXPLAIN_CHUNKS", 8)
    pages = [f"slide {i} " + "word " * 400 for i in range(1, 16)]
    chunks = chunks_for_range(pages, 1, 15)
    assert len(chunks) <= 8
    assert all(f"--- Slide {i} ---" in "".join(chunks) for i in range(1, 16))


def test_long_page_is_not_cut_inside_a_word():
    chunks = make_chunks(["alphabet " * 300], max_chars=500)
    assert all(set(c.split("\n", 1)[1].split()) == {"alphabet"} for c in chunks)


def test_page_total_is_reported(monkeypatch):
    monkeypatch.setattr(config, "MAX_PAGES", 2)
    pages, total = read_pdf_with_total(make_pdf(["page a text", "page b text", "page c text"]))
    assert (len(pages), total) == (2, 3)


def test_bytes_before_pdf_header_are_allowed():
    assert read_pdf(b"\xef\xbb\xbf" + make_pdf(["Some lecture text on this page"]))


def test_azerbaijani_capital_i_is_searchable():
    assert search_slides(["İnformasiya təhlükəsizliyi"], "informasiya") == [(1, 1)]
    chunks = ["something else", "İnformasiya təhlükəsizliyi"]
    assert find_relevant_chunks(chunks, "informasiya nədir?", top_k=1) == [chunks[1]]


def test_retrieval_prefers_rare_words():
    chunks = ["data data data data data", "data about deadlock", "data again"]
    assert find_relevant_chunks(chunks, "deadlock data", top_k=1) == [chunks[1]]


def test_number_inside_message_is_not_an_error_code():
    ai_client.set_client(FakeClient([ConnectionError("port 4000 closed"), "ok"]))
    assert ai_client.make_quiz(["text"]) == "ok"  # was treated as "400 bad request"


def test_explain_waits_only_between_real_calls(monkeypatch):
    monkeypatch.setattr(config, "EXPLAIN_PAUSE_SECONDS", 12)
    waits = []
    monkeypatch.setattr(ai_client.time, "sleep", waits.append)
    ai_client.set_client(FakeClient(["A", "B"]))
    list(ai_client.explain_slides_stream(["c1", "c2"]))
    assert len(waits) == 1
    list(ai_client.explain_slides_stream(["c1", "c2"]))  # saved answers
    assert len(waits) == 1


def test_rate_limit_waits_as_long_as_the_api_asks():
    assert ai_client._retry_wait(Exception("429 'retryDelay': '17s'"), 0) == 17
    assert ai_client._retry_wait(Exception("429 'retryDelay': '900s'"), 0) == config.MAX_RETRY_WAIT_SECONDS


def test_cache_has_a_limit(monkeypatch):
    monkeypatch.setattr(config, "CACHE_SIZE", 2)
    ai_client.set_client(FakeClient(["1", "2", "3"]))
    for prompt in ("a", "b", "c"):
        ai_client._ask(prompt)
    assert list(ai_client._cache) == ["b", "c"]


# ---------- quiz and flashcards ----------

def test_quiz_skips_broken_questions_and_unknown_slides():
    raw = json.dumps([question(), {"question": "broken"}, "text", question(slide=99)])
    ai_client.set_client(FakeClient([f"```json\n{raw}\n```"]))
    quiz = ai_client.make_interactive_quiz(["--- Slide 1 ---\ntext"], n=5)
    assert [q["slide"] for q in quiz] == [1, None]
    assert all(q["options"][q["answer"]] == "c" for q in quiz)


@pytest.mark.parametrize("reply", ["no json here", "[]", "[1, 2]", '[{"a": 1}]'])
def test_quiz_bad_reply(reply):
    ai_client.set_client(FakeClient([reply]))
    with pytest.raises(AIError, match="quiz"):
        ai_client.make_interactive_quiz(["text"])


def test_flashcards_remove_duplicates_and_incomplete_cards():
    card = {"term_en": "Stack", "term_az": "Stek", "definition_en": "LIFO", "definition_az": "LIFO", "slide": 1}
    raw = json.dumps([card, dict(card, term_en="stack"), {"term_en": "Queue"}])
    ai_client.set_client(FakeClient([raw]))
    assert ai_client.make_flashcards(["--- Slide 1 ---\nstack"]) == [card]


def test_flashcards_csv_keeps_azerbaijani_and_blocks_formulas():
    data = flashcards_csv([{"term_en": "=SUM(A1)", "term_az": "cəm", "definition_en": "d", "definition_az": "ə"}])
    assert data.startswith(b"\xef\xbb\xbf") and "cəm" in data.decode("utf-8-sig")
    assert "'=SUM" in data.decode("utf-8-sig")


# ---------- helpers for the UI ----------

def test_parse_explanation():
    parts = ["## Slide 2\nEnglish:\nStack.\n\nAzərbaycanca:\nStek.\n\n## Slide 3\n**English:** Q.\n**Azərbaycanca:** N."]
    assert parse_explanation(parts) == [
        {"slide": 2, "en": "Stack.", "az": "Stek."},
        {"slide": 3, "en": "Q.", "az": "N."},
    ]


@pytest.mark.parametrize("part", ["free text", "Intro\n## Slide 1\nEnglish: a\nAzərbaycanca: b", "## Slide 1\nonly"])
def test_parse_explanation_never_drops_text(part):
    assert parse_explanation([part]) == []


def test_cited_slides():
    assert cited_slides("It is LIFO.\nSource: Slides 2 and 5", total=8) == [2, 5]
    assert cited_slides("Bu LIFO-dur.\n**Mənbə:** Slayd 3", total=8) == [3]
    assert cited_slides("There are 4 types. Source: Slide 99", total=8) == []


def test_highlight_is_safe_html():
    assert highlight("<b> İnfo", "info") == "&lt;b&gt; <mark>İnfo</mark>"


def test_mastery_and_weak_slides():
    answers = [(1, False), (2, True), (1, True), (3, False), (None, False)]
    assert mastery(answers) == {1: (1, 2), 2: (1, 1), 3: (0, 1)}
    assert weak_slides(answers) == [3]


def test_slow_failure_goes_to_the_fallback_model(monkeypatch):
    clock = iter(range(0, 10_000, 100))  # every look at the clock is 100 seconds later
    monkeypatch.setattr(ai_client.time, "monotonic", lambda: next(clock))
    fake = FakeClient([FakeAPIError(504), "ok"])
    ai_client.set_client(fake)
    retries = []
    assert ai_client._ask_api("p", on_retry=lambda: retries.append(1)) == "ok"
    assert fake.models.models_used == ["main-model", "backup-model"]
    assert retries == [1]
