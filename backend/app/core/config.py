"""应用配置：优先读取环境变量，默认值面向本地单机运行。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_tuple(name: str, default: str) -> tuple[str, ...]:
    raw = os.getenv(name, default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str
    version: str
    api_prefix: str
    database_url: str
    data_dir: Path
    session_cookie_name: str
    session_ttl_days: int
    login_max_failures: int
    login_lock_minutes: int
    cors_origins: tuple[str, ...]
    default_username: str
    default_password: str
    default_display_name: str
    cookie_secure: bool


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    data_dir = BACKEND_DIR / "data"
    default_database_url = f"sqlite:///{(data_dir / 'teacher_workbench.db').as_posix()}"
    return Settings(
        app_name=os.getenv("TEACHER_WORKBENCH_APP_NAME", "教师工作台"),
        version="1.0.0",
        api_prefix="/api/v1",
        database_url=os.getenv("TEACHER_WORKBENCH_DATABASE_URL", default_database_url),
        data_dir=data_dir,
        session_cookie_name=os.getenv("TEACHER_WORKBENCH_SESSION_COOKIE", "wb_session"),
        session_ttl_days=int(os.getenv("TEACHER_WORKBENCH_SESSION_TTL_DAYS", "7")),
        login_max_failures=int(os.getenv("TEACHER_WORKBENCH_LOGIN_MAX_FAILURES", "5")),
        login_lock_minutes=int(os.getenv("TEACHER_WORKBENCH_LOGIN_LOCK_MINUTES", "5")),
        cors_origins=_env_tuple(
            "TEACHER_WORKBENCH_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ),
        default_username=os.getenv("TEACHER_WORKBENCH_DEFAULT_USERNAME", "teacher"),
        default_password=os.getenv("TEACHER_WORKBENCH_DEFAULT_PASSWORD", "teacher123"),
        default_display_name=os.getenv("TEACHER_WORKBENCH_DEFAULT_DISPLAY_NAME", "林老师"),
        cookie_secure=_env_bool("TEACHER_WORKBENCH_COOKIE_SECURE", False),
    )
