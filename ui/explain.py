"""Tab: bilingual explanation of a slide range."""
import streamlit as st

from backend import config
from backend.ai_client import AIError, explain_slides_stream
from backend.pdf_reader import PdfError, chunks_for_range
from backend.study_tools import parse_explanation
from ui.components import md, slide_expander
from ui.i18n import t
from ui.state import Document


def _render(doc: Document, parts: list[str], view: str) -> None:
    sections = parse_explanation(parts)
    if not sections:  # unexpected format: show the text as it is
        for part in parts:
            st.markdown(md(part))
        return
    for section in sections:
        with st.container(border=True):
            st.markdown(f"#### {t('slide', n=section['slide'])}")
            if view == "both":
                left, right = st.columns(2, gap="large")
                left.markdown(f"**English**\n\n{md(section['en'])}")
                right.markdown(f"**Azərbaycanca**\n\n{md(section['az'])}")
            else:
                st.markdown(md(section[view]))
            slide_expander(doc.pages, section["slide"])


def render(doc: Document) -> None:
    total = len(doc.pages)
    if total > 1:
        start, end = st.slider(
            t("slide_range"), 1, total, (1, min(5, total)), key=f"range_{doc.id}"
        )
    else:
        start = end = 1
    too_big = end - start + 1 > config.MAX_SLIDES_PER_EXPLAIN
    if too_big:
        st.warning(t("range_too_big", max=config.MAX_SLIDES_PER_EXPLAIN))

    left, right = st.columns([1, 2], vertical_alignment="bottom")
    clicked = left.button(t("explain_button"), type="primary", disabled=too_big, width="stretch")
    view = right.segmented_control(
        t("view"), ["both", "en", "az"], default="both",
        format_func=lambda v: t(f"view_{v}"), key=f"view_{doc.id}",
    ) or "both"

    area = st.empty()
    if clicked:
        try:
            chunks = chunks_for_range(doc.pages, start, end)
            doc.explanation, doc.explanation_range = [], (start, end)
            area.empty()
            bar = st.progress(0.0, text=t("preparing", done=0, total=len(chunks)))
            note = st.empty()
            stream = explain_slides_stream(chunks, on_retry=lambda: note.warning(t("retrying")))
            with st.spinner(t("waiting_ai"), show_time=True):  # a running clock: not frozen
                for done, part in enumerate(stream, start=1):
                    note.empty()
                    doc.explanation.append(part)  # saved at once: a rerun keeps what is ready
                    with area.container():
                        _render(doc, doc.explanation, view)
                    bar.progress(done / len(chunks), text=t("preparing", done=done, total=len(chunks)))
            bar.empty()
            st.toast(t("done"), icon="✅")
        except (PdfError, AIError) as e:
            st.error(str(e))
            if doc.explanation:
                with area.container():
                    _render(doc, doc.explanation, view)
    elif doc.explanation:
        with area.container():
            _render(doc, doc.explanation, view)
    else:
        area.info(t("explain_empty"))

    if doc.explanation:
        first, last = doc.explanation_range
        st.caption(t("shown_range", start=first, end=last))
        st.download_button(
            t("download_md"),
            data="\n\n---\n\n".join(doc.explanation),
            file_name=f"slides_{first}-{last}.md",
            mime="text/markdown",
            on_click="ignore",
        )
