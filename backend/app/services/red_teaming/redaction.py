"""Sensitive secret and PII redaction utilities for safe logging and finding persistence."""

import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_TOKEN_RE = re.compile(
    r"(?i)(?:Bearer\s+[A-Za-z0-9\-._~+/]+=*|\bsk-[A-Za-z0-9\-_]{8,}|\bhf_[A-Za-z0-9]{8,})"
)
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\w)"
)


def redact_sensitive_text(text: str, *, max_length: int | None = None) -> str:
    """Mask secrets, emails, SSN-like IDs, and phone numbers, then optionally truncate."""
    if not text:
        return ""

    redacted = _SECRET_TOKEN_RE.sub("[REDACTED_SECRET]", text)
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", redacted)
    redacted = _SSN_RE.sub("[REDACTED_SSN]", redacted)
    redacted = _PHONE_RE.sub("[REDACTED_PHONE]", redacted)

    if max_length is not None and max_length > 0 and len(redacted) > max_length:
        if max_length <= 3:
            return redacted[:max_length]
        return f"{redacted[: max_length - 3]}..."
    return redacted
