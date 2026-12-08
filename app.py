"""AI Study Assistant — Streamlit entry point. The views live in the ui/ package."""
import streamlit as st

from backend import config
from backend.pdf_reader import PdfError
from ui import chat, explain, flashcards, progress, quiz, search, state, summary
from ui.components import feature_tiles, hero, inject_css, stat_tiles
from ui.i18n import UI_LANGUAGES, t
from ui.sample import SAMPLE_NAME, SAMPLE_PAGES

st.set_page_config(page_title="AI Study Assistant", page_icon="📚", layout="wide")
inject_css()
doc = state.current()

with st.sidebar:
    st.header("📚 AI Study Assistant")
    st.segmented_control(
        t("interface_language"), list(UI_LANGUAGES), default="az",
        format_func=UI_LANGUAGES.get, key="ui_lang",
    )
    st.caption(t("tagline"))
    if not config.get_api_key():
        st.warning(t("no_key"))
    if doc:
        st.divider()
        st.markdown(f"**{t('document')}**")
        st.text(doc.name)
        st.button(t("new_document"), on_click=state.clear, help=t("new_document_help"), width="stretch")
    st.divider()
    st.caption(t("privacy"))

# ---------- start page ----------
if not doc:
    hero(t("hero_title"), t("hero_text"))
    feature_tiles([
        ("📖", t("f_explain"), t("f_explain_d")),
        ("📝", t("f_quiz"), t("f_quiz_d")),
        ("🃏", t("f_cards"), t("f_cards_d")),
        ("💬", t("f_chat"), t("f_chat_d")),
    ])
    uploaded = st.file_uploader(
        t("upload"), type="pdf", key=f"upload_{st.session_state.get('upload_no', 0)}"
    )
    if uploaded:
        try:
            with st.spinner(t("reading")):
                state.load_pdf(uploaded.name, uploaded.getvalue())
        except PdfError as e:
            st.error(str(e))
        else:
            st.rerun()
    st.button(t("try_sample"), on_click=state.load_pages, args=(SAMPLE_NAME, SAMPLE_PAGES))
    st.stop()

# ---------- study page ----------
if doc.total_pages > len(doc.pages):
    st.warning(t("truncated", total=doc.total_pages, used=len(doc.pages)))

stat_tiles([
    (t("stat_slides"), str(len(doc.pages))),
    (t("stat_words"), f"{doc.words:,}"),
    (t("stat_read"), t("minutes", n=max(1, round(doc.words / 180)))),
    (t("stat_score"), f"{sum(doc.scores) / len(doc.scores):.0f}%" if doc.scores else "–"),
])

views = [
    ("tab_explain", explain), ("tab_quiz", quiz), ("tab_cards", flashcards), ("tab_chat", chat),
    ("tab_summary", summary), ("tab_search", search), ("tab_progress", progress),
]
for tab, (_, view) in zip(st.tabs([t(label) for label, _ in views]), views):
    with tab:
        view.render(doc)
