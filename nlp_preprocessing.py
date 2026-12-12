"""Lightweight text normalization for resume and job-description matching."""

import re


EMAIL_RE = re.compile(r"\b[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d .()/-]{7,}\d)(?!\w)")


def preprocess_for_matching(text: str) -> str:
    """Normalize text for lexical matching without downloading NLP models.

    Removes common contact strings, lowercases, preserves useful technical
    punctuation (for example C++, Node.js, and CI/CD), and collapses spaces.
    It does not perform stemming, infer skills, or remove protected traits.
    """
    if not isinstance(text, str):
        raise TypeError("Matching text must be a string.")

    normalized = text.lower()
    normalized = EMAIL_RE.sub(" ", normalized)
    normalized = URL_RE.sub(" ", normalized)
    normalized = PHONE_RE.sub(" ", normalized)
    normalized = re.sub(r"[^\w\s+#./-]", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()
