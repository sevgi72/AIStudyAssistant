import streamlit as st

from backend.ai_client import AIError, explain_slides_stream, make_interactive_quiz
from backend.pdf_reader import PdfError, chunks_for_range, make_chunks


def render_quiz(pages: list[str]):
    st.subheader("📝 Interactive quiz")
    state = st.session_state

    # reset the quiz when another PDF is uploaded
    pdf_id = hash(tuple(pages))
    if state.get("pdf_id") != pdf_id:
        state.pdf_id = pdf_id
        state.quiz = None
        state.quiz_no = 0
        state.reviews = {}

    num_questions = st.radio("Number of questions", [5, 10], index=1, horizontal=True)

    if st.button("Create new quiz"):
        try:
            with st.spinner("Creating questions..."):
                state.quiz = make_interactive_quiz(make_chunks(pages), n=num_questions)
            state.quiz_no += 1
            state.submitted = False
        except AIError as e:
            st.error(str(e))

    if not state.quiz:
        return

    with st.form(f"quiz_{state.quiz_no}"):
        choices = [
            st.radio(f"{i + 1}. {q['question']}", q["options"], index=None,
                     key=f"q_{state.quiz_no}_{i}")
            for i, q in enumerate(state.quiz)
        ]
        if st.form_submit_button("Check answers"):
            state.submitted = True

    if not state.submitted:
        return

    score = 0
    wrong_slides = set()
    for i, (q, choice) in enumerate(zip(state.quiz, choices), start=1):
        correct = q["options"][q["answer"]]
        if choice == correct:
            score += 1
            st.success(f"Question {i}: correct")
        else:
            wrong_slides.add(q["slide"])
            st.error(f"Question {i}: correct answer is: {correct}")
            st.write(f"**English:** {q['explanation_en']}")
            st.write(f"**Azərbaycanca:** {q['explanation_az']}")
            st.caption(f"Slide {q['slide']}")

    st.metric("Score", f"{score} / {len(state.quiz)}")

    # weak topics: explain the slides behind the wrong answers again
    for slide in sorted(wrong_slides):
        if st.button(f"Explain slide {slide} again", key=f"review_{slide}"):
            try:
                with st.spinner("Explaining..."):
                    chunks = chunks_for_range(pages, slide, slide)
                    state.reviews[slide] = "\n\n".join(explain_slides_stream(chunks))
            except (AIError, PdfError) as e:
                st.error(str(e))
        if slide in state.reviews:
            st.markdown(state.reviews[slide])