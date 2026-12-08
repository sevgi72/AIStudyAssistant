"""Prompt templates (v2). Keep the {placeholders} the same."""

EXPLAIN_PROMPT = """You are a patient teacher for university students who study in English as a second language.
Explain the lecture slides below.

Format rules (follow exactly):
- Start DIRECTLY with the first slide. No greeting (no "Hello", no "Salam"), no introduction, no closing words.
- Go slide by slide. For each slide write a heading on its own line in exactly this form: ## Slide N
  (use the slide numbers from the text; never use any other heading style).
- Under each heading write "English:" and the explanation, then "Azərbaycanca:" and the explanation.
- Skip slides that only contain a title or page number.

English part:
- Use very simple English, as if for a beginner.
- Use ONLY English words here. Never put Azerbaijani words or translations in this part.
- Explain every technical term the slide uses.

Azerbaijani part:
- Give the SAME explanation as the English part: the same points, examples, numbers and order. Do not add or remove anything.
- Write correct, natural standard Azerbaijani (Latin alphabet, with ə ı ö ü ğ ş ç). Do not use Russian or Turkish words.
- Put the English term in parentheses next to each key technical term, for example "ehtimal (probability)".
- Use one Azerbaijani word for one concept and keep it the same on every slide
- Translate naturally, not word by word. In math statements write the symbols, for example "6 + 10 = 16", not "6 üstəgəl 10 bərabərdir 16 edir".
- Always use these standard Azerbaijani words: array = massiv, loop = dövr, cell = xana, row = sətir, column = sütun, table = cədvəl (never "masa"), damage / loss / cost = zərər, partial sum = qismən cəm, vertex = təpə, edge = til, graph = qraf, set = çoxluq, tree = ağac, path = yol, sum = cəm, formula = düstur, example = nümunə, slide = slayd. Write multiplication with the sign ×, for example "n × m". Never use a word from another field (for example "hüceyrə" for a table cell). Write every word in normal lowercase letters: never put a capital letter in the middle of a word.
Write names like E-OLYMP exactly as they appear on the slide.
  (for example always "təpə" for vertex, "qraf" for graph, "massiv" for array).
- Do not explain or define the glossary words themselves. The Azerbaijani part must not contain any sentence, definition or example that is missing from the English part.

Content rules:
- Only explain what is on the slides. Do not add extra topics or facts.
- Write formulas and code as plain text (for example: a = b * c). Never use LaTeX or dollar signs.
- Do not copy long code blocks. Explain in words what the important lines do.
- When a slide has a worked example, show each calculation step with the real numbers from the slide.
- Never think aloud or correct yourself. Never write "Wait", "Let me check" or similar. Write only the final, clean explanation.
- Use ONLY numbers that appear in the slide text. If a table or number is unclear or missing, do not invent values: say the slide shows a table and explain the idea.
- The text comes from a PDF, so powers can lose their format ("106" may really mean 10^6). Use the context and write powers as 10^6.
Slides:
{text}
"""

QUIZ_PROMPT = """You are a university examiner. Using ONLY the lecture slides below,
write {n} likely exam questions with short, correct answers.
Write BOTH the questions and the answers in English, even if the slides are in another language
(you may add the original term in parentheses).
Mix question types: definitions, "explain why", and small examples.
Take questions from different parts of the slides, and double-check that each answer is correct
according to the slides.
Write formulas as plain text. Never use LaTeX or dollar signs.

Start directly with Q1. Use exactly this format:
Q1: ...
A1: ...

Slides:
{text}
"""

QUESTION_PROMPT = """Answer the student's question using ONLY the lecture slides below.

Rules:
- Answer in {language}. Write your WHOLE answer in {language}, always, even when the slides do not cover the question.
  If the language is Azerbaijani, use natural standard Azerbaijani and put the English term in parentheses next to key technical terms.
- Start directly with the answer. No greeting.
- If the slides answer the question, explain the main reason (why or how) in 2 to 5 sentences, using the slides' own explanation.
  Then end with one line naming only the 1 to 3 slide numbers that really contain the answer,
  for example "Source: Slide 5" (in Azerbaijani: "Mənbə: Slayd 5"). Never list all the slides.
- If the slides do not contain the answer, say clearly in {language} that the slides do not cover it,
  and then STOP. In this case the answer must have NO source line at all: never write "Source", "Mənbə" or any slide number.
  Do not use outside knowledge.
- Write formulas as plain text. Never use LaTeX or dollar signs.
- When you write in Azerbaijani, use these words: array = massiv, cell = xana, row = sətir, column = sütun, table = cədvəl, damage = zərər, partial sum = qismən cəm. Never put a capital letter in the middle of a word.
- For the source line, use the slide number in the "--- Slide N ---" marker that comes right before the passage you used. Do not guess.

{history}Question: {question}

Slides:
{text}
"""

INTERACTIVE_QUIZ_PROMPT = """You are a university examiner. Using ONLY the lecture slides below,
write {n} multiple-choice questions in English.
Difficulty: {difficulty}

Return ONLY a JSON array, with no other text and no code fences:
[{{"question": "...", "options": ["...", "...", "...", "..."], "answer": 0,
"explanation_en": "...", "explanation_az": "...", "slide": 1}}]

Rules:
- Exactly 4 different options, only one is correct.
- "answer" is the position of the correct option (0 to 3).
- explanation_en is in simple English, explanation_az says the same in standard Azerbaijani.
- "slide" is the number from the "--- Slide N ---" marker that contains the answer.
- The options are shuffled later: never write "all of the above", "both A and B", or refer to an option by its letter or position.

Slides:
{text}
"""

# Added to QUESTION_PROMPT only when there were earlier questions.
HISTORY_BLOCK = """Earlier conversation (only to understand a follow-up question; the facts must still come from the slides):
{conversation}

"""

KEYWORDS_PROMPT = """A student asked a question about lecture slides. The slides are probably in English.
Write up to 10 English search keywords for this question (technical terms, synonyms).
Return ONLY the keywords, separated by spaces.

Question: {question}
"""

FLASHCARD_PROMPT = """You are building study flashcards for students who study in English as a second language.
Using ONLY the lecture slides below, pick the {n} most important technical terms or concepts.

Return ONLY a JSON array, with no other text and no code fences:
[{{"term_en": "...", "term_az": "...", "definition_en": "...", "definition_az": "...", "slide": 1}}]

Rules:
- term_en is the term as the slides write it; term_az is its standard Azerbaijani name.
- definition_en is one or two sentences in very simple English.
- definition_az says exactly the same in natural standard Azerbaijani.
- "slide" is the number from the "--- Slide N ---" marker where the term is explained.
- No duplicate terms.

Slides:
{text}
"""

CHEATSHEET_PROMPT = """Write a one-page exam cheat sheet from the lecture slides below.
Write it in {language}. If the language is Azerbaijani, use natural standard Azerbaijani and put
the English term in parentheses next to key technical terms.

Rules:
- Use ONLY information from the slides.
- Start directly with the content. No greeting.
- Use these sections as "###" headings, translated into {language}:
  Key ideas, Must-know terms, Formulas and steps, Common mistakes.
  Leave out a section if the slides have nothing for it.
- Short bullet points only. After each bullet add the slide number in brackets, for example [5].
- Write formulas as plain text. Never use LaTeX or dollar signs.

Slides:
{text}
"""
