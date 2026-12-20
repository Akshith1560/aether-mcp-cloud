"""Last-line filtering for diagnostic messages. Keep raw inputs out of logs."""

import logging
import re

_CREDENTIAL = re.compile(
    r"(?i)\b(?:bearer|basic)\s+\S+|"
    r"\b(?:[a-z][\w+.-]*://)[^/\s@]+@|"
    r"""\b(?:[\w-]*(?:password|secret|token|api[_-]?key|authorization|cookie))["']?\s*[:=].*"""
)
_OPAQUE = re.compile(r"[A-Za-z0-9_+/=-]{32,}")


def redact(message: str) -> str:
    return _OPAQUE.sub("[REDACTED]", _CREDENTIAL.sub("[REDACTED]", message))


class SafeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Filter after interpolation, including any formatted exception.
        return redact(super().format(record))
