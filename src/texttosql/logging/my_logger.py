"""MyLogger wrapper built on top of loguru."""

from __future__ import annotations

import json
import importlib
import logging
import sys
import uuid
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Iterator

from .constants import (
    APP_LOG_FILE,
    DEFAULT_CONSOLE_LEVEL,
    DEFAULT_ERROR_LEVEL,
    DEFAULT_FILE_LEVEL,
    DEFAULT_LOG_DIR,
    DEFAULT_RETENTION,
    DEFAULT_ROTATION,
    DEFAULT_SERVICE_NAME,
    ERROR_LOG_FILE,
    TRACE_LOG_FILE,
)
from .context import (
    bind_log_context,
    clear_log_context,
    get_log_context,
    reset_log_context,
)
from .fields import DEFAULT_LOG_VALUES


def _load_loguru_logger() -> Any | None:
    """Load loguru lazily so IDEs do not require the package at analysis time."""
    try:
        module = importlib.import_module("loguru")
    except ModuleNotFoundError:
        return None
    return getattr(module, "logger", None)


loguru_logger = _load_loguru_logger()


def _parse_rotation_bytes(rotation: str) -> int:
    """Parse values like '20 MB' into bytes for stdlib rotation fallback."""
    value, unit = rotation.split()
    size = int(value)
    unit = unit.upper()
    multipliers = {
        "KB": 1024,
        "MB": 1024 * 1024,
        "GB": 1024 * 1024 * 1024,
    }
    return size * multipliers.get(unit, 1024 * 1024)


def _parse_retention_count(retention: str) -> int:
    """Parse values like '14 days' into backup count for stdlib rotation."""
    value = retention.split()[0]
    return int(value)


class _DefaultFieldFilter(logging.Filter):
    """Inject default and request-scoped fields into stdlib log records."""

    def __init__(self, service_name: str) -> None:
        super().__init__()
        self.service_name = service_name

    def filter(self, record: logging.LogRecord) -> bool:
        merged = {
            **DEFAULT_LOG_VALUES,
            "service": self.service_name,
        }
        merged.update(get_log_context())
        for key in DEFAULT_LOG_VALUES:
            if hasattr(record, key):
                merged[key] = getattr(record, key)
        for key, value in merged.items():
            setattr(record, key, value)
        return True


