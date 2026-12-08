"""Simple retrieval: pick the chunks most related to a question (BM25 ranking).

This is a light version of RAG (Retrieval-Augmented Generation) with no extra libraries.
The data scientist can replace `find_relevant_chunks` with an embeddings-based version
later; the rest of the code does not need to change.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from backend.text_utils import fold

STOPWORDS = {fold(w) for w in (
    # English
    "the", "a", "an", "is", "are", "was", "were", "of", "to", "in", "on", "for", "and",
    "or", "what", "how", "why", "which", "who", "does", "do", "it", "this", "that",
    "with", "as", "be", "by", "can", "explain", "about", "me", "i", "you",
    "slide", "slides",
    # Azerbaijani
    "nə", "nədir", "necə", "niyə", "hansı", "və", "ilə", "bu", "o", "bir", "üçün",
    "izah", "et", "edin", "mənə", "haqqında",
)}


def _words(text: str) -> list[str]:
    tokens = re.findall(r"\w+", fold(text))
    return [_stem(t) for t in tokens if len(t) > 1 and t not in STOPWORDS]


def _stem(word: str) -> str:
    """Very light stemming so that "graphs" matches "graph"."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def find_relevant_chunks(chunks: list[str], question: str, top_k: int = 3) -> list[str]:
    """Return up to `top_k` chunks that match the question best, kept in their original
    order. Rare words count more than words found everywhere (BM25). If nothing matches,
    return the first chunks."""
    if not chunks:
        return []
    q_words = set(_words(question))
    if not q_words:
        return chunks[:top_k]

    counts = [Counter(_words(chunk)) for chunk in chunks]
    lengths = [sum(c.values()) for c in counts]
    average = (sum(lengths) / len(lengths)) or 1
    idf = {}
    for word in q_words:
        found_in = sum(1 for c in counts if word in c)
        idf[word] = math.log(1 + (len(chunks) - found_in + 0.5) / (found_in + 0.5))

    k1, b = 1.5, 0.75
    scores = []
    for index, (count, length) in enumerate(zip(counts, lengths)):
        norm = k1 * (1 - b + b * length / average)
        score = sum(idf[w] * count[w] * (k1 + 1) / (count[w] + norm) for w in q_words if count[w])
        scores.append((score, index))

    best = [i for s, i in sorted(scores, key=lambda x: (-x[0], x[1])) if s > 0][:top_k]
    if not best:
        return chunks[:top_k]
    return [chunks[i] for i in sorted(best)]
