"""AI connection (Google Gemini API).

The UI should only use these public functions:
    explain_slides(chunks, on_progress=None) -> ExplainResult
    explain_slides_stream(chunks)            -> yields each part when ready
    make_quiz(chunks, n=5)                   -> str
    make_interactive_quiz(chunks, n=5, difficulty="medium") -> list[dict]
    make_flashcards(chunks, n=12)            -> list[dict]
    make_cheatsheet(chunks, language="English") -> str
    answer_question(chunks, question, language="English", history=None) -> str

All of them raise AIError with a message that can be shown directly to the user.
"""
from __future__ import annotations

import json
import random
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

from backend import config, prompts
from backend.retrieval import find_relevant_chunks
from backend.text_utils import slide_numbers


class AIError(Exception):
    """A user-friendly error: the message can be shown directly in the UI."""


_client = None  # created once, on first use
_cache: OrderedDict[str, str] = OrderedDict()  # prompt -> answer, lives until the app restarts
_last_explain_call: float | None = None

DIFFICULTY = {
    "easy": "easy - definitions and facts that are written directly on the slides.",
    "medium": "medium - understanding: why and how, and comparing ideas.",
    "hard": "hard - applying ideas to a new small example, tracing steps, finding mistakes.",
}
LANGUAGES = ("English", "Azerbaijani")


def _get_client():
    global _client
    if _client is None:
        key = config.get_api_key()
        if not key:
            raise AIError(
                "GEMINI_API_KEY is missing. Add it to the .env file (local) "
                "or to Secrets (Streamlit Cloud / Hugging Face)."
            )
        try:
            from google import genai
        except ImportError as e:
            raise AIError("The 'google-genai' package is not installed. Run: pip install -r requirements.txt") from e
        # timeout is in milliseconds; without it a stuck request can wait forever
        _client = genai.Client(
            api_key=key,
            http_options={"timeout": config.REQUEST_TIMEOUT_SECONDS * 1000},
        )
    return _client


def set_client(client) -> None:
    """Replace the real client (used by tests with a fake client)."""
    global _client, _last_explain_call
    _client = client
    _last_explain_call = None
    _cache.clear()


def _error_code(error: Exception | None) -> int | None:
    code = getattr(error, "code", None) or getattr(error, "status_code", None)
    if isinstance(code, int):
        return code
    # whole numbers only, so that "port 4000" is not read as error 400
    found = re.search(r"\b(429|500|503|504|401|403|400|404)\b", str(error))
    return int(found.group(1)) if found else None


def _friendly_message(code: int | None, error: Exception | None) -> str:
    if code == 429:
        return "The free AI limit was reached. Please wait a minute and try again."
    if code in (401, 403) or (code == 400 and "API key" in str(error)):
        return "The API key is not valid. Check GEMINI_API_KEY."
    if code == 404:
        return f"The model '{config.MODEL_NAME}' was not found. Change GEMINI_MODEL in the settings."
    if code == 400:
        return f"The AI could not process this request: {error}"
    if code in (500, 503, 504):
        return "The AI service is busy right now. Please try again in a moment."
    return f"AI request failed: {error}"


def _retry_wait(error: Exception, attempt: int) -> float:
    """Exponential backoff, but longer if the API says how long to wait (rate limit)."""
    wait = config.RETRY_BASE_SECONDS * (2 ** attempt)
    asked = re.search(r"retryDelay\W+(\d+(?:\.\d+)?)s", str(error))
    if asked:
        wait = max(wait, float(asked.group(1)))
    return min(wait, config.MAX_RETRY_WAIT_SECONDS)


def _models_to_try() -> list[str]:
    models = [config.MODEL_NAME]
    if config.FALLBACK_MODEL and config.FALLBACK_MODEL != config.MODEL_NAME:
        models.append(config.FALLBACK_MODEL)
    return models


def _ask_api(prompt: str, json_output: bool = False, on_retry: Callable[[], None] | None = None) -> str:
    """Send one prompt to the API and return the text (no cache).

    For each model (main, then fallback): try up to MAX_RETRIES times when the API is
    busy, rate-limited or times out. Wrong key / bad request errors stop immediately.
    A request that failed only after a long wait goes straight to the fallback model,
    so the student does not wait many minutes. `on_retry()` is called before a new try.
    """
    client = _get_client()
    last_error: Exception | None = None
    settings: dict = {"temperature": config.TEMPERATURE}
    if json_output:
        settings["response_mime_type"] = "application/json"

    models = _models_to_try()
    for model in models:
        for attempt in range(config.MAX_RETRIES):
            if last_error is not None and on_retry:
                on_retry()
            started = time.monotonic()
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt, config=settings,
                )
                text = (getattr(response, "text", None) or "").strip()
                if not text:
                    raise AIError("The AI returned an empty answer (it may have been blocked). Try again.")
                return text
            except AIError:
                raise
            except Exception as e:  # network / API errors
                last_error = e
                code = _error_code(e)
                if code in (400, 401, 403):
                    raise AIError(_friendly_message(code, e)) from e  # retrying won't help
                if code == 404:
                    break  # this model is not available -> try the fallback model
                slow = time.monotonic() - started >= config.REQUEST_TIMEOUT_SECONDS / 2
                if slow and model != models[-1]:
                    break
                if attempt < config.MAX_RETRIES - 1:
                    time.sleep(_retry_wait(e, attempt))

    raise AIError(_friendly_message(_error_code(last_error), last_error)) from last_error


