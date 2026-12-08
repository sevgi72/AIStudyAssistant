"""Tab: bilingual flashcards with a simple "show again until learned" queue."""
import html

import streamlit as st

from backend.ai_client import make_flashcards
from backend.study_tools import flashcards_csv
from ui.components import run_ai
from ui.i18n import t, ui_lang
from ui.state import Document


def _flip(doc: Document) -> None:
    doc.flipped = not doc.flipped


def _next(doc: Document, learned: bool) -> None:
    if doc.queue:
        card = doc.queue.pop(0)
        if not learned:
            doc.queue.append(card)
    doc.flipped = False


def _restart(doc: Document) -> None:
    doc.queue = list(range(len(doc.cards)))
    doc.flipped = False


def _card_html(card: dict, flipped: bool) -> str:
    esc = {k: html.escape(str(v)) for k, v in card.items()}
    source = f'<div class="source">{html.escape(t("slide", n=card["slide"]))}</div>' if card["slide"] else ""
    if not flipped:
        return f'<div class="card"><div class="term">{esc["term_en"]}</div>{source}</div>'
    return (
        f'<div class="card"><div class="az">{esc["term_az"]}</div>'
        f'<div>{esc["definition_en"]}</div><div>{esc["definition_az"]}</div>{source}</div>'
    )


@st.fragment  # clicking a card button reruns only this part, not the whole app
def render(doc: Document) -> None:
    left, right = st.columns([2, 1], vertical_alignment="bottom")
    count = left.slider(t("card_count"), 6, 24, 12, step=2, key=f"cards_{doc.id}")
    if right.button(t("create_cards"), type="primary", width="stretch"):
        cards = run_ai(t("creating_cards"), lambda: make_flashcards(doc.chunks, n=count))
        if cards:
            doc.cards = cards
            _restart(doc)

    if not doc.cards:
        st.info(t("cards_empty"))
        return

    total = len(doc.cards)
    known = total - len(doc.queue)
    st.progress(known / total, text=t("card_progress", known=known, total=total))

    if doc.queue:
        st.html(_card_html(doc.cards[doc.queue[0]], doc.flipped))
        again, flip, know = st.columns(3)
        again.button(t("again"), on_click=_next, args=(doc, False), width="stretch")
        flip.button(t("flip"), on_click=_flip, args=(doc,), width="stretch", type="primary")
        know.button(t("know"), on_click=_next, args=(doc, True), width="stretch")
    else:
        st.success(t("all_learned"))
        st.button(t("restart"), on_click=_restart, args=(doc,))

    with st.expander(t("glossary")):
        definition = "definition_az" if ui_lang() == "az" else "definition_en"
        st.dataframe(
            [{t("term"): c["term_en"], t("translation"): c["term_az"], t("definition"): c[definition],
              "#": c["slide"]} for c in doc.cards],
            hide_index=True, width="stretch",
        )
        st.download_button(
            t("download_csv"), data=flashcards_csv(doc.cards),
            file_name="flashcards.csv", mime="text/csv", on_click="ignore",
        )
