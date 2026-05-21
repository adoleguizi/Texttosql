"""Constants used by the logging module."""

from __future__ import annotations

from pathlib import Path

DEFAULT_LOG_DIR = Path("logs")
APP_LOG_FILE = "app.log"
ERROR_LOG_FILE = "error.log"
TRACE_LOG_FILE = "trace.jsonl"

DEFAULT_SERVICE_NAME = "texttosql"
DEFAULT_CONSOLE_LEVEL = "DEBUG"
DEFAULT_FILE_LEVEL = "INFO"
DEFAULT_ERROR_LEVEL = "ERROR"

DEFAULT_ROTATION = "20 MB"
DEFAULT_RETENTION = "14 days"
