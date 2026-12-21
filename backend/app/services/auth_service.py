"""认证服务：登录保护、会话管理与密码修改。"""

from __future__ import annotations

from datetime import timedelta
import math

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_session_token, hash_password, hash_token, verify_password
from app.core.time import utcnow
from app.models import User, UserSession
from app.services.errors import AuthError


def _normalize_username(username: str) -> str:
    return username.strip().lower()


def login(db: Session, username: str, password: str) -> tuple[User, str]:
    settings = get_settings()
    normalized = _normalize_username(username)
    user = db.scalar(select(User).where(func.lower(User.username) == normalized))
    now = utcnow()

    if user is not None and user.locked_until is not None:
        if user.locked_until > now:
            remaining = max(1, math.ceil((user.locked_until - now).total_seconds() / 60))
            raise AuthError(f"连续登录失败次数过多，请 {remaining} 分钟后再试", 429)
        user.locked_until = None
        user.failed_login_attempts = 0

    password_ok = user is not None and verify_password(password, user.password_hash)
    if not password_ok:
        if user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.login_max_failures:
                user.failed_login_attempts = 0
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                db.commit()
                raise AuthError(
                    f"连续登录失败 {settings.login_max_failures} 次，账号已锁定 {settings.login_lock_minutes} 分钟",
                    429,
                )
            db.commit()
        raise AuthError("用户名或密码错误", 401)

    if user is None:
        raise AuthError("用户名或密码错误", 401)
    if not user.is_active:
        raise AuthError("账号已停用，请联系管理员", 403)

    user.failed_login_attempts = 0
    user.locked_until = None
    token = generate_session_token()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(days=settings.session_ttl_days),
        )
    )
    db.commit()
    db.refresh(user)
    return user, token


def resolve_session(db: Session, token: str) -> tuple[User, UserSession]:
    if not token:
        raise AuthError("未登录或登录已过期", 401)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None:
        raise AuthError("未登录或登录已过期", 401)
    if session.expires_at <= utcnow():
        db.delete(session)
        db.commit()
        raise AuthError("登录已过期，请重新登录", 401)
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        db.delete(session)
        db.commit()
        raise AuthError("登录状态已失效，请重新登录", 401)
    return user, session


def revoke_session(db: Session, token: str) -> None:
    if not token:
        return
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is not None:
        db.delete(session)
        db.commit()


def change_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
    current_token: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AuthError("当前密码不正确", 400)
    if current_password == new_password:
        raise AuthError("新密码不能与当前密码相同", 400)
    if len(new_password) < 8:
        raise AuthError("新密码至少需要 8 个字符", 400)

    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == user.id,
            UserSession.token_hash != hash_token(current_token),
        )
    )
    db.commit()
    db.refresh(user)
