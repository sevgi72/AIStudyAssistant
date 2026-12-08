"""Tab: one-page exam cheat sheet."""
import streamlit as st

from backend.ai_client import make_cheatsheet
from ui.components import md, run_ai
from ui.i18n import ANSWER_LANGUAGES, t, ui_lang
from ui.state import Document


def render(doc: Document) -> None:
    st.caption(t("summary_intro"))
    left, right = st.columns([2, 1], vertical_alignment="bottom")
    language = left.segmented_control(
        t("answer_language"), ["Azerbaijani", "English"],
        default="Azerbaijani" if ui_lang() == "az" else "English", key=f"sum_lang_{doc.id}",
        format_func=ANSWER_LANGUAGES.get,
    ) or "Azerbaijani"
    if right.button(t("create_summary"), type="primary", width="stretch"):
        text = run_ai(t("creating_summary"), lambda: make_cheatsheet(doc.chunks, language))
        if text:
            doc.summaries[language] = text

    if language in doc.summaries:
        with st.container(border=True):
            st.markdown(md(doc.summaries[language]))
        st.download_button(
            t("download_md"), data=doc.summaries[language],
            file_name=f"cheatsheet_{language.lower()}.md", mime="text/markdown", on_click="ignore",
        )
