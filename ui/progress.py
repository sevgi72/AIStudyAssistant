"""Tab: what the student already knows, slide by slide."""
import streamlit as st

from backend.ai_client import make_interactive_quiz
from backend.pdf_reader import chunks_for_slides
from backend.study_tools import mastery, weak_slides
from ui.components import run_ai, stat_tiles
from ui.i18n import t
from ui.state import Document


def _map_html(total: int, results: dict[int, tuple[int, int]]) -> str:
    cells = []
    for number in range(1, total + 1):
        if number in results:
            right, asked = results[number]
            ratio = right / asked
            style = "good" if ratio >= 0.8 else "mid" if ratio >= 0.5 else "bad"
            label = f"{ratio:.0%}"
        else:
            style, label = "", "–"
        cells.append(f'<div class="cell {style}"><b>{number}</b><small>{label}</small></div>')
    return f'<div class="map">{"".join(cells)}</div>'


def render(doc: Document) -> None:
    if not doc.scores:
        st.info(t("progress_empty"))
        return

    stat_tiles([
        (t("quizzes_taken"), str(len(doc.scores))),
        (t("answered"), str(len(doc.answers))),
        (t("stat_score"), f"{sum(doc.scores) / len(doc.scores):.0f}%"),
    ])
    if len(doc.scores) > 1:
        st.markdown(f"**{t('score_history')}**")
        st.bar_chart({"%": [round(s) for s in doc.scores]}, height=220)

    st.markdown(f"**{t('mastery_map')}**")
    st.html(_map_html(len(doc.pages), mastery(doc.answers)))
    st.caption(t("legend"))

    weak = weak_slides(doc.answers)
    if not weak:
        st.success(t("no_weak"))
    else:
        st.warning(t("weak", slides=", ".join(map(str, weak))))
        if st.button(t("weak_quiz"), type="primary"):
            chunks = chunks_for_slides(doc.pages, weak)
            quiz = run_ai(t("creating"), lambda: make_interactive_quiz(chunks, n=5))
            if quiz:
                doc.new_quiz(quiz)
                st.session_state["weak_quiz_ready"] = True
                st.rerun()  # the quiz tab is drawn before this one
    if st.session_state.pop("weak_quiz_ready", False):
        st.success(t("weak_quiz_ready"))
