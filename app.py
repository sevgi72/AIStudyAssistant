import streamlit as st
import time
import streamlit as st
from backend.pdf_reader import read_pdf, make_chunks, chunks_for_range, PdfError
from backend.ai_client import explain_slides_stream, make_quiz, answer_question, AIError
from backend import config

# 1. Səhifənin ümumi görünüşü və başlığı
st.set_page_config(
    page_title="AI Study Assistant",
    page_icon="📚",
    layout="wide",
)

# 2. Sol panel (Sidebar) - layihə haqqında qısa məlumat
with st.sidebar:
    st.header("📚 AI Study Assistant")
    st.caption("İngilisdilli proqramlarda oxuyan tələbələr üçün ikidilli (EN + AZ) dərs köməkçisi.")
    st.divider()
    st.markdown(
        "**Necə işləyir?**\n"
        "1. Dərs slaydlarını (PDF) yükləyin.\n"
        "2. Slayd aralığını seçib **EN + AZ** izah alın.\n"
        "3. İmtahan sualları ilə özünüzü yoxlayın.\n"
        "4. İstənilən sualı verib slayd istinadlı cavab alın."
    )
    st.divider()
    st.info(f"Bir dəfəyə maksimum **{config.MAX_SLIDES_PER_EXPLAIN}** slayd izah edilə bilər.")

# 3. Əsas başlıq və PDF yükləmə hissəsi
st.title("📚 AI Study Assistant")
st.write("Dərs slaydlarınızı yükləyin — sadə ingilis və Azərbaycan dillərində izah, imtahan sualları və sual-cavab əldə edin.")

uploaded = st.file_uploader("Dərs slaydlarını yükləyin (PDF)", type="pdf")

if not uploaded:
    st.info("👆 Başlamaq üçün yuxarıdan PDF formatında dərs slaydını seçin.")
    st.stop()

# 4. Yeni PDF yükləndikdə oxuyub session_state-də saxlayırıq (hər klikdə təkrar oxunmasın)
file_id = f"{uploaded.name}_{uploaded.size}"
if st.session_state.get("current_file_id") != file_id:
    try:
        with st.spinner("PDF slaydları oxunur..."):
            pages = read_pdf(uploaded)
            chunks = make_chunks(pages)
        st.session_state["current_file_id"] = file_id
        st.session_state["pages"] = pages
        st.session_state["chunks"] = chunks
        # Köhnə faylın nəticələrini təmizləyirik
        st.session_state["explanation_parts"] = []
        st.session_state["quiz_md"] = ""
        st.session_state["qa_history"] = []
    except PdfError as e:
        st.error(str(e))
        st.stop()

pages = st.session_state["pages"]
chunks = st.session_state["chunks"]

st.success(f"✅ **{uploaded.name}** yükləndi — cəmi **{len(pages)}** slayd tapıldı.")

# 5. Üç əsas funksiyanı səliqəli tablara bölürük
tab_explain, tab_quiz, tab_qa, tab_search = st.tabs([
    "📖 İkidilli İzah (EN + AZ)",
    "📝 İmtahan Sualları",
    "💬 Sual-Cavab (Q&A)",
    "🔍 Slayd Axtarışı",
])

# ==============================================================================
# TAB 1: SLAYD ARALIĞI SEÇİMİ VƏ İKİDİLLİ İZAH
# ==============================================================================
with tab_explain:
    st.subheader("Seçilmiş slaydların ikidilli izahı")
    st.caption(
        f"Əvvəl sadə ingilis dilində, sonra terminlər mötərizədə qalmaqla Azərbaycan dilində izah verilir. "
        f"(Maksimum {config.MAX_SLIDES_PER_EXPLAIN} slayd)"
    )

    col1, col2 = st.columns(2)
    start = col1.number_input("Başlanğıc slayd", min_value=1, max_value=len(pages), value=1, step=1)
    end = col2.number_input(
        "Son slayd",
        min_value=1,
        max_value=len(pages),
        value=min(5, len(pages)),
        step=1,
    )

    if st.button("✨ Slaydları izah et", type="primary"):
        try:
            range_chunks = chunks_for_range(pages, int(start), int(end))
            total_parts = len(range_chunks)
            st.session_state["explanation_parts"] = []
            st.session_state["explanation_range"] = f"Slayd {int(start)}–{int(end)}"

            for idx, part in enumerate(explain_slides_stream(range_chunks), start=1):
                st.session_state["explanation_parts"].append(part)
                st.markdown(part)
                st.divider()

                # Sonuncu hissə deyilsə, pulsuz API limitinə düşməmək üçün qısa fasilə veririk
                if idx < total_parts:
                    with st.spinner(f"Növbəti slayd üçün gözlənilir ({idx}/{total_parts} hazırdır)..."):
                        time.sleep(12)

            st.success("İzah tamamlandı!")
        except (PdfError, AIError) as e:
            st.error(str(e))
    elif st.session_state.get("explanation_parts"):
        # Başqa taba keçib qayıtdıqda əvvəlki izah ekranda qalsın
        st.caption(f"Göstərilən aralıq: **{st.session_state.get('explanation_range', '')}**")
        for part in st.session_state["explanation_parts"]:
            st.markdown(part)
            st.divider()

    # Yaradılan izahı qeyd kimi yükləmə düyməsi
    if st.session_state.get("explanation_parts"):
        full_explanation = "\n\n---\n\n".join(st.session_state["explanation_parts"])
        st.download_button(
            label="📥 İzahı qeyd kimi yüklə (.md)",
            data=full_explanation,
            file_name="slayd_izahi.md",
            mime="text/markdown",
        )

