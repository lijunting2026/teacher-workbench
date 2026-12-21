"""通知中心服务：统一创建、合并、稍后、今天关闭与已读。"""

from __future__ import annotations

from datetime import datetime, time, timedelta
import json
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import local_to_utc, utc_to_local, utcnow
from app.models import Notification, WellnessState
from app.services.errors import TodayError

ACTIVE_STATUSES = ("unread", "snoozed", "queued")
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


def _now() -> datetime:
    return utcnow()


def _json_loads(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def notification_dict(item: Notification) -> dict[str, Any]:
    return {
        "id": item.id,
        "notify_type": item.notify_type,
        "title": item.title,
        "body": item.body,
        "priority": item.priority,
        "source": item.source,
        "status": item.status,
        "payload": _json_loads(item.payload_json),
        "created_at": utc_to_local(item.created_at),
        "snooze_until": utc_to_local(item.snooze_until) if item.snooze_until else None,
        "read_at": utc_to_local(item.read_at) if item.read_at else None,
    }


def create_notification(
    db: Session,
    *,
    owner_id: str,
    notify_type: str,
    title: str,
    body: str = "",
    priority: str = "normal",
    source: str = "system",
    payload: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
    status: str = "unread",
    snooze_until: datetime | None = None,
    scheduled_at: datetime | None = None,
    now: datetime | None = None,
    commit: bool = False,
) -> Notification:
    now = now or _now()
    if dedupe_key:
        existing = db.scalars(
            select(Notification).where(
                Notification.owner_id == owner_id,
                Notification.dedupe_key == dedupe_key,
            )
        ).first()
        if existing is not None:
            return existing
    item = Notification(
        owner_id=owner_id,
        notify_type=notify_type,
        title=title,
        body=body,
        priority=priority,
        source=source,
        payload_json=json.dumps(payload or {}, ensure_ascii=False),
        dedupe_key=dedupe_key,
        scheduled_at=scheduled_at or now,
        sent_at=now if status == "unread" else None,
        status=status,
        snooze_until=snooze_until,
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    if commit:
        db.commit()
        db.refresh(item)
    return item


def find_active(
    db: Session,
    *,
    owner_id: str,
    notify_types: Iterable[str],
    include_queued: bool = True,
) -> list[Notification]:
    types = list(notify_types)
    statuses = ACTIVE_STATUSES if include_queued else ("unread", "snoozed")
    return list(
        db.scalars(
            select(Notification)
            .where(
                Notification.owner_id == owner_id,
                Notification.notify_type.in_(types),
                Notification.status.in_(statuses),
            )
            .order_by(Notification.created_at.desc())
        ).all()
    )


def reactivate_snoozed(db: Session, *, owner_id: str, now: datetime) -> int:
    count = 0
    items = db.scalars(
        select(Notification).where(
            Notification.owner_id == owner_id,
            Notification.status == "snoozed",
            Notification.snooze_until.is_not(None),
            Notification.snooze_until <= now,
        )
    ).all()
    for item in items:
        item.status = "unread"
        item.snooze_until = None
        item.sent_at = now
        item.updated_at = now
        count += 1
    return count


def expire_dismissed_days(db: Session, *, owner_id: str, now: datetime) -> int:
    today_local = utc_to_local(now).date()
    count = 0
    items = db.scalars(
        select(Notification).where(
            Notification.owner_id == owner_id,
            Notification.status == "dismissed_today",
        )
    ).all()
    for item in items:
        if utc_to_local(item.created_at).date() < today_local:
            item.status = "done"
            item.updated_at = now
            count += 1
    return count


def complete_active(
    db: Session,
    *,
    owner_id: str,
    notify_types: Iterable[str],
    now: datetime | None = None,
) -> int:
    now = now or _now()
    items = find_active(db, owner_id=owner_id, notify_types=notify_types)
    for item in items:
        item.status = "done"
        item.read_at = now
        item.snooze_until = None
        item.updated_at = now
    return len(items)


def release_queued_wellness(
    db: Session,
    *,
    owner_id: str,
    now: datetime | None = None,
) -> Notification | None:
    now = now or _now()
    queued = list(
        db.scalars(
            select(Notification)
            .where(
                Notification.owner_id == owner_id,
                Notification.source == "wellness",
                Notification.status == "queued",
            )
            .order_by(Notification.created_at.asc())
        ).all()
    )
    if not queued:
        return None
    types = {item.notify_type for item in queued}
    existing = find_active(
        db,
        owner_id=owner_id,
        notify_types=("wellness_combined",),
    )
    combined = existing[0] if existing else None
    if combined is None:
        if "sedentary" in types and "water" in types:
            title = "课堂/会议结束了，起身活动并补点水"
            body = "刚才的久坐和喝水提醒已静默，现在合并补一次。活动一下，再喝几口水。"
        elif "sedentary" in types:
            title = "课堂/会议结束了，起来活动一下"
            body = "刚才的久坐提醒已静默，现在合并补一次。"
        else:
            title = "课堂/会议结束了，记得补点水"
            body = "刚才的喝水提醒已静默，现在合并补一次。"
        combined = create_notification(
            db,
            owner_id=owner_id,
            notify_type="wellness_combined",
            title=title,
            body=body,
            priority="normal",
            source="wellness",
            payload={"types": sorted(types), "merged_from": [item.id for item in queued]},
            dedupe_key=f"wellness:combined:{utc_to_local(now).date().isoformat()}",
            now=now,
        )
    for item in queued:
        item.status = "done"
        item.read_at = now
        item.updated_at = now
    return combined


def list_notifications(
    db: Session,
    *,
    owner_id: str,
    now: datetime | None = None,
    limit: int = 60,
) -> dict[str, Any]:
    now = now or _now()
    changed = reactivate_snoozed(db, owner_id=owner_id, now=now)
    changed += expire_dismissed_days(db, owner_id=owner_id, now=now)
    if changed:
        db.commit()
    items = list(
        db.scalars(
            select(Notification)
            .where(Notification.owner_id == owner_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        ).all()
    )
    items.sort(
        key=lambda item: (
            0 if item.status in ACTIVE_STATUSES else 1,
            PRIORITY_ORDER.get(item.priority, 1),
            -item.created_at.timestamp(),
        )
    )
    unread_count = sum(1 for item in items if item.status == "unread")
    queued_count = sum(1 for item in items if item.status == "queued")
    return {
        "items": [notification_dict(item) for item in items],
        "unread_count": unread_count,
        "queued_count": queued_count,
    }


def _find_owned(db: Session, *, owner_id: str, notification_id: str) -> Notification:
    item = db.get(Notification, notification_id)
    if item is None or item.owner_id != owner_id:
        raise TodayError("通知不存在", 404)
    return item


def mark_read(
    db: Session,
    *,
    owner_id: str,
    notification_id: str,
    now: datetime | None = None,
) -> Notification:
    now = now or _now()
    item = _find_owned(db, owner_id=owner_id, notification_id=notification_id)
    item.status = "read"
    item.read_at = now
    item.snooze_until = None
    item.updated_at = now
    db.commit()
    db.refresh(item)
    return item


def mark_all_read(db: Session, *, owner_id: str, now: datetime | None = None) -> int:
    now = now or _now()
    items = db.scalars(
        select(Notification).where(
            Notification.owner_id == owner_id,
            Notification.status == "unread",
        )
    ).all()
    for item in items:
        item.status = "read"
        item.read_at = now
        item.updated_at = now
    db.commit()
    return len(items)


def _wellness_state_for_notification(db: Session, owner_id: str) -> WellnessState | None:
    return db.get(WellnessState, owner_id)


def snooze(
    db: Session,
    *,
    owner_id: str,
    notification_id: str,
    minutes: int = 10,
    now: datetime | None = None,
) -> Notification:
    now = now or _now()
    minutes = max(1, min(int(minutes), 180))
    item = _find_owned(db, owner_id=owner_id, notification_id=notification_id)
    until = now + timedelta(minutes=minutes)
    item.status = "snoozed"
    item.snooze_until = until
    item.updated_at = now
    state = _wellness_state_for_notification(db, owner_id)
    if state is not None:
        if item.notify_type == "sedentary":
            state.sedentary_snooze_until = until
        elif item.notify_type == "water":
            state.water_snooze_until = until
        elif item.notify_type == "wellness_combined":
            state.sedentary_snooze_until = until
            state.water_snooze_until = until
        elif item.notify_type in {"late_night", "late_night_hard"}:
            state.late_night_snooze_until = until
    db.commit()
    db.refresh(item)
    return item


def dismiss_today(
    db: Session,
    *,
    owner_id: str,
    notification_id: str,
    now: datetime | None = None,
) -> Notification:
    now = now or _now()
    item = _find_owned(db, owner_id=owner_id, notification_id=notification_id)
    local_day = utc_to_local(now).date()
    end_local = datetime.combine(local_day + timedelta(days=1), time.min, tzinfo=utc_to_local(now).tzinfo)
    item.status = "dismissed_today"
    item.snooze_until = local_to_utc(end_local)
    item.read_at = now
    item.updated_at = now
    state = _wellness_state_for_notification(db, owner_id)
    if state is not None:
        if item.notify_type == "sedentary":
            state.sedentary_muted_date = local_day
        elif item.notify_type == "water":
            state.water_muted_date = local_day
        elif item.notify_type == "wellness_combined":
            state.sedentary_muted_date = local_day
            state.water_muted_date = local_day
        elif item.notify_type in {"late_night", "late_night_hard"}:
            state.late_night_muted_date = local_day
    db.commit()
    db.refresh(item)
    return item


def unread_count(db: Session, *, owner_id: str) -> int:
    return len(
        db.scalars(
            select(Notification.id).where(
                Notification.owner_id == owner_id,
                Notification.status == "unread",
            )
        ).all()
    )
