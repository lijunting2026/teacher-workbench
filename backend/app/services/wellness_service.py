"""健康提醒服务：活跃时长、久坐、喝水、深夜提醒与状态联动。"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import SHANGHAI_TZ, hhmm_minutes, local_to_utc, parse_hhmm, utc_to_local, utcnow
from app.models import (
    HydrationLog,
    Notification,
    User,
    WellnessEvent,
    WellnessSetting,
    WellnessState,
)
from app.services import notification_service, status_service
from app.services.errors import TodayError

DEFAULT_QUIET_RANGES = [["12:30", "13:30"]]
HEARTBEAT_GAP_SECONDS = 300
MAX_HEARTBEAT_DELTA_SECONDS = 120
REMINDER_TYPES = {"sedentary", "water", "late_night", "late_night_hard", "wellness_combined"}


def _utcnow() -> datetime:
    return utcnow()


def _quiet_ranges(raw: str) -> list[list[str]]:
    try:
        value = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return [list(item) for item in DEFAULT_QUIET_RANGES]
    if not isinstance(value, list):
        return [list(item) for item in DEFAULT_QUIET_RANGES]
    result: list[list[str]] = []
    for item in value:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            result.append([str(item[0]), str(item[1])])
    return result


def settings_dict(setting: WellnessSetting) -> dict[str, Any]:
    return {
        "work_start": setting.work_start,
        "work_end": setting.work_end,
        "quiet_ranges": _quiet_ranges(setting.quiet_ranges_json),
        "sedentary_minutes": setting.sedentary_minutes,
        "water_minutes": setting.water_minutes,
        "max_water_per_day": setting.max_water_per_day,
        "late_night_time": setting.late_night_time,
        "late_night_hard_time": setting.late_night_hard_time,
        "weekend_mode": setting.weekend_mode,
        "sound_enabled": setting.sound_enabled,
        "updated_at": utc_to_local(setting.updated_at),
    }


def ensure_setting(db: Session, owner_id: str) -> WellnessSetting:
    setting = db.get(WellnessSetting, owner_id)
    if setting is None:
        setting = WellnessSetting(
            owner_id=owner_id,
            quiet_ranges_json=json.dumps(DEFAULT_QUIET_RANGES, ensure_ascii=False),
        )
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def ensure_state(db: Session, owner_id: str) -> WellnessState:
    state = db.get(WellnessState, owner_id)
    if state is None:
        state = WellnessState(owner_id=owner_id)
        db.add(state)
        db.commit()
        db.refresh(state)
    return state


def _validate_time(value: str, label: str) -> str:
    try:
        hour, minute = parse_hhmm(value)
    except (ValueError, TypeError):
        raise TodayError(f"{label}格式应为 HH:MM", 400)
    return f"{hour:02d}:{minute:02d}"


def update_settings(
    db: Session,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    setting = ensure_setting(db, user.id)
    if payload.get("work_start") is not None:
        setting.work_start = _validate_time(str(payload["work_start"]), "工作开始时间")
    if payload.get("work_end") is not None:
        setting.work_end = _validate_time(str(payload["work_end"]), "工作结束时间")
    if hhmm_minutes(setting.work_start) >= hhmm_minutes(setting.work_end):
        raise TodayError("工作结束时间必须晚于开始时间", 400)
    if payload.get("quiet_ranges") is not None:
        ranges = payload["quiet_ranges"]
        if not isinstance(ranges, list):
            raise TodayError("安静时段格式不正确", 400)
        normalized: list[list[str]] = []
        for item in ranges:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise TodayError("安静时段格式不正确", 400)
            start = _validate_time(str(item[0]), "安静开始时间")
            end = _validate_time(str(item[1]), "安静结束时间")
            if start != end:
                normalized.append([start, end])
        setting.quiet_ranges_json = json.dumps(normalized, ensure_ascii=False)
    if payload.get("sedentary_minutes") is not None:
        value = int(payload["sedentary_minutes"])
        if not (10 <= value <= 240):
            raise TodayError("久坐提醒间隔应在 10—240 分钟之间", 400)
        setting.sedentary_minutes = value
    if payload.get("water_minutes") is not None:
        value = int(payload["water_minutes"])
        if not (10 <= value <= 240):
            raise TodayError("喝水提醒间隔应在 10—240 分钟之间", 400)
        setting.water_minutes = value
    if payload.get("max_water_per_day") is not None:
        value = int(payload["max_water_per_day"])
        if not (1 <= value <= 20):
            raise TodayError("每日喝水提醒上限应在 1—20 次之间", 400)
        setting.max_water_per_day = value
    if payload.get("late_night_time") is not None:
        setting.late_night_time = _validate_time(str(payload["late_night_time"]), "深夜提醒时间")
    if payload.get("late_night_hard_time") is not None:
        setting.late_night_hard_time = _validate_time(
            str(payload["late_night_hard_time"]), "强提醒时间"
        )
    if payload.get("weekend_mode") is not None:
        setting.weekend_mode = bool(payload["weekend_mode"])
    if payload.get("sound_enabled") is not None:
        setting.sound_enabled = bool(payload["sound_enabled"])
    setting.updated_at = _utcnow()
    db.commit()
    db.refresh(setting)
    return settings_dict(setting)


def _day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min, tzinfo=SHANGHAI_TZ)
    end_local = start_local + timedelta(days=1)
    return local_to_utc(start_local), local_to_utc(end_local)


def _water_count_today(db: Session, owner_id: str, now: datetime) -> int:
    local_day = utc_to_local(now).date()
    start_utc, end_utc = _day_bounds_utc(local_day)
    return int(
        db.scalar(
            select(func.count(HydrationLog.id)).where(
                HydrationLog.owner_id == owner_id,
                HydrationLog.logged_at >= start_utc,
                HydrationLog.logged_at < end_utc,
            )
        )
        or 0
    )


def _log_event(
    db: Session,
    *,
    owner_id: str,
    event_type: str,
    action: str,
    now: datetime,
    snooze_until: datetime | None = None,
    meta: dict[str, Any] | None = None,
) -> WellnessEvent:
    event = WellnessEvent(
        owner_id=owner_id,
        event_type=event_type,
        action=action,
        scheduled_at=now,
        shown_at=now if action in {"shown", "queued"} else None,
        snooze_until=snooze_until,
        meta_json=json.dumps(meta or {}, ensure_ascii=False),
        created_at=now,
    )
    db.add(event)
    return event


def _has_active_reminder(db: Session, owner_id: str, reminder_type: str) -> bool:
    items = notification_service.find_active(
        db,
        owner_id=owner_id,
        notify_types=(reminder_type, "wellness_combined"),
    )
    for item in items:
        if item.notify_type == reminder_type:
            return True
        if item.notify_type == "wellness_combined":
            try:
                payload = json.loads(item.payload_json or "{}")
            except json.JSONDecodeError:
                payload = {}
            if reminder_type in (payload.get("types") or []):
                return True
    return False


def _is_quiet(now_minutes: int, ranges: list[list[str]]) -> bool:
    for start_text, end_text in ranges:
        try:
            start = hhmm_minutes(start_text)
            end = hhmm_minutes(end_text)
        except ValueError:
            continue
        if start <= end:
            if start <= now_minutes < end:
                return True
        elif now_minutes >= start or now_minutes < end:
            return True
    return False


def get_wellness_today(
    db: Session,
    user: User,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    local = utc_to_local(now)
    local_day = local.date()
    now_minutes = local.hour * 60 + local.minute
    now_hm = local.strftime("%H:%M")
    setting = ensure_setting(db, user.id)
    state = ensure_state(db, user.id)
    status = status_service.get_current_status(db, user=user, now_utc=now)

    changed = notification_service.reactivate_snoozed(db, owner_id=user.id, now=now)
    changed += notification_service.expire_dismissed_days(db, owner_id=user.id, now=now)

    is_active = (
        state.active_since is not None
        and state.last_heartbeat_at is not None
        and (now - state.last_heartbeat_at).total_seconds() <= HEARTBEAT_GAP_SECONDS
    )
    if not is_active and (
        state.active_since is not None
        or state.active_seconds
        or state.sedentary_seconds
        or state.water_seconds
    ):
        state.active_since = None
        state.last_heartbeat_at = None
        state.active_seconds = 0
        state.sedentary_seconds = 0
        state.water_seconds = 0
        state.updated_at = now
        changed += 1

    if state.sedentary_snooze_until is not None and state.sedentary_snooze_until <= now:
        state.sedentary_snooze_until = None
        changed += 1
    if state.water_snooze_until is not None and state.water_snooze_until <= now:
        state.water_snooze_until = None
        changed += 1
    if state.late_night_snooze_until is not None and state.late_night_snooze_until <= now:
        state.late_night_snooze_until = None
        changed += 1

    is_weekend = local.weekday() >= 5
    weekend_enabled = (not is_weekend) or setting.weekend_mode
    factor = 1.25 if is_weekend else 1.0
    in_work_hours = (
        hhmm_minutes(setting.work_start) <= now_minutes < hhmm_minutes(setting.work_end)
    )
    quiet = _is_quiet(now_minutes, _quiet_ranges(setting.quiet_ranges_json))
    silent = bool(status.get("silent"))
    pause_sedentary = bool(status.get("pause_sedentary")) or bool(status.get("pause_all"))
    pause_all = bool(status.get("pause_all"))

    water_count = _water_count_today(db, user.id, now)
    sedentary_threshold = int(setting.sedentary_minutes * 60 * factor)
    water_threshold = int(setting.water_minutes * 60 * factor)

    sedentary_muted = state.sedentary_muted_date == local_day
    water_muted = state.water_muted_date == local_day
    sedentary_snoozed = (
        state.sedentary_snooze_until is not None and state.sedentary_snooze_until > now
    )
    water_snoozed = state.water_snooze_until is not None and state.water_snooze_until > now

    base_allowed = is_active and in_work_hours and not quiet and weekend_enabled
    raw_sedentary_due = (
        bool(base_allowed and not pause_sedentary and not pause_all)
        and state.sedentary_seconds >= sedentary_threshold
    )
    raw_water_due = (
        bool(base_allowed and not pause_all)
        and state.water_seconds >= water_threshold
        and water_count < setting.max_water_per_day
    )

    if base_allowed and not pause_all:
        sedentary_eligible = raw_sedentary_due and not sedentary_muted and not sedentary_snoozed
        water_eligible = raw_water_due and not water_muted and not water_snoozed
        if (
            not silent
            and sedentary_eligible
            and water_eligible
            and not _has_active_reminder(db, user.id, "sedentary")
            and not _has_active_reminder(db, user.id, "water")
        ):
            notification_service.create_notification(
                db,
                owner_id=user.id,
                notify_type="wellness_combined",
                title="该起身活动，也别忘了喝水",
                body=(
                    f"已连续活跃约 {round(state.active_seconds / 60)} 分钟。"
                    "站起来走一走，再喝几口水。"
                ),
                priority="normal",
                source="wellness",
                payload={"reminder_type": "wellness_combined", "types": ["sedentary", "water"]},
                now=now,
            )
            _log_event(
                db,
                owner_id=user.id,
                event_type="wellness_combined",
                action="shown",
                now=now,
                meta={"types": ["sedentary", "water"]},
            )
            changed += 1
            sedentary_eligible = False
            water_eligible = False
        if silent:
            if sedentary_eligible and not _has_active_reminder(db, user.id, "sedentary"):
                notification_service.create_notification(
                    db,
                    owner_id=user.id,
                    notify_type="sedentary",
                    title="该起身活动一下了",
                    body=(
                        f"已连续活跃约 {round(state.active_seconds / 60)} 分钟。"
                        "当前处于课堂/会议状态，提醒已静默，结束后合并补发。"
                    ),
                    priority="normal",
                    source="wellness",
                    payload={"reminder_type": "sedentary", "queued": True},
                    status="queued",
                    now=now,
                )
                _log_event(
                    db,
                    owner_id=user.id,
                    event_type="sedentary",
                    action="queued",
                    now=now,
                )
                changed += 1
            if water_eligible and not _has_active_reminder(db, user.id, "water"):
                notification_service.create_notification(
                    db,
                    owner_id=user.id,
                    notify_type="water",
                    title="该喝点水了",
                    body=(
                        f"今天已喝水 {water_count}/{setting.max_water_per_day} 次。"
                        "当前处于课堂/会议状态，提醒已静默，结束后合并补发。"
                    ),
                    priority="normal",
                    source="wellness",
                    payload={"reminder_type": "water", "queued": True},
                    status="queued",
                    now=now,
                )
                _log_event(
                    db,
                    owner_id=user.id,
                    event_type="water",
                    action="queued",
                    now=now,
                )
                changed += 1
        else:
            if sedentary_eligible and not _has_active_reminder(db, user.id, "sedentary"):
                notification_service.create_notification(
                    db,
                    owner_id=user.id,
                    notify_type="sedentary",
                    title="该起身活动一下了",
                    body=(
                        f"已连续活跃约 {round(state.active_seconds / 60)} 分钟。"
                        "站起来走一走，放松眼睛和肩颈。"
                    ),
                    priority="normal",
                    source="wellness",
                    payload={"reminder_type": "sedentary"},
                    now=now,
                )
                _log_event(
                    db,
                    owner_id=user.id,
                    event_type="sedentary",
                    action="shown",
                    now=now,
                )
                changed += 1
            if water_eligible and not _has_active_reminder(db, user.id, "water"):
                notification_service.create_notification(
                    db,
                    owner_id=user.id,
                    notify_type="water",
                    title="该喝点水了",
                    body=(
                        f"今天已喝水 {water_count}/{setting.max_water_per_day} 次。"
                        "补充一点水分，让注意力更稳定。"
                    ),
                    priority="normal",
                    source="wellness",
                    payload={"reminder_type": "water"},
                    now=now,
                )
                _log_event(
                    db,
                    owner_id=user.id,
                    event_type="water",
                    action="shown",
                    now=now,
                )
                changed += 1
            merged = notification_service.release_queued_wellness(db, owner_id=user.id, now=now)
            if merged is not None:
                _log_event(
                    db,
                    owner_id=user.id,
                    event_type="wellness_combined",
                    action="merged",
                    now=now,
                    meta={"notification_id": merged.id},
                )
                changed += 1

    late_minutes = hhmm_minutes(setting.late_night_time)
    hard_minutes = hhmm_minutes(setting.late_night_hard_time)
    if now_minutes < 5 * 60:
        effective_minutes = now_minutes + 24 * 60
        night_day = local_day - timedelta(days=1)
    else:
        effective_minutes = now_minutes
        night_day = local_day
    late_due = effective_minutes >= late_minutes
    hard_due = effective_minutes >= max(hard_minutes, late_minutes)
    late_muted = state.late_night_muted_date == night_day
    late_snoozed = state.late_night_snooze_until is not None and state.late_night_snooze_until > now
    if is_active and not pause_all and not late_muted and not late_snoozed:
        if hard_due and state.late_night_hard_notified_date != night_day:
            for existing in notification_service.find_active(
                db,
                owner_id=user.id,
                notify_types=("late_night",),
            ):
                existing.status = "done"
                existing.read_at = now
                existing.updated_at = now
            notification_service.create_notification(
                db,
                owner_id=user.id,
                notify_type="late_night_hard",
                title="已经 23:30 了，早点休息吧",
                body="深夜工作很辛苦，保存今天，给自己留一点休息时间。",
                priority="high",
                source="wellness",
                payload={"reminder_type": "late_night_hard"},
                dedupe_key=f"wellness:late_night_hard:{night_day.isoformat()}",
                now=now,
            )
            state.late_night_hard_notified_date = night_day
            state.late_night_notified_date = night_day
            _log_event(
                db,
                owner_id=user.id,
                event_type="late_night_hard",
                action="shown",
                now=now,
            )
            changed += 1
        elif late_due and state.late_night_notified_date != night_day:
            notification_service.create_notification(
                db,
                owner_id=user.id,
                notify_type="late_night",
                title="已经 22:30 了，注意休息",
                body="工作再忙也要留点时间放松。可以保存今天，或再忙 15 分钟。",
                priority="normal",
                source="wellness",
                payload={"reminder_type": "late_night"},
                dedupe_key=f"wellness:late_night:{night_day.isoformat()}",
                now=now,
            )
            state.late_night_notified_date = night_day
            _log_event(
                db,
                owner_id=user.id,
                event_type="late_night",
                action="shown",
                now=now,
            )
            changed += 1

    if changed:
        state.updated_at = now
        db.commit()

    suppression_reason = ""
    if pause_all:
        suppression_reason = f"当前状态「{status.get('name')}」已暂停健康提醒"
    elif silent:
        suppression_reason = f"当前状态「{status.get('name')}」中，提醒静默排队"
    elif not in_work_hours:
        suppression_reason = "当前不在工作时段"
    elif not weekend_enabled:
        suppression_reason = "周末提醒已关闭"
    elif quiet:
        suppression_reason = "当前处于安静时段，提醒暂缓"

    queued_count = len(
        db.scalars(
            select(Notification.id).where(
                Notification.owner_id == user.id,
                Notification.source == "wellness",
                Notification.status == "queued",
            )
        ).all()
    )
    visible_notices: list[dict[str, Any]] = []
    if not silent and not pause_all:
        active_notices = notification_service.find_active(
            db,
            owner_id=user.id,
            notify_types=(
                "sedentary",
                "water",
                "late_night",
                "late_night_hard",
                "wellness_combined",
            ),
            include_queued=False,
        )
        for item in active_notices[:4]:
            if item.status == "unread":
                visible_notices.append(notification_service.notification_dict(item))

    return {
        "date": local_day,
        "now": now_hm,
        "active_seconds": state.active_seconds,
        "active_minutes": round(state.active_seconds / 60, 1),
        "is_active": is_active,
        "sedentary": {
            "elapsed_minutes": round(state.sedentary_seconds / 60, 1),
            "target_minutes": setting.sedentary_minutes,
            "remaining_minutes": max(
                0.0, round((sedentary_threshold - state.sedentary_seconds) / 60, 1)
            ),
            "due": raw_sedentary_due,
            "paused": pause_sedentary,
            "snoozed_until": utc_to_local(state.sedentary_snooze_until)
            if state.sedentary_snooze_until
            else None,
            "muted_today": sedentary_muted,
        },
        "water": {
            "elapsed_minutes": round(state.water_seconds / 60, 1),
            "target_minutes": setting.water_minutes,
            "remaining_minutes": max(0.0, round((water_threshold - state.water_seconds) / 60, 1)),
            "count_today": water_count,
            "max_per_day": setting.max_water_per_day,
            "due": raw_water_due,
            "paused": pause_all,
            "snoozed_until": utc_to_local(state.water_snooze_until)
            if state.water_snooze_until
            else None,
            "muted_today": water_muted,
        },
        "late_night": {
            "threshold": setting.late_night_time,
            "hard_threshold": setting.late_night_hard_time,
            "due": late_due,
            "hard_due": hard_due,
            "muted_today": late_muted,
            "snoozed_until": utc_to_local(state.late_night_snooze_until)
            if state.late_night_snooze_until
            else None,
        },
        "settings": settings_dict(setting),
        "suppressed": bool(suppression_reason),
        "suppression_reason": suppression_reason,
        "queued_count": queued_count,
        "notices": visible_notices,
    }


def heartbeat(
    db: Session,
    user: User,
    *,
    active: bool,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    state = ensure_state(db, user.id)
    status = status_service.get_current_status(db, user=user, now_utc=now)
    if not active:
        state.active_since = None
        state.last_heartbeat_at = None
        state.active_seconds = 0
        state.sedentary_seconds = 0
        state.water_seconds = 0
        state.updated_at = now
        db.commit()
        return get_wellness_today(db, user, now_utc=now)

    delta = 0
    if state.last_heartbeat_at is not None:
        gap = (now - state.last_heartbeat_at).total_seconds()
        if 0 <= gap <= HEARTBEAT_GAP_SECONDS and state.active_since is not None:
            delta = min(gap, MAX_HEARTBEAT_DELTA_SECONDS)
        else:
            state.active_seconds = 0
            state.sedentary_seconds = 0
            state.water_seconds = 0
            state.active_since = now
    else:
        state.active_since = now
        state.active_seconds = 0
        state.sedentary_seconds = 0
        state.water_seconds = 0
    if delta > 0:
        delta_int = int(round(delta))
        if not status.get("pause_all"):
            state.active_seconds += delta_int
            state.water_seconds += delta_int
            if not status.get("pause_sedentary"):
                state.sedentary_seconds += delta_int
    state.last_heartbeat_at = now
    state.updated_at = now
    db.commit()
    return get_wellness_today(db, user, now_utc=now)


def take_break(
    db: Session,
    user: User,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    state = ensure_state(db, user.id)
    state.sedentary_seconds = 0
    state.last_break_at = now
    state.sedentary_snooze_until = None
    state.sedentary_muted_date = None
    state.updated_at = now
    notification_service.complete_active(
        db,
        owner_id=user.id,
        notify_types=("sedentary", "wellness_combined"),
        now=now,
    )
    _log_event(
        db,
        owner_id=user.id,
        event_type="sedentary",
        action="done",
        now=now,
    )
    db.commit()
    return get_wellness_today(db, user, now_utc=now)


def log_water(
    db: Session,
    user: User,
    *,
    amount_ml: int = 250,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    amount_ml = max(50, min(int(amount_ml), 1500))
    state = ensure_state(db, user.id)
    db.add(
        HydrationLog(
            owner_id=user.id,
            logged_at=now,
            amount_ml=amount_ml,
            source="manual",
            created_at=now,
        )
    )
    state.water_seconds = 0
    state.last_water_at = now
    state.water_snooze_until = None
    state.water_muted_date = None
    state.updated_at = now
    notification_service.complete_active(
        db,
        owner_id=user.id,
        notify_types=("water", "wellness_combined"),
        now=now,
    )
    _log_event(
        db,
        owner_id=user.id,
        event_type="water",
        action="done",
        now=now,
        meta={"amount_ml": amount_ml},
    )
    db.commit()
    return get_wellness_today(db, user, now_utc=now)


def _match_notify_types(reminder_type: str) -> tuple[str, ...]:
    if reminder_type == "sedentary":
        return ("sedentary",)
    if reminder_type == "water":
        return ("water",)
    if reminder_type == "late_night":
        return ("late_night",)
    if reminder_type == "late_night_hard":
        return ("late_night", "late_night_hard")
    if reminder_type == "wellness_combined":
        return ("wellness_combined",)
    raise TodayError("未知的提醒类型", 400)


def snooze(
    db: Session,
    user: User,
    *,
    reminder_type: str,
    minutes: int = 10,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    minutes = max(1, min(int(minutes), 180))
    notify_types = _match_notify_types(reminder_type)
    until = now + timedelta(minutes=minutes)
    state = ensure_state(db, user.id)
    if reminder_type == "sedentary":
        state.sedentary_snooze_until = until
    elif reminder_type == "water":
        state.water_snooze_until = until
    elif reminder_type == "wellness_combined":
        state.sedentary_snooze_until = until
        state.water_snooze_until = until
    else:
        state.late_night_snooze_until = until
    for item in notification_service.find_active(db, owner_id=user.id, notify_types=notify_types):
        item.status = "snoozed"
        item.snooze_until = until
        item.updated_at = now
    _log_event(
        db,
        owner_id=user.id,
        event_type=reminder_type,
        action="snooze",
        now=now,
        snooze_until=until,
        meta={"minutes": minutes},
    )
    state.updated_at = now
    db.commit()
    return get_wellness_today(db, user, now_utc=now)


def _end_of_local_day_utc(now: datetime) -> datetime:
    local = utc_to_local(now)
    end_local = datetime.combine(local.date() + timedelta(days=1), time.min, tzinfo=local.tzinfo)
    return local_to_utc(end_local)


def dismiss_today(
    db: Session,
    user: User,
    *,
    reminder_type: str,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    notify_types = _match_notify_types(reminder_type)
    local_day = utc_to_local(now).date()
    state = ensure_state(db, user.id)
    if reminder_type == "sedentary":
        state.sedentary_muted_date = local_day
    elif reminder_type == "water":
        state.water_muted_date = local_day
    elif reminder_type == "wellness_combined":
        state.sedentary_muted_date = local_day
        state.water_muted_date = local_day
    else:
        state.late_night_muted_date = local_day
    end_utc = _end_of_local_day_utc(now)
    for item in notification_service.find_active(db, owner_id=user.id, notify_types=notify_types):
        item.status = "dismissed_today"
        item.snooze_until = end_utc
        item.read_at = now
        item.updated_at = now
    _log_event(
        db,
        owner_id=user.id,
        event_type=reminder_type,
        action="muted_today",
        now=now,
    )
    state.updated_at = now
    db.commit()
    return get_wellness_today(db, user, now_utc=now)
