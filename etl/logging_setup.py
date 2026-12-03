import logging
import re
from collections.abc import MutableMapping
from typing import Any

REDACTED = "***REDACTED***"

_QUERY_SECRET_RE = re.compile(
    r"(?i)(\b(?:api_?key|api_?token)\s*=\s*)([^&\s'\"\\]+)",
)
_KV_SECRET_RE = re.compile(
    r"""(?i)(['"]?(?:api_?key|api_?token)['"]?\s*[:=]\s*['"]?)([^'"\s,}]+)(['"]?)""",
)
_AUTH_HEADER_RE = re.compile(
    r"""(?i)(['"]?authorization['"]?\s*[:=]\s*['"]?(?:apikey|bearer)?\s*)([^'"\s,}]+)(['"]?)""",
)

LOG_FORMAT = "%(asctime)s %(levelname)s [run_id=%(run_id)s stage=%(stage)s symbol=%(symbol)s] %(name)s: %(message)s"


def sanitize_text(text: str) -> str:
    cleaned = _QUERY_SECRET_RE.sub(rf"\1{REDACTED}", text)
    cleaned = _KV_SECRET_RE.sub(rf"\1{REDACTED}\3", cleaned)
    cleaned = _AUTH_HEADER_RE.sub(rf"\1{REDACTED}\3", cleaned)
    return cleaned


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        rendered = sanitize_text(record.getMessage())
        record.msg = rendered
        record.args = None
        if record.exc_text:
            record.exc_text = sanitize_text(record.exc_text)
        if record.exc_info:
            formatter = logging.Formatter()
            record.exc_text = sanitize_text(formatter.formatException(record.exc_info))
            record.exc_info = None
        return True


class RunContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "run_id"):
            record.run_id = "-"
        if not hasattr(record, "stage"):
            record.stage = "-"
        if not hasattr(record, "symbol"):
            record.symbol = "-"
        return True

LoggerLike = logging.Logger | logging.LoggerAdapter[logging.Logger]
class StageLoggerAdapter(logging.LoggerAdapter[logging.Logger]):
    def process(self, msg: Any, kwargs: MutableMapping[str, Any]) -> tuple[Any, MutableMapping[str, Any]]:
        extra = dict(self.extra or {})
        if "extra" in kwargs and isinstance(kwargs["extra"], dict):
            extra.update(kwargs["extra"])
        kwargs["extra"] = extra
        return msg, kwargs


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        root.addHandler(handler)
    else:
        for existing_handler in root.handlers:
            existing_handler.setFormatter(logging.Formatter(LOG_FORMAT))

    for target in (root, logging.getLogger("etl")):
        if not any(isinstance(f, RunContextFilter) for f in target.filters):
            target.addFilter(RunContextFilter())
        if not any(isinstance(f, SecretRedactingFilter) for f in target.filters):
            target.addFilter(SecretRedactingFilter())

    root.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_stage_logger(
    name: str,
    *,
    run_id: str = "-",
    stage: str = "-",
    symbol: str = "-",
) -> StageLoggerAdapter:
    logger = logging.getLogger(name)
    return StageLoggerAdapter(logger, {"run_id": run_id, "stage": stage, "symbol": symbol})