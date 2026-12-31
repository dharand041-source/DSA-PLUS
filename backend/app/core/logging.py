import logging
import re
from typing import Any

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|passwd|secret|token|authorization|cookie|csrf|totp|api_key|private_key)",
    re.IGNORECASE,
)


def sanitize_log_payload(value: Any) -> Any:
    """Recursively redact sensitive keys from structured log payloads."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            if _SENSITIVE_KEY_PATTERN.search(key_str):
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = sanitize_log_payload(item)
        return sanitized
    if isinstance(value, list):
        return [sanitize_log_payload(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_log_payload(item) for item in value)
    return value


def get_logger(name: str = "dsa_virtual_lab") -> logging.Logger:
    """Return a configured application logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