class _JsonFormatter(logging.Formatter):
    """JSON formatter used by the stdlib trace sink."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        for field_name in DEFAULT_LOG_VALUES:
            payload[field_name] = getattr(record, field_name, DEFAULT_LOG_VALUES[field_name])
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class _BoundStdLogger:
    """Bound-logger facade so stdlib mode keeps the same calling style."""

    def __init__(self, owner: "MyLogger", extra: dict[str, Any] | None = None) -> None:
        self.owner = owner
        self.extra = {} if extra is None else dict(extra)

    def bind(self, **kwargs: Any) -> "_BoundStdLogger":
        merged = dict(self.extra)
        merged.update(kwargs)
        return _BoundStdLogger(self.owner, merged)

    def debug(self, message: str) -> None:
        self.owner._emit_std(logging.DEBUG, message, self.extra)

    def info(self, message: str) -> None:
        self.owner._emit_std(logging.INFO, message, self.extra)

    def warning(self, message: str) -> None:
        self.owner._emit_std(logging.WARNING, message, self.extra)

    def error(self, message: str) -> None:
        self.owner._emit_std(logging.ERROR, message, self.extra)

    def exception(self, message: str) -> None:
        self.owner._emit_std(logging.ERROR, message, self.extra, exc_info=True)


class MyLogger:
    """Unified logger wrapper for console, file, and structured trace logs."""

    def __init__(
        self,
        *,
        service_name: str = DEFAULT_SERVICE_NAME,
        log_dir: str | Path = DEFAULT_LOG_DIR,
        console_level: str = DEFAULT_CONSOLE_LEVEL,
        file_level: str = DEFAULT_FILE_LEVEL,
        error_level: str = DEFAULT_ERROR_LEVEL,
        rotation: str = DEFAULT_ROTATION,
        retention: str = DEFAULT_RETENTION,
    ) -> None:
        self.service_name = service_name
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._use_loguru = loguru_logger is not None

        if self._use_loguru:
            self._setup_loguru(
                console_level=console_level,
                file_level=file_level,
                error_level=error_level,
                rotation=rotation,
                retention=retention,
            )
        else:
            self._setup_stdlib(
                console_level=console_level,
                file_level=file_level,
                error_level=error_level,
                rotation=rotation,
                retention=retention,
            )

    def _setup_loguru(
        self,
        *,
        console_level: str,
        file_level: str,
        error_level: str,
        rotation: str,
        retention: str,
    ) -> None:
        """Configure loguru sinks when dependency is available."""
        self._base_logger = loguru_logger
        self._base_logger.remove()
        self._base_logger.configure(
            extra={
                **DEFAULT_LOG_VALUES,
                "service": self.service_name,
            }
        )

        console_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "{process.name} | "
            "{thread.name} | "
            "<cyan>{module}</cyan>.<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{level}</level> | "
            "req=<yellow>{extra[request_id]}</yellow> | "
            "session=<yellow>{extra[session_id]}</yellow> | "
            "stage=<yellow>{extra[stage]}</yellow> | "
            "event=<yellow>{extra[event]}</yellow> | "
            "<level>{message}</level>"
        )
        file_format = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
            "{level: <8} | "
            "service={extra[service]} | "
            "request_id={extra[request_id]} | "
            "session_id={extra[session_id]} | "
            "user_id={extra[user_id]} | "
            "stage={extra[stage]} | "
            "event={extra[event]} | "
            "status={extra[status]} | "
            "db_dialect={extra[db_dialect]} | "
            "retry_count={extra[retry_count]} | "
            "duration_ms={extra[duration_ms]} | "
            "row_count={extra[row_count]} | "
            "risk_level={extra[risk_level]} | "
            "message={message}"
        )

        self._base_logger.add(
            sys.stdout,
            level=console_level,
            format=console_format,
            colorize=True,
            backtrace=False,
            diagnose=False,
        )
        self._base_logger.add(
            self.log_dir / APP_LOG_FILE,
            level=file_level,
            format=file_format,
            rotation=rotation,
            retention=retention,
            encoding="utf-8",
            enqueue=False,
            backtrace=False,
            diagnose=False,
        )
        self._base_logger.add(
            self.log_dir / ERROR_LOG_FILE,
            level=error_level,
            format=file_format,
            rotation=rotation,
            retention=retention,
            encoding="utf-8",
            enqueue=False,
            backtrace=False,
            diagnose=False,
        )
        self._base_logger.add(
            self.log_dir / TRACE_LOG_FILE,
            level=file_level,
            rotation=rotation,
            retention=retention,
            encoding="utf-8",
            enqueue=False,
            serialize=True,
            backtrace=False,
            diagnose=False,
        )
        self.logger = self._base_logger.patch(self._inject_context)

    def _setup_stdlib(
        self,
        *,
        console_level: str,
        file_level: str,
        error_level: str,
        rotation: str,
        retention: str,
    ) -> None:
        """Configure stdlib handlers when loguru is unavailable."""
        self._std_logger = logging.getLogger(self.service_name)
        self._std_logger.handlers.clear()
        self._std_logger.setLevel(logging.DEBUG)
        self._std_logger.propagate = False

        field_filter = _DefaultFieldFilter(self.service_name)
        max_bytes = _parse_rotation_bytes(rotation)
        backup_count = _parse_retention_count(retention)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, console_level.upper(), logging.DEBUG))
        console_handler.addFilter(field_filter)
        console_handler.setFormatter(
            logging.Formatter(
                fmt=(
                    "%(asctime)s | %(processName)s | %(threadName)s | "
                    "%(module)s.%(funcName)s:%(lineno)d | %(levelname)s | "
                    "req=%(request_id)s | session=%(session_id)s | "
                    "stage=%(stage)s | event=%(event)s | %(message)s"
                ),
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

        file_handler = RotatingFileHandler(
            self.log_dir / APP_LOG_FILE,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(getattr(logging, file_level.upper(), logging.INFO))
        file_handler.addFilter(field_filter)
        file_handler.setFormatter(
            logging.Formatter(
                fmt=(
                    "%(asctime)s | %(levelname)-8s | service=%(service)s | "
                    "request_id=%(request_id)s | session_id=%(session_id)s | "
                    "user_id=%(user_id)s | stage=%(stage)s | event=%(event)s | "
                    "status=%(status)s | db_dialect=%(db_dialect)s | "
                    "retry_count=%(retry_count)s | duration_ms=%(duration_ms)s | "
                    "row_count=%(row_count)s | risk_level=%(risk_level)s | "
                    "message=%(message)s"
                ),
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

        error_handler = RotatingFileHandler(
            self.log_dir / ERROR_LOG_FILE,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        error_handler.setLevel(getattr(logging, error_level.upper(), logging.ERROR))
        error_handler.addFilter(field_filter)
        error_handler.setFormatter(
            logging.Formatter(
                fmt=(
                    "%(asctime)s | %(levelname)-8s | service=%(service)s | "
                    "request_id=%(request_id)s | stage=%(stage)s | "
                    "event=%(event)s | exception_type=%(exception_type)s | "
                    "message=%(message)s"
                ),
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

        trace_handler = RotatingFileHandler(
            self.log_dir / TRACE_LOG_FILE,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        trace_handler.setLevel(getattr(logging, file_level.upper(), logging.INFO))
        trace_handler.addFilter(field_filter)
        trace_handler.setFormatter(_JsonFormatter(datefmt="%Y-%m-%d %H:%M:%S"))

        self._std_logger.addHandler(console_handler)
        self._std_logger.addHandler(file_handler)
        self._std_logger.addHandler(error_handler)
        self._std_logger.addHandler(trace_handler)

        self.logger = _BoundStdLogger(self)

    @staticmethod
    def _inject_context(record: dict[str, Any]) -> None:
        """Inject request-scoped context into every record."""
        merged_extra = dict(DEFAULT_LOG_VALUES)
        merged_extra.update(get_log_context())
        merged_extra.update(record["extra"])
        record["extra"] = merged_extra

    def get_logger(self):
        """Return the underlying patched loguru logger."""
        return self.logger

    def _emit_std(
        self,
        level: int,
        message: str,
        extra: dict[str, Any] | None = None,
        *,
        exc_info: bool = False,
    ) -> None:
        """Emit a stdlib log record."""
        payload = {} if extra is None else dict(extra)
        self._std_logger.log(level, message, extra=payload, exc_info=exc_info)

    @contextmanager
    def context(self, **kwargs: Any) -> Iterator[None]:
        """Temporarily bind request context for a code block."""
        token = bind_log_context(**kwargs)
        try:
            yield
        finally:
            reset_log_context(token)

    def bind_context(self, **kwargs: Any) -> None:
        """Persist context values for the current request scope."""
        bind_log_context(**kwargs)

    def clear_context(self) -> None:
        """Clear request-scoped context."""
        clear_log_context()

    def start_request(
        self,
        *,
        session_id: str,
        user_id: str | None = None,
        request_id: str | None = None,
        db_dialect: str | None = None,
    ) -> str:
        """Initialize request context and emit a request start event."""
        final_request_id = request_id or uuid.uuid4().hex
        self.bind_context(
            request_id=final_request_id,
            session_id=session_id,
            user_id=user_id or "-",
            db_dialect=db_dialect or "-",
            stage="request",
            event="request_started",
            status="running",
            retry_count=0,
        )
        self.info("收到新的 NL2SQL 请求")
        return final_request_id

    def finish_request(self, *, status: str = "success", **kwargs: Any) -> None:
        """Emit a request completion event."""
        self.info("请求处理完成", event="request_finished", status=status, **kwargs)

    def log_stage_start(self, stage: str, message: str, **kwargs: Any) -> None:
        """Emit a stage start event."""
        self.bind_context(stage=stage)
        self.info(message, event="stage_start", status="running", **kwargs)

    def log_stage_end(
        self,
        stage: str,
        message: str,
        *,
        status: str = "success",
        duration_ms: int | float | None = None,
        **kwargs: Any,
    ) -> None:
        """Emit a stage completion event."""
        self.bind_context(stage=stage)
        self.info(
            message,
            event="stage_end",
            status=status,
            duration_ms=duration_ms if duration_ms is not None else 0,
            **kwargs,
        )

    def bind(self, **kwargs: Any):
        """Return a logger bound with additional event-local fields."""
        return self.logger.bind(**kwargs)

    def debug(self, message: str, **kwargs: Any) -> None:
        self.logger.bind(**kwargs).debug(message)

    def info(self, message: str, **kwargs: Any) -> None:
        self.logger.bind(**kwargs).info(message)

    def warning(self, message: str, **kwargs: Any) -> None:
        self.logger.bind(**kwargs).warning(message)

    def error(self, message: str, **kwargs: Any) -> None:
        self.logger.bind(**kwargs).error(message)

    def exception(self, message: str, **kwargs: Any) -> None:
        exception_type = kwargs.pop("exception_type", "Exception")
        self.logger.bind(exception_type=exception_type, **kwargs).exception(message)
