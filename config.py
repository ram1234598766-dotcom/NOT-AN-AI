"""Validated environment configuration for the local assistant."""
from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _integer(name, default, minimum, maximum):
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an integer") from None
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


@dataclass(frozen=True)
class AppConfig:
    database_path: Path
    port: int
    request_max_bytes: int
    research_timeout_seconds: int
    log_level: str
    max_concurrent_requests: int


def load_config():
    """Load and validate settings before opening local data or sockets."""
    database_path = Path(os.environ.get("NOT_AN_AI_DB", str(ROOT / "agent.db"))).expanduser()
    log_level = os.environ.get("NOT_AN_AI_LOG_LEVEL", "INFO").upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("NOT_AN_AI_LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
    return AppConfig(
        database_path=database_path,
        port=_integer("NOT_AN_AI_PORT", 8080, 0, 65535),
        request_max_bytes=_integer("NOT_AN_AI_MAX_REQUEST_BYTES", 100000, 1, 1000000),
        research_timeout_seconds=_integer("NOT_AN_AI_RESEARCH_TIMEOUT", 10, 1, 60),
        log_level=log_level,
        max_concurrent_requests=_integer("NOT_AN_AI_MAX_CONCURRENT_REQUESTS", 8, 1, 64),
    )
