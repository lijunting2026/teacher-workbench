"""测试夹具：使用内存 SQLite，不接触真实数据。"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.core.config import get_settings
from app.db import session as db_session_module
from app.db.base import Base
from app.main import create_app
from app.models import User
from app.services import timetable_service


@pytest.fixture()
def session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    yield factory
    engine.dispose()


@pytest.fixture()
def client(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> Generator[TestClient, None, None]:
    app = create_app()
    settings = replace(get_settings(), data_dir=tmp_path)
    monkeypatch.setattr(timetable_service, "get_settings", lambda: settings)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_session_module.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def teacher(session_factory: sessionmaker[Session]) -> User:
    with session_factory() as db:
        user = User(
            username="teacher",
            display_name="测试教师",
            password_hash=hash_password("teacher123"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
