"""Blind screening helpers to redact personal identifiers during initial review."""

from __future__ import annotations

import re

from nlp_preprocessing import EMAIL_RE, PHONE_RE, URL_RE


def redact_personal_info(text: str) -> str:
    """Mask candidate name header, emails, phone numbers, and profile URLs."""
    if not isinstance(text, str):
        raise TypeError("text must be a string.")
    lines = text.splitlines()
    if lines:
        # First non-empty line in standard resumes is usually the candidate's name.
        for idx, line in enumerate(lines):
            if line.strip():
                lines[idx] = "[CANDIDATE NAME REDACTED]"
                break
    masked = "\n".join(lines)
    masked = EMAIL_RE.sub("[EMAIL REDACTED]", masked)
    masked = URL_RE.sub("[URL REDACTED]", masked)
    masked = PHONE_RE.sub("[PHONE REDACTED]", masked)
    return masked


def redact_inline_pii(text: str) -> str:
    """Mask emails, URLs, and phone numbers in a single excerpt without wiping the line."""
    if not isinstance(text, str):
        raise TypeError("text must be a string.")
    masked = EMAIL_RE.sub("[EMAIL REDACTED]", text)
    masked = URL_RE.sub("[URL REDACTED]", masked)
    return PHONE_RE.sub("[PHONE REDACTED]", masked)


def display_candidate_name(filename: str, index: int, blind_mode: bool) -> str:
    """Return an anonymous candidate label when blind screening mode is active."""
    if blind_mode:
        return f"Candidate #{index}"
    return filename
