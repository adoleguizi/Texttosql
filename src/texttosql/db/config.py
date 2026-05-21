"""Environment-driven database configuration helpers."""

from __future__ import annotations

import importlib
import os
from pathlib import Path

from .utils import DBConfig, DatabaseUtils, build_database_url

DEFAULT_ENV_FILE = ".env"
DEFAULT_ENV_PREFIX = "DB_"


def _load_dotenv_func():
    """Load python-dotenv lazily so the module still works without the package."""
    try:
        module = importlib.import_module("dotenv")
    except ModuleNotFoundError:
        return None
    return getattr(module, "load_dotenv", None)


_DOTENV_LOADER = _load_dotenv_func()


def _fallback_load_env(env_path: Path, *, override: bool) -> None:
    """Minimal .env parser used when python-dotenv is unavailable."""
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key:
            continue
        if override or key not in os.environ:
            os.environ[key] = value


def load_env_file(env_file: str | Path = DEFAULT_ENV_FILE, *, override: bool = False) -> Path | None:
    """Load environment variables from a .env file if it exists."""
    env_path = Path(env_file)
    if not env_path.is_absolute():
        env_path = Path.cwd() / env_path
    if not env_path.exists():
        return None
    if _DOTENV_LOADER is not None:
        _DOTENV_LOADER(env_path, override=override)
    else:
        _fallback_load_env(env_path, override=override)
    return env_path


def _get_env_value(name: str, *, prefix: str) -> str | None:
    """Read a stripped environment variable and normalize empty values to None."""
    value = os.getenv(f"{prefix}{name}")
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _get_env_int(name: str, *, prefix: str, default: int | None = None) -> int | None:
    """Read an integer environment variable."""
    value = _get_env_value(name, prefix=prefix)
    if value is None:
        return default
    return int(value)


def _get_env_bool(name: str, *, prefix: str, default: bool = False) -> bool:
    """Read a boolean environment variable."""
    value = _get_env_value(name, prefix=prefix)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def build_db_config_from_env(
    env_file: str | Path = DEFAULT_ENV_FILE,
    *,
    prefix: str = DEFAULT_ENV_PREFIX,
    override: bool = False,
) -> DBConfig:
    """Build DBConfig from environment variables, optionally loading a .env first."""
    load_env_file(env_file, override=override)

    return DBConfig(
        dialect=_get_env_value("DIALECT", prefix=prefix) or "sqlite",
        driver=_get_env_value("DRIVER", prefix=prefix),
        host=_get_env_value("HOST", prefix=prefix) or "127.0.0.1",
        port=_get_env_int("PORT", prefix=prefix),
        username=_get_env_value("USERNAME", prefix=prefix),
        password=_get_env_value("PASSWORD", prefix=prefix),
        database=_get_env_value("DATABASE", prefix=prefix) or "texttosql.db",
        echo=_get_env_bool("ECHO", prefix=prefix, default=False),
        pool_size=_get_env_int("POOL_SIZE", prefix=prefix, default=5) or 5,
        max_overflow=_get_env_int("MAX_OVERFLOW", prefix=prefix, default=10) or 10,
        pool_timeout=_get_env_int("POOL_TIMEOUT", prefix=prefix, default=30) or 30,
        pool_recycle=_get_env_int("POOL_RECYCLE", prefix=prefix, default=1800) or 1800,
        pool_pre_ping=_get_env_bool("POOL_PRE_PING", prefix=prefix, default=True),
    )


def get_database_url_from_env(
    env_file: str | Path = DEFAULT_ENV_FILE,
    *,
    prefix: str = DEFAULT_ENV_PREFIX,
    override: bool = False,
) -> str:
    """Build a SQLAlchemy URL directly from a .env-backed config."""
    config = build_db_config_from_env(env_file, prefix=prefix, override=override)
    return build_database_url(config)


def create_database_utils_from_env(
    env_file: str | Path = DEFAULT_ENV_FILE,
    *,
    prefix: str = DEFAULT_ENV_PREFIX,
    override: bool = False,
) -> DatabaseUtils:
    """Create DatabaseUtils using values loaded from environment variables."""
    config = build_db_config_from_env(env_file, prefix=prefix, override=override)
    return DatabaseUtils(config)
