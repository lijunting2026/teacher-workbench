"""API 公共依赖。"""

from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models import User
from app.services.auth_service import resolve_session
from app.services.errors import AuthError


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(get_settings().session_cookie_name, "")
    if not token:
        raise AuthError("未登录或登录已过期", 401)
    user, _session = resolve_session(db, token)
    return user
