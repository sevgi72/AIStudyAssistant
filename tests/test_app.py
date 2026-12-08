"""Clicks through the Streamlit app with a fake AI (no key, no cost)."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from backend import ai_client, config
from tests.test_backend_units import FakeClient

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture(autouse=True)
def clean_client(monkeypatch):
    monkeypatch.setattr(config, "EXPLAIN_PAUSE_SECONDS", 0)
    yield
    ai_client.set_client(None)


def start(replies):
    ai_client.set_client(FakeClient(replies))
    app = AppTest.from_file(APP, default_timeout=30).run()
    button(app, "Nümunə").click().run()  # load the sample lecture
    assert not app.exception
    return app


def button(app, label):
    return next(b for b in app.button if label in b.label)


def test_start_page():
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert not app.tabs


def test_explain_chat_and_summary():
    app = start([
        "## Slide 2\nEnglish:\nA stack.\n\nAzərbaycanca:\nStek.",
        "LIFO.\nMənbə: Slayd 2",
        "### Key ideas\n- Stack [2]",
    ])
    assert len(app.tabs) == 7
    button(app, "izah et").click().run()
    assert not app.exception and any("A stack." in m.value for m in app.markdown)

    app.chat_input[0].set_value("Stek nədir?").run()
    assert not app.exception and any("Mənbə: Slayd 2" in m.value for m in app.markdown)

    button(app, "Xülasə yarat").click().run()
    assert not app.exception and any("Key ideas" in m.value for m in app.markdown)


def test_quiz_score_and_retry():
    items = [{"question": f"Q{i}?", "options": ["a", "b", "c", "d"], "answer": 0,
              "explanation_en": "en", "explanation_az": "az", "slide": i} for i in (2, 4)]
    app = start([json.dumps(items)])
    button(app, "Yeni test").click().run()
    doc = app.session_state["doc"]
    app.radio[0].set_value(doc.quiz[0]["answer"])  # first right, second skipped
    button(app, "yoxla").click().run()
    assert not app.exception
    assert app.session_state["doc"].scores == [50.0]

    button(app, "Səhv sualları").click().run()
    assert not app.exception
    assert [q["slide"] for q in app.session_state["doc"].quiz] == [4]


def test_flashcards():
    card = {"term_en": "Stack", "term_az": "Stek", "definition_en": "LIFO", "definition_az": "LIFO", "slide": 2}
    app = start([json.dumps([card, dict(card, term_en="Queue")])])
    button(app, "Flashcard yarat").click().run()
    button(app, "Bilirəm").click().run()
    assert not app.exception
    assert app.session_state["doc"].queue == [1]


def test_ai_error_is_shown_not_raised():
    app = start(["not json"])
    button(app, "Yeni test").click().run()
    assert not app.exception
    assert any("quiz could not be created" in e.value for e in app.error)


def test_english_interface_and_new_document():
    app = start([])
    app.session_state["ui_lang"] = "en"
    app.run()
    button(app, "Load another document").click().run()
    assert not app.exception and "doc" not in app.session_state
