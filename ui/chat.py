"""Tab: chat with the slides, with sources and follow-up questions."""
import streamlit as st

from backend.ai_client import answer_question
from backend.study_tools import cited_slides
from ui.components import md, run_ai, slide_expander
from ui.i18n import ANSWER_LANGUAGES, t, ui_lang
from ui.state import Document

SUGGESTIONS = {
    "s1": {"Azerbaijani": "Bu slaydlardakı əsas anlayışları qısa ümumiləşdir.",
           "English": "Summarize the key concepts in these slides."},
    "s2": {"Azerbaijani": "İmtahana düşə biləcək əsas terminləri izah et.",
           "English": "Explain the most important terms for the exam."},
    "s3": {"Azerbaijani": "Slaydlardakı əsas anlayışlar arasındakı fərqləri izah et.",
           "English": "Compare the main concepts discussed in the slides."},
}


def _message(doc: Document, item: dict) -> None:
    with st.chat_message("user"):
        st.markdown(md(item["question"]))
    with st.chat_message("assistant"):
        st.markdown(md(item["answer"]))
        for number in cited_slides(item["answer"], len(doc.pages)):
            slide_expander(doc.pages, number)


def render(doc: Document) -> None:
    language = st.segmented_control(
        t("answer_language"), ["Azerbaijani", "English"],
        default="Azerbaijani" if ui_lang() == "az" else "English", key=f"lang_{doc.id}",
        format_func=ANSWER_LANGUAGES.get,
    ) or "Azerbaijani"

    question = None
    for column, key in zip(st.columns(3), SUGGESTIONS):
        if column.button(t(key), width="stretch", key=f"suggest_{key}"):
            question = SUGGESTIONS[key][language]

    history = st.container()
    with history:
        hint = st.empty()
        if not doc.chat:
            hint.caption(t("chat_empty"))
        for item in doc.chat:
            _message(doc, item)

    typed = st.chat_input(t("chat_placeholder"), max_chars=1000, key=f"chat_{doc.id}")
    question = (typed or question or "").strip()
    if question:
        hint.empty()
        with history:
            previous = [(m["question"], m["answer"]) for m in doc.chat]
            answer = run_ai(t("searching"), lambda: answer_question(
                doc.chunks, question, language, history=previous))
            if answer:
                item = {"question": question, "answer": answer}
                doc.chat.append(item)
                _message(doc, item)

    if doc.chat:
        left, right = st.columns(2)
        left.button(t("clear_chat"), on_click=doc.chat.clear, width="stretch")
        right.download_button(
            t("download_chat"),
            data="\n\n---\n\n".join(f"**Q:** {m['question']}\n\n{m['answer']}" for m in doc.chat),
            file_name="chat.md", mime="text/markdown", on_click="ignore", width="stretch",
        )
