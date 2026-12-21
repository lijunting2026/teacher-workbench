"""时间工具：认证与审计统一使用无时区的 UTC 时间。"""

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
