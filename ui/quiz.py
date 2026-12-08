"""Tab: interactive multiple-choice quiz."""
import streamlit as st

from backend.ai_client import explain_slides_stream, make_interactive_quiz
from backend.pdf_reader import chunks_for_range, chunks_for_slides
from ui.components import md, run_ai, slide_expander
from ui.i18n import t, ui_lang
from ui.state import Document


def _settings(doc: Document) -> None:
    total = len(doc.pages)
    left, right = st.columns(2)
    count = left.segmented_control(
        t("questions"), [5, 10, 15], default=5, key=f"count_{doc.id}") or 5
    level = right.segmented_control(
        t("difficulty"), ["easy", "medium", "hard"], default="medium",
        format_func=t, key=f"level_{doc.id}") or "medium"
    first, last = 1, total
    if total > 1:
        first, last = st.slider(t("slide_range"), 1, total, (1, total), key=f"quiz_range_{doc.id}")

    if st.button(t("create_quiz"), type="primary"):
        chunks = chunks_for_slides(doc.pages, range(first, last + 1))
        quiz = run_ai(t("creating"), lambda: make_interactive_quiz(chunks, n=count, difficulty=level))
        if quiz:
            doc.new_quiz(quiz)


def _form(doc: Document) -> None:
    with st.form(f"quiz_{doc.id}_{doc.quiz_no}"):
        picked = []
        for i, q in enumerate(doc.quiz):
            picked.append(st.radio(
                f"**{i + 1}.** {md(q['question'])}",
                range(len(q["options"])),
                format_func=lambda o, q=q: md(q["options"][o]),
                index=None,
                key=f"q_{doc.id}_{doc.quiz_no}_{i}",
            ))
        if st.form_submit_button(t("check"), type="primary"):
            doc.grade(picked)
            st.rerun()  # the header and the progress tab must show the new score


def _result(doc: Document) -> None:
    wrong = [i for i, (q, c) in enumerate(zip(doc.quiz, doc.picked)) if c != q["answer"]]
    total = len(doc.quiz)
    score = total - len(wrong)
    ratio = score / total
    st.progress(ratio, text=t("score", score=score, total=total))
    message, show = (
        (t("great"), st.success) if ratio >= 0.8
        else (t("keep_going"), st.info) if ratio >= 0.5
        else (t("review_needed"), st.warning)
    )
    show(message)

    for i, (q, choice) in enumerate(zip(doc.quiz, doc.picked)):
        right = choice == q["answer"]
        with st.container(border=True):
            st.markdown(f"{'✅' if right else '❌'} **{i + 1}.** {md(q['question'])}")
            if not right:
                yours = md(q["options"][choice]) if choice is not None else t("skipped")
                st.markdown(f":red[{t('your_answer')}:] {yours}")
            st.markdown(f":green[{t('correct_answer')}:] {md(q['options'][q['answer']])}")
            explanation = md(q["explanation_az" if ui_lang() == "az" else "explanation_en"])
            other = md(q["explanation_en" if ui_lang() == "az" else "explanation_az"])
            with st.expander(t("why"), expanded=not right):
                st.markdown(explanation)
                st.caption(other)
            if q["slide"]:
                slide_expander(doc.pages, q["slide"])

    if wrong and st.button(t("retry_wrong")):
        doc.new_quiz([doc.quiz[i] for i in wrong])  # same questions, no AI call needed
        st.rerun()

    for slide in sorted({doc.quiz[i]["slide"] for i in wrong if doc.quiz[i]["slide"]}):
        if st.button(t("explain_again", n=slide), key=f"review_{doc.id}_{slide}"):
            text = run_ai(t("explaining"), lambda: "\n\n".join(
                explain_slides_stream(chunks_for_range(doc.pages, slide, slide))))
            if text:
                doc.reviews[slide] = text
        if slide in doc.reviews:
            with st.container(border=True):
                st.markdown(md(doc.reviews[slide]))


def render(doc: Document) -> None:
    _settings(doc)
    st.divider()
    if not doc.quiz:
        st.info(t("quiz_empty"))
    elif doc.picked is None:
        _form(doc)
    else:
        _result(doc)