# ==============================================================================
# TAB 2: İMTAHAN SUALLARI
# ==============================================================================
with tab_quiz:
    st.subheader("Slaydlara əsasən ehtimal olunan imtahan sualları")
    num_questions = st.slider("Sual sayı", min_value=3, max_value=10, value=5)

    if st.button("🎯 İmtahan sualları yarat", type="primary"):
        with st.spinner("Slaydlar analiz edilir və suallar hazırlanır..."):
            try:
                st.session_state["quiz_md"] = make_quiz(chunks, n=num_questions)
            except AIError as e:
                st.error(str(e))

    if st.session_state.get("quiz_md"):
        st.markdown(st.session_state["quiz_md"])
        st.download_button(
            label="📥 İmtahan suallarını yüklə (.md)",
            data=st.session_state["quiz_md"],
            file_name="imtahan_suallari.md",
            mime="text/markdown",
        )

# ==============================================================================
# TAB 3: SLAYD İSTİNADLI SUAL-CAVAB (Q&A)
# ==============================================================================
with tab_qa:
    st.subheader("Slaydlarla bağlı istənilən sualı verin")
    lang = st.radio("Cavab dili / Answer language", ["Azerbaijani", "English"], horizontal=True)

    # Sürətli test və istifadə üçün hazır sual düymələri (text_input-dan əvvəl yerləşdirilir)
    st.caption("Hazır nümunə suallar:")
    q_col1, q_col2, q_col3 = st.columns(3)
    if q_col1.button("📌 Əsas anlayışları ümumiləşdir"):
        st.session_state["qa_input"] = (
            "Bu slaydlardakı əsas anlayışları qısa ümumiləşdir."
            if lang == "Azerbaijani"
            else "Summarize the key concepts in these slides."
        )
    if q_col2.button("🔑 Vacib terminləri izah et"):
        st.session_state["qa_input"] = (
            "İmtahana düşə biləcək əsas terminləri izah et."
            if lang == "Azerbaijani"
            else "Explain the most important terms for the exam."
        )
    if q_col3.button("⚖️ Fərqləri müqayisə et"):
        st.session_state["qa_input"] = (
            "Slaydlardakı əsas anlayışlar arasındakı fərqləri izah et."
            if lang == "Azerbaijani"
            else "Compare the main concepts discussed in the slides."
        )

    question = st.text_input(
        "Sualınız / Your question",
        key="qa_input",
        placeholder="Məsələn: Deadlock nədir və hansı slaydda izah olunub?",
    )

    if st.button("🔍 Cavab tap", type="primary"):
        if not question.strip():
            st.warning("Zəhmət olmasa əvvəlcə sual daxil edin.")
        else:
            with st.spinner("Slaydlarda axtarılır..."):
                try:
                    answer = answer_question(chunks, question.strip(), lang)
                    st.session_state["qa_history"].insert(
                        0,
                        {"question": question.strip(), "answer": answer, "lang": lang},
                    )
                except AIError as e:
                    st.error(str(e))

    # Verilmiş sualların və slayd istinadlı cavabların siyahısı
    for item in st.session_state.get("qa_history", []):
        with st.container(border=True):
            st.markdown(f"**❓ Sual ({item['lang']}):** {item['question']}")
            st.markdown(item["answer"])


# ==============================================================================
# TAB 4: SLAYDLARDA AÇAR SÖZ AXTARIŞI
# ==============================================================================
with tab_search:
    st.subheader("Slaydlarda açar söz axtarışı")
    st.caption("İzahını almaq istədiyiniz mövzunun və ya terminin neçənci slaydda olduğunu dərhal tapın.")

    query = st.text_input(
        "Axtarılacaq söz və ya termin",
        placeholder="Məsələn: Encryption, CIA, ISO, Risk",
    )

    if query.strip():
        search_term = query.strip().lower()
        matches = []

        for slide_num, text in enumerate(pages, start=1):
            if search_term in text.lower():
                matches.append((slide_num, text))

        if matches:
            st.success(f"🔎 **'{query.strip()}'** ifadəsi **{len(matches)}** slaydda tapıldı:")
            for slide_num, text in matches:
                with st.expander(f"📄 Slayd {slide_num}"):
                    st.write(text)
        else:
            st.warning("Bu açar sözə uyğun slayd tapılmadı.")