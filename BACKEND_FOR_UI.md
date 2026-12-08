# How the UI uses the backend

The UI lives in `app.py` and `ui/`. It only calls the functions below and shows the
message of `PdfError` / `AIError` directly to the user (see `run_ai` in `ui/components.py`).

## Functions

| Function | Returns | Errors |
|---|---|---|
| `read_pdf(file)` | `list[str]`, one item per slide | `PdfError` |
| `make_chunks(pages)` | `list[str]` for the whole PDF | none |
| `chunks_for_range(pages, start, end)` | `list[str]` for slides start..end (max 15 slides) | `PdfError` |
| `explain_slides_stream(chunks)` | generator: one Markdown part at a time | `AIError` |
| `explain_slides(chunks, on_progress=None)` | `ExplainResult` (all parts at once) | `AIError` |
| `make_quiz(chunks, n=5)` | `str` (Markdown) | `AIError` |
| `answer_question(chunks, question, language, history=None)` | `str`, language = `"English"` or `"Azerbaijani"`; `history` = `[(question, answer), ...]` | `AIError` |
| `make_interactive_quiz(chunks, n=5, difficulty="medium")` | `list[dict]` (`slide` can be `None`) | `AIError` |
| `make_flashcards(chunks, n=12)` | `list[dict]` | `AIError` |
| `make_cheatsheet(chunks, language)` | `str` (Markdown) | `AIError` |
| `read_pdf_with_total(file)` | `(pages, real page count)` | `PdfError` |
| `chunks_for_slides(pages, numbers)` | `list[str]` for any set of slides | none |

Note: one explanation part takes about 30–60 seconds. Always use `explain_slides_stream`
so the user sees results while waiting.