def _ask(prompt: str, on_retry: Callable[[], None] | None = None) -> str:
    """Same prompt -> same saved answer, without a new API call."""
    if prompt in _cache:
        _cache.move_to_end(prompt)
        return _cache[prompt]
    answer = _ask_api(prompt, on_retry=on_retry)  # errors are not saved
    _cache[prompt] = answer
    while len(_cache) > config.CACHE_SIZE:
        _cache.popitem(last=False)  # forget the oldest one
    return answer


def _check_chunks(chunks: list[str]) -> None:
    if not chunks or not any(c.strip() for c in chunks):
        raise AIError("There is no text to send to the AI. Upload a PDF first.")


def _study_text(chunks: list[str]) -> str:
    """The text for whole-lecture tasks: everything if it is small enough, else pieces
    spread across the whole PDF (start, middle, end)."""
    if sum(len(c) for c in chunks) > config.FULL_TEXT_LIMIT:
        k = max(config.TOP_K_CHUNKS, config.FULL_TEXT_LIMIT // config.CHUNK_CHARS)
        if len(chunks) > k:
            step = (len(chunks) - 1) / (k - 1) if k > 1 else 0
            chunks = [chunks[round(i * step)] for i in range(k)]
    return "\n\n".join(chunks)


def _parse_json_list(raw: str) -> list:
    """The JSON array inside the answer (the model sometimes adds text around it)."""
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end < start:
        raise ValueError("no JSON array in the answer")
    return json.loads(raw[start:end + 1])


def _slide_or_none(value, valid: set[int]) -> int | None:
    """Keep the slide number only if it really exists in the text we sent."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if not valid or number in valid else None


# ---------- Public functions used by the UI ----------

@dataclass
class ExplainResult:
    text: str              # the full explanation (Markdown)
    chunks_used: int       # how many chunks were explained
    chunks_total: int      # how many chunks the PDF had
    was_cut: bool          # True if the PDF was longer than the limit


def explain_slides(
    chunks: list[str],
    on_progress: Callable[[int, int], None] | None = None,
) -> ExplainResult:
    """Bilingual (English + Azerbaijani) slide-by-slide explanation.

    Sends each chunk as a separate request (max MAX_EXPLAIN_CHUNKS, to protect the
    free quota). `on_progress(done, total)` is called after each chunk so the UI can
    show a progress bar.
    """
    total = min(len(chunks), config.MAX_EXPLAIN_CHUNKS)
    parts = []
    for i, part in enumerate(explain_slides_stream(chunks), start=1):
        parts.append(part)
        if on_progress:
            on_progress(i, total)
    return ExplainResult(
        text="\n\n---\n\n".join(parts),
        chunks_used=total,
        chunks_total=len(chunks),
        was_cut=len(chunks) > total,
    )


def explain_slides_stream(chunks: list[str], on_retry: Callable[[], None] | None = None):
    """Same as explain_slides, but gives back each part AS SOON AS it is ready
    (a generator). The UI can show part 1 while part 2 is still being written:

        for part in explain_slides_stream(chunks):
            st.markdown(part)

    Real API calls are spaced by EXPLAIN_PAUSE_SECONDS to stay inside the free limit.
    Saved (cached) parts come back immediately.
    """
    global _last_explain_call
    _check_chunks(chunks)
    for chunk in chunks[: config.MAX_EXPLAIN_CHUNKS]:
        prompt = prompts.EXPLAIN_PROMPT.format(text=chunk)
        if prompt not in _cache:
            if _last_explain_call is not None:
                wait = config.EXPLAIN_PAUSE_SECONDS - (time.monotonic() - _last_explain_call)
                if wait > 0:
                    time.sleep(wait)
            _last_explain_call = time.monotonic()
        yield _ask(prompt, on_retry)


def make_quiz(chunks: list[str], n: int = 5) -> str:
    """Likely exam questions with answers (English)."""
    _check_chunks(chunks)
    n = max(1, min(int(n), 20))
    # no cache: every click should give new questions
    return _ask_api(prompts.QUIZ_PROMPT.format(n=n, text=_study_text(chunks)))


def answer_question(
    chunks: list[str],
    question: str,
    language: str = "English",
    history: list[tuple[str, str]] | None = None,
) -> str:
    """Answer a question about the PDF (whole text if small, else the relevant chunks).

    `history` is a list of (question, answer) pairs, oldest first, so that follow-up
    questions like "why?" are understood.
    """
    _check_chunks(chunks)
    question = (question or "").strip()
    if not question:
        raise AIError("Please write a question.")
    if len(question) > 1000:
        raise AIError("The question is too long (max 1000 characters).")
    if language not in LANGUAGES:
        language = "English"
    recent = (history or [])[-3:]

    if sum(len(c) for c in chunks) <= config.FULL_TEXT_LIMIT:
        relevant = chunks  # small PDF: no search needed
    else:
        # the previous question helps the search to understand "why?" or "give an example"
        search = f"{recent[-1][0]} {question}" if recent else question
        try:
            keywords = _ask(prompts.KEYWORDS_PROMPT.format(question=search))
        except AIError:
            keywords = ""  # search with the original question only
        relevant = find_relevant_chunks(
            chunks, f"{search} {keywords}", top_k=config.TOP_K_CHUNKS
        )

    conversation = "\n".join(f"Student: {q}\nTeacher: {a[:600]}" for q, a in recent)
    return _ask(prompts.QUESTION_PROMPT.format(
        language=language, question=question, text="\n\n".join(relevant),
        history=prompts.HISTORY_BLOCK.format(conversation=conversation) if recent else "",
    ))


def make_interactive_quiz(chunks: list[str], n: int = 5, difficulty: str = "medium") -> list[dict]:
    """Multiple-choice quiz as a list of dicts. "slide" is None if the AI named a slide
    that is not in the text."""
    _check_chunks(chunks)
    n = max(1, min(int(n), 20))
    text = _study_text(chunks)
    prompt = prompts.INTERACTIVE_QUIZ_PROMPT.format(
        n=n, text=text, difficulty=DIFFICULTY.get(difficulty, DIFFICULTY["medium"]),
    )
    # no cache: every click should give new questions
    raw = _ask_api(prompt, json_output=True)
    valid = slide_numbers([text])
    quiz = []
    try:
        items = list(_parse_json_list(raw))
    except (ValueError, TypeError) as e:
        raise AIError("The quiz could not be created. Please try again.") from e
    for item in items:
        try:  # one broken question should not destroy the whole quiz
            options = [str(o) for o in item["options"]]
            answer = int(item["answer"])
            if len(options) != 4 or len(set(options)) != 4 or not 0 <= answer <= 3:
                continue
            correct = options[answer]
            random.shuffle(options)  # the correct answer should not stay in one position
            quiz.append({
                "question": str(item["question"]),
                "options": options,
                "answer": options.index(correct),
                "explanation_en": str(item["explanation_en"]),
                "explanation_az": str(item["explanation_az"]),
                "slide": _slide_or_none(item.get("slide"), valid),
            })
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    if not quiz:
        raise AIError("The quiz could not be created. Please try again.")
    return quiz[:n]


def make_flashcards(chunks: list[str], n: int = 12) -> list[dict]:
    """Bilingual term cards: term_en, term_az, definition_en, definition_az, slide."""
    _check_chunks(chunks)
    n = max(3, min(int(n), 30))
    text = _study_text(chunks)
    raw = _ask_api(prompts.FLASHCARD_PROMPT.format(n=n, text=text), json_output=True)
    valid = slide_numbers([text])
    fields = ("term_en", "term_az", "definition_en", "definition_az")
    cards, seen = [], set()
    try:
        items = list(_parse_json_list(raw))
    except (ValueError, TypeError) as e:
        raise AIError("The flashcards could not be created. Please try again.") from e
    for item in items:
        if not isinstance(item, dict):
            continue
        card = {f: str(item.get(f) or "").strip() for f in fields}
        key = card["term_en"].lower()
        if not all(card.values()) or key in seen:
            continue
        seen.add(key)
        card["slide"] = _slide_or_none(item.get("slide"), valid)
        cards.append(card)
    if not cards:
        raise AIError("The flashcards could not be created. Please try again.")
    return cards[:n]


def make_cheatsheet(chunks: list[str], language: str = "English") -> str:
    """A one-page exam summary (Markdown)."""
    _check_chunks(chunks)
    if language not in LANGUAGES:
        language = "English"
    return _ask(prompts.CHEATSHEET_PROMPT.format(language=language, text=_study_text(chunks)))
