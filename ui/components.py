"""Small building blocks used by several views, plus the CSS."""
from __future__ import annotations

import html

import streamlit as st

from backend.ai_client import AIError
from backend.pdf_reader import PdfError
from ui.i18n import t

# Colours are half transparent or inherited, so the same CSS works in light and dark mode.
CSS = """
<style>
.block-container { max-width: 1180px; padding-top: 3.5rem; }
.hero { padding: 2.4rem 2.2rem; border-radius: 22px; color: #fff; margin-bottom: 1rem;
  background: linear-gradient(125deg, #4b3fc9 0%, #6c5ce7 45%, #0e8f8a 100%); }
.hero h1 { color: #fff; font-size: 2.1rem; line-height: 1.2; margin: 0 0 .6rem; padding: 0; }
.hero p { margin: 0; font-size: 1.05rem; opacity: .93; max-width: 46rem; }
.grid { display: grid; gap: .8rem; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  margin-bottom: 1rem; }
.tile { border: 1px solid rgba(127,127,160,.25); background: rgba(127,127,160,.06);
  border-radius: 16px; padding: 1rem 1.1rem; }
.grid.stats { grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); }
.tile .icon { font-size: 1.5rem; }
.tile .title { font-weight: 700; margin: .35rem 0 .2rem; }
.tile .text { font-size: .88rem; opacity: .75; }
.tile .label { font-size: .75rem; text-transform: uppercase; letter-spacing: .06em; opacity: .65; }
.tile .value { font-size: 1.6rem; font-weight: 750; }
.card { min-height: 230px; border-radius: 20px; padding: 2rem; text-align: center;
  display: flex; flex-direction: column; justify-content: center; gap: .7rem;
  border: 2px solid rgba(108,92,231,.45); background: rgba(108,92,231,.08); }
.card .term { font-size: 2rem; font-weight: 750; }
.card .az { font-size: 1.3rem; font-weight: 650; color: #7c6cf0; }
.card .source { font-size: .8rem; opacity: .6; }
.slide-text { white-space: pre-wrap; line-height: 1.6; font-size: .92rem; }
.slide-text mark { background: #ffd84d; color: #1e1b33; border-radius: 3px; padding: 0 2px; }
.map { display: grid; gap: 6px; grid-template-columns: repeat(auto-fill, minmax(58px, 1fr)); }
.cell { border-radius: 10px; padding: .45rem 0; text-align: center; line-height: 1.25;
  border: 1px solid rgba(127,127,160,.3); }
.cell b { display: block; } .cell small { opacity: .75; }
.cell.good { background: rgba(34,170,110,.32); }
.cell.mid  { background: rgba(240,180,30,.34); }
.cell.bad  { background: rgba(228,70,80,.34); }
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def hero(title: str, text: str) -> None:
    st.html(f'<div class="hero"><h1>{html.escape(title)}</h1><p>{html.escape(text)}</p></div>')


def feature_tiles(items: list[tuple[str, str, str]]) -> None:
    tiles = "".join(
        f'<div class="tile"><div class="icon">{icon}</div><div class="title">{html.escape(title)}</div>'
        f'<div class="text">{html.escape(text)}</div></div>'
        for icon, title, text in items
    )
    st.html(f'<div class="grid">{tiles}</div>')


def stat_tiles(items: list[tuple[str, str]]) -> None:
    tiles = "".join(
        f'<div class="tile"><div class="label">{html.escape(label)}</div>'
        f'<div class="value">{html.escape(value)}</div></div>'
        for label, value in items
    )
    st.html(f'<div class="grid stats">{tiles}</div>')


def md(text: str) -> str:
    """AI text for Streamlit Markdown: a "$" must stay a dollar sign, not start a formula."""
    return text.replace("$", r"\$")


def slide_expander(pages: list[str], number: int) -> None:
    with st.expander(f"📄 {t('slide', n=number)} · {t('original')}"):
        text = pages[number - 1] if 1 <= number <= len(pages) else ""
        if text:
            st.html(f'<div class="slide-text">{html.escape(text)}</div>')
        else:
            st.caption(t("no_text"))


def run_ai(spinner_text: str, action):
    """Run an AI action with a spinner. Shows the error and returns None if it fails."""
    try:
        with st.spinner(spinner_text, show_time=True):
            return action()
    except (AIError, PdfError) as e:
        st.error(str(e))
        return None
