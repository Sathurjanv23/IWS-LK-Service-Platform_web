"""Structured JSON/text logging with automatic secret redaction and correlation ID injection."""

import json
import logging
import re
from contextvars import ContextVar, Token
from typing import Optional

_correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="-")
_SAFE_CORRELATION_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_SENSITIVE_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-+/=]+", re.IGNORECASE), r"\1***REDACTED***"),
    (re.compile(r"([\"']?(?:password|otp|secret|token|authorization|cookie|otp_hash|client_secret)[\"']?\s*[:=]\s*[\"']?)([^\"',\s}]+)", re.IGNORECASE), r"\1***REDACTED***"),
    (re.compile(r"GOCSPX[-][A-Za-z0-9_\-]+"), "***REDACTED***"),
]


def redact_sensitive(text: str) -> str:
    """Strip credentials, tokens, OTPs, and CR/LF log-injection sequences."""
    cleaned = str(text).replace("\r", " ").replace("\n", " ")
    for pattern, repl in _SENSITIVE_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


def sanitize_correlation_id(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    candidate = raw.strip()
    if _SAFE_CORRELATION_RE.match(candidate):
        return candidate
    return None


def get_correlation_id() -> str:
    return _correlation_id_ctx.get()


def set_correlation_id(value: str) -> Token:
    return _correlation_id_ctx.set(value)


def reset_correlation_id(token: Token) -> None:
    _correlation_id_ctx.reset(token)


class RedactingCorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = _correlation_id_ctx.get()
        record.msg = redact_sensitive(record.getMessage())
        record.args = ()
        return True


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": getattr(record, "correlation_id", "-"),
            "message": redact_sensitive(record.getMessage()),
        }
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO", *, json_format: bool = False) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.addFilter(RedactingCorrelationFilter())
    if json_format:
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | cid=%(correlation_id)s | %(message)s")
        )
    root.handlers = [handler]
