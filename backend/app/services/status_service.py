"""教师状态服务：课表自动推断、手动覆盖、到期自动恢复与延长。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import local_now, local_to_utc, utc_to_local, utcnow
from app.models import SchoolClass, TeacherStatus, TimetableSlot, User
from app.services import timetable_service
from app.services.errors import TodayError

STATUS_TYPES: tuple[dict[str, Any], ...] = (
    {
        "code": "teaching",
        "name": "上课",
        "group": "课堂",
        "default_minutes": 45,
        "silent": True,
        "pause_sedentary": True,
        "pause_all": False,
        "description": "课堂常规课或早测；久坐计时暂停，提醒静默。",
    },
    {
        "code": "evening_study",
        "name": "晚修",
        "group": "课堂",
        "default_minutes": 90,
        "silent": True,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "晚修值守；提醒静默，结束后合并补发。",
    },
    {
        "code": "invigilating",
        "name": "监考",
        "group": "课堂",
        "default_minutes": 90,
        "silent": True,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "考试监考；提醒静默，结束后合并补发。",
    },
    {
        "code": "patrolling",
        "name": "巡堂",
        "group": "课堂",
        "default_minutes": 30,
        "silent": True,
        "pause_sedentary": True,
        "pause_all": False,
        "description": "巡堂走动；久坐计时暂停，提醒静默。",
    },
    {
        "code": "meeting",
        "name": "开会",
        "group": "会议",
        "default_minutes": 90,
        "silent": True,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "会议中；提醒静默，只保留角标。",
    },
    {
        "code": "observing",
        "name": "听课",
        "group": "会议",
        "default_minutes": 45,
        "silent": True,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "听课中；提醒静默，只保留角标。",
    },
    {
        "code": "research",
        "name": "教研",
        "group": "会议",
        "default_minutes": 90,
        "silent": True,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "教研活动中；提醒静默，只保留角标。",
    },
    {
        "code": "preparing",
        "name": "备课",
        "group": "办公",
        "default_minutes": 60,
        "silent": False,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "备课中；健康提醒正常。",
    },
    {
        "code": "grading",
        "name": "批改",
        "group": "办公",
        "default_minutes": 60,
        "silent": False,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "批改作业或试卷；健康提醒正常。",
    },
    {
        "code": "office",
        "name": "办公",
        "group": "办公",
        "default_minutes": None,
        "silent": False,
        "pause_sedentary": False,
        "pause_all": False,
        "description": "日常办公；健康提醒正常，直到手动切换。",
    },
    {
        "code": "resting",
        "name": "休息",
        "group": "个人",
        "default_minutes": 30,
        "silent": True,
        "pause_sedentary": True,
        "pause_all": True,
        "description": "休息中；暂停久坐和喝水提醒。",
    },
    {
        "code": "off_campus",
        "name": "离校",
        "group": "个人",
        "default_minutes": None,
        "silent": True,
        "pause_sedentary": True,
        "pause_all": True,
        "description": "已离校；暂停健康提醒。",
    },
)

STATUS_MAP = {item["code"]: item for item in STATUS_TYPES}
GROUP_ORDER = ("课堂", "会议", "办公", "个人")


def _utcnow() -> datetime:
    return utcnow()


def _local_now() -> datetime:
    return local_now()


def status_catalog() -> dict[str, Any]:
    groups = []
    for group_name in GROUP_ORDER:
        options = [dict(item) for item in STATUS_TYPES if item["group"] == group_name]
        groups.append({"name": group_name, "options": options})
    return {
        "groups": groups,
        "auto_inference_note": "有个人课表时会自动推断上课/晚修；手动选择优先，到期后自动恢复。",
    }


def _work_period_local(now_local: datetime) -> bool:
    minutes = now_local.hour * 60 + now_local.minute
    return 7 * 60 <= minutes < 21 * 60 + 30


def _auto_status(db: Session, *, user: User, now_utc: datetime) -> dict[str, Any]:
    now_local = utc_to_local(now_utc)
    today = now_local.date()
    weekday = today.isoweekday()
    now_hm = now_local.strftime("%H:%M")
    semester = timetable_service.select_semester(db, None)
    version = timetable_service.get_active_version(db, semester)
    if version is not None:
        week_number = (
            (timetable_service.monday_of(today) - timetable_service.monday_of(semester.start_date)).days
            // 7
            + 1
        )
        slots = list(
            db.scalars(
                select(TimetableSlot).where(
                    TimetableSlot.version_id == version.id,
                    TimetableSlot.owner_user_id == user.id,
                    TimetableSlot.weekday == weekday,
                )
            ).all()
        )
        current_slot = None
        for slot in slots:
            if slot.week_pattern == "odd" and week_number % 2 == 0:
                continue
            if slot.week_pattern == "even" and week_number % 2 == 1:
                continue
            if slot.start_time <= now_hm < slot.end_time:
                if current_slot is None or slot.start_time < current_slot.start_time:
                    current_slot = slot
        if current_slot is not None:
            school_class = db.get(SchoolClass, current_slot.class_id)
            class_name = school_class.name if school_class else ""
            status_type = (
                "evening_study" if current_slot.period_type == "evening_study" else "teaching"
            )
            definition = STATUS_MAP[status_type]
            prefix = ""
            if current_slot.period_type == "morning_test":
                prefix = "早测 · "
            note = " · ".join(
                part
                for part in (
                    f"{prefix}{current_slot.subject_name}" if current_slot.subject_name else "",
                    class_name,
                )
                if part
            )
            end_hour, end_minute = (int(part) for part in current_slot.end_time.split(":"))
            end_local = now_local.replace(hour=end_hour, minute=end_minute, second=0, microsecond=0)
            end_utc = local_to_utc(end_local)
            remaining = max(0, int((end_utc - now_utc).total_seconds()))
            return {
                "code": status_type,
                "name": definition["name"],
                "group": definition["group"],
                "source": "auto",
                "start_at": now_local,
                "end_at": utc_to_local(end_utc),
                "remaining_seconds": remaining,
                "linked_class_id": current_slot.class_id,
                "linked_slot_id": current_slot.id,
                "note": note,
                "suppress_reminders": True,
                "pause_sedentary": definition["pause_sedentary"],
                "silent": definition["silent"],
                "pause_all": definition["pause_all"],
                "message": f"正在{definition['name']}：{note}" if note else f"正在{definition['name']}",
            }
    default_type = "office" if _work_period_local(now_local) else "off_campus"
    definition = STATUS_MAP[default_type]
    auto_off_campus = default_type == "off_campus"
    message = (
        "工作时段，默认处于办公状态"
        if default_type == "office"
        else "非工作时段，默认处于离校状态"
    )
    return {
        "code": default_type,
        "name": definition["name"],
        "group": definition["group"],
        "source": "auto",
        "start_at": now_local,
        "end_at": None,
        "remaining_seconds": None,
        "linked_class_id": None,
        "linked_slot_id": None,
        "note": "",
        "suppress_reminders": definition["silent"] and not auto_off_campus,
        "pause_sedentary": definition["pause_sedentary"],
        "silent": definition["silent"] and not auto_off_campus,
        "pause_all": definition["pause_all"] and not auto_off_campus,
        "message": message,
    }


def _active_manual(db: Session, *, user: User, now_utc: datetime) -> TeacherStatus | None:
    return db.scalars(
        select(TeacherStatus)
        .where(
            TeacherStatus.owner_id == user.id,
            TeacherStatus.source == "manual",
            TeacherStatus.start_at <= now_utc,
            (TeacherStatus.end_at.is_(None)) | (TeacherStatus.end_at > now_utc),
        )
        .order_by(TeacherStatus.start_at.desc())
    ).first()


def _serialize_manual(
    row: TeacherStatus,
    *,
    now_utc: datetime,
    auto_code: str,
) -> dict[str, Any]:
    definition = STATUS_MAP.get(row.status_type, STATUS_MAP["office"])
    remaining = None
    if row.end_at is not None:
        remaining = max(0, int((row.end_at - now_utc).total_seconds()))
    label_note = f" · {row.note}" if row.note else ""
    return {
        "code": row.status_type,
        "name": definition["name"],
        "group": definition["group"],
        "source": "manual",
        "start_at": utc_to_local(row.start_at),
        "manual_active": True,
        "end_at": utc_to_local(row.end_at) if row.end_at is not None else None,
        "remaining_seconds": remaining,
        "linked_class_id": row.linked_class_id,
        "linked_slot_id": row.linked_slot_id,
        "note": row.note or "",
        "suppress_reminders": row.suppress_reminders or definition["silent"],
        "pause_sedentary": definition["pause_sedentary"],
        "silent": definition["silent"],
        "pause_all": definition["pause_all"],
        "message": f"当前状态：{definition['name']}{label_note}",
    }


def get_current_status(
    db: Session,
    *,
    user: User,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now_utc = now_utc or _utcnow()
    auto = _auto_status(db, user=user, now_utc=now_utc)
    manual = _active_manual(db, user=user, now_utc=now_utc)
    if manual is not None:
        return _serialize_manual(manual, now_utc=now_utc, auto_code=auto["code"])
    return {**auto, "auto_code": auto["code"], "manual_active": manual is not None}


def switch_status(
    db: Session,
    *,
    user: User,
    status_type: str,
    duration_minutes: int | None = None,
    note: str | None = None,
    linked_class_id: str | None = None,
) -> dict[str, Any]:
    if status_type not in STATUS_MAP:
        raise TodayError("未知的状态类型", 400)
    now_utc = _utcnow()
    active_rows = db.scalars(
        select(TeacherStatus).where(
            TeacherStatus.owner_id == user.id,
            TeacherStatus.source == "manual",
            (TeacherStatus.end_at.is_(None)) | (TeacherStatus.end_at > now_utc),
        )
    ).all()
    for row in active_rows:
        row.end_at = now_utc
        row.updated_at = now_utc
    definition = STATUS_MAP[status_type]
    if duration_minutes is None:
        duration_minutes = definition["default_minutes"]
    if duration_minutes is not None:
        duration_minutes = max(1, min(int(duration_minutes), 720))
    end_at = now_utc + timedelta(minutes=duration_minutes) if duration_minutes else None
    row = TeacherStatus(
        owner_id=user.id,
        status_type=status_type,
        source="manual",
        start_at=now_utc,
        end_at=end_at,
        linked_class_id=linked_class_id,
        note=(note or "").strip()[:240] or None,
        suppress_reminders=definition["silent"],
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return get_current_status(db, user=user, now_utc=now_utc)


def extend_status(
    db: Session,
    *,
    user: User,
    minutes: int = 10,
) -> dict[str, Any]:
    now_utc = _utcnow()
    row = _active_manual(db, user=user, now_utc=now_utc)
    if row is None:
        raise TodayError("当前没有可延长的手动状态", 409)
    if row.end_at is None:
        row.end_at = now_utc + timedelta(minutes=minutes)
    else:
        row.end_at = max(row.end_at, now_utc) + timedelta(minutes=minutes)
    row.updated_at = now_utc
    db.commit()
    db.refresh(row)
    return get_current_status(db, user=user, now_utc=now_utc)


def end_status(
    db: Session,
    *,
    user: User,
) -> dict[str, Any]:
    now_utc = _utcnow()
    active_rows = db.scalars(
        select(TeacherStatus).where(
            TeacherStatus.owner_id == user.id,
            TeacherStatus.source == "manual",
            (TeacherStatus.end_at.is_(None)) | (TeacherStatus.end_at > now_utc),
        )
    ).all()
    for row in active_rows:
        row.end_at = now_utc
        row.updated_at = now_utc
    db.commit()
    return get_current_status(db, user=user, now_utc=now_utc)
