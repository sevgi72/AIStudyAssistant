"""Tab: keyword search and slide browser (works without the AI)."""
import streamlit as st

from backend.study_tools import highlight, search_slides
from ui.i18n import t
from ui.state import Document


def _text(text: str, query: str = "") -> None:
    st.html(f'<div class="slide-text">{highlight(text, query)}</div>')


@st.fragment
def render(doc: Document) -> None:
    query = st.text_input(
        t("search_label"), placeholder="Encryption, stack, O(log n)...", key=f"search_{doc.id}"
    ).strip()

    if query:
        matches = search_slides(doc.pages, query)
        if not matches:
            st.warning(t("not_found"))
            return
        st.markdown(t("found", count=len(matches)))
        for number, count in matches:
            with st.expander(t("matches", n=number, count=count), expanded=len(matches) <= 3):
                _text(doc.pages[number - 1], query)
        return

    st.markdown(f"**{t('browse')}**")
    total = len(doc.pages)
    number = st.slider(t("browse"), 1, total, 1, key=f"browse_{doc.id}",
                       label_visibility="collapsed") if total > 1 else 1
    with st.container(border=True):
        st.markdown(f"#### {t('slide', n=number)}")
        if doc.pages[number - 1]:
            _text(doc.pages[number - 1])
        else:
            st.caption(t("no_text"))
