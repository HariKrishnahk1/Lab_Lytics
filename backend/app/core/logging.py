"""Structured logging with automatic masking of emails and sensitive identifiers."""
import logging
import re

EMAIL_RE = re.compile(r"([a-zA-Z0-9._%+-]{1,2})[a-zA-Z0-9._%+-]*(@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})")
BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)


def mask_sensitive(text: str) -> str:
    text = EMAIL_RE.sub(r"\1***\2", text)
    text = BEARER_RE.sub(r"\1[REDACTED]", text)
    return text


class MaskingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_sensitive(record.msg)
        if record.args:
            record.args = tuple(
                mask_sensitive(a) if isinstance(a, str) else a for a in record.args
            )
        return True


def configure_logging() -> None:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    masking_filter = MaskingFilter()
    for handler in root.handlers:
        handler.addFilter(masking_filter)
