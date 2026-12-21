"""命令行入口：初始化数据库、创建默认账号、重置密码。

用法：
    python -m app.cli init
    python -m app.cli set-password --username teacher --password 新密码
"""

from __future__ import annotations

import argparse
import getpass

from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select

from app.core.config import BACKEND_DIR, get_settings
from app.core.security import hash_password
from app.db.session import get_session_factory, reset_engine
from app.models import User, UserSession


def _alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    return config


def upgrade_database() -> None:
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    command.upgrade(_alembic_config(), "head")


def init_database() -> None:
    settings = get_settings()
    upgrade_database()
    reset_engine()
    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(func.lower(User.username) == settings.default_username.lower()))
        if user is not None:
            print(f"数据库已就绪，账号 {user.username} 已存在。")
            return
        db.add(
            User(
                username=settings.default_username,
                display_name=settings.default_display_name,
                password_hash=hash_password(settings.default_password),
            )
        )
        db.commit()
        print("数据库初始化完成。")
        print(f"登录账号：{settings.default_username}")
        print(f"初始密码：{settings.default_password}")
        print("首次登录后请到「设置」修改密码。")
    finally:
        db.close()


def set_password(username: str, password: str | None) -> None:
    upgrade_database()
    reset_engine()
    if password is None:
        password = getpass.getpass("请输入新密码（至少 8 位）：")
    if len(password) < 8:
        raise SystemExit("新密码至少需要 8 个字符。")
    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
        if user is None:
            raise SystemExit(f"账号不存在：{username}")
        user.password_hash = hash_password(password)
        user.failed_login_attempts = 0
        user.locked_until = None
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.commit()
        print(f"账号 {user.username} 的密码已更新，原有登录会话已失效。")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="教师工作台后端维护命令")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init", help="执行数据库迁移并创建默认账号")
    password_parser = subparsers.add_parser("set-password", help="重置账号密码")
    password_parser.add_argument("--username", default=get_settings().default_username)
    password_parser.add_argument("--password", default=None)
    args = parser.parse_args()

    if args.command == "init":
        init_database()
    elif args.command == "set-password":
        set_password(args.username, args.password)


if __name__ == "__main__":
    main()
