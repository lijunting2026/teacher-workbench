"""成长与总结服务：档案、教育活动、课后复盘、提醒、月度/年度总结与导出。"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, time, timedelta
import json
import os
from pathlib import Path
import re
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ids import new_id
from app.core.time import local_now, utc_to_local, utcnow
from app.models import (
    ActivityImage,
    AfterClassReflection,
    Assignment,
    ClassWeeklyReport,
    EducationActivity,
    Exam,
    ExamScore,
    FamilyContactRecord,
    GrowthRecord,
    InboxItem,
    LessonPlan,
    SchoolClass,
    Semester,
    Student,
    StudentTimelineRecord,
    TeacherStatus,
    TeachingAdjustment,
    TermPlanItem,
    TimetableSlot,
    TimetableVersion,
    TodoItem,
    User,
    WorkSummary,
    WorkSummaryEvidence,
    WorkSummarySection,
    WorkSummaryVersion,
)
from app.services import notification_service, summary_export
from app.services.errors import GrowthError

RECORD_TYPES = {
    "certificate": "证书",
    "honor": "荣誉",
    "training": "培训",
    "observation": "听课",
    "open_class": "公开课",
    "research": "课题",
}
VERIFICATION_STATUSES = {
    "pending": "待核验",
    "verified": "已核验",
    "missing": "材料待补",
}
ACTIVITY_TYPES = {
    "theme_class": "主题班会",
    "class_meeting": "班会",
    "practice": "实践活动",
    "volunteer": "志愿服务",
    "lecture": "讲座",
    "other": "其他",
}
PERIOD_TYPES = {
    "month": "月度",
    "quarter": "季度",
    "year": "年度",
    "semester": "学期",
    "custom": "自定义区间",
}
SUMMARY_STATUSES = {
    "draft": "草稿",
    "final": "已定稿",
}
SOURCE_TYPE_LABELS = {
    "timetable": "个人课表",
    "lesson_plan": "教案",
    "term_plan": "学期计划",
    "assignment": "作业",
    "exam": "考试",
    "teaching_adjustment": "调代课",
    "class_weekly_report": "班级周报",
    "family_contact": "家校沟通",
    "student_timeline": "学生时间轴",
    "teacher_status": "教师状态",
    "todo": "待办",
    "inbox_item": "收集箱",
    "growth_record": "成长档案",
    "education_activity": "教育活动",
    "after_class_reflection": "课后复盘",
}
STATUS_NAMES = {
    "teaching": "上课",
    "evening_study": "晚修",
    "invigilating": "监考",
    "patrolling": "巡堂",
    "meeting": "开会",
    "observing": "听课",
    "research": "教研",
    "preparing": "备课",
    "grading": "批改",
    "office": "办公",
    "resting": "休息",
    "off_campus": "离校",
}
ADJUSTMENT_TYPES = {
    "swap": "调课",
    "substitute": "代课",
    "cancel": "停课",
    "extra": "临时增加",
}
ASSIGNMENT_STATUSES = {
    "assigned": "已布置",
    "collecting": "收集中",
    "grading": "批改中",
    "reviewed": "已讲评",
}
LESSON_STATUSES = {
    "draft": "草稿",
    "ready": "已就绪",
    "archived": "已归档",
}
STAT_LABELS = {
    "timetable": "个人课表",
    "lesson_plan": "教案",
    "term_plan": "学期计划",
    "assignment": "作业",
    "exam": "考试",
    "teaching_adjustment": "调代课",
    "class_weekly_report": "班级周报",
    "family_contact": "家校沟通",
    "student_timeline": "学生时间轴",
    "teacher_status": "状态记录",
    "todo": "完成待办",
    "open_todo": "未完成待办",
    "inbox_item": "收集记录",
    "growth_record": "成长档案",
    "education_activity": "教育活动",
    "after_class_reflection": "课后复盘",
}
SECTION_DEFS: list[tuple[str, str]] = [
    ("overview", "本期概览"),
    ("teaching", "教学工作"),
    ("classroom", "班级与班主任工作"),
    ("professional", "教研、听课与专业成长"),
    ("achievements", "重点成果与荣誉"),
    ("statistics", "数据统计"),
    ("next_plan", "下期计划"),
    ("evidence", "佐证材料"),
]
ALLOWED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _today() -> date:
    return local_now().date()


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = _clean_text(value, max_len=max_len)
    return text or None


def _local_date(value: datetime) -> date:
    return utc_to_local(value).date()


def _format_local_time(value: datetime) -> str:
    return utc_to_local(value).strftime("%H:%M")


def _tags_from_json(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [_clean_text(item) for item in data if _clean_text(item)]


def _normalize_tags(values: list[Any] | None) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        tag = _clean_text(value, max_len=24)
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result[:20]


def _class_name(db: Session, class_id: str | None) -> str | None:
    if not class_id:
        return None
    item = db.get(SchoolClass, class_id)
    return item.name if item is not None else None


def _record_type_label(value: str) -> str:
    return RECORD_TYPES.get(value, value)


def _verification_label(value: str) -> str:
    return VERIFICATION_STATUSES.get(value, value)


def _ai_available() -> bool:
    return bool(os.getenv("DEEPSEEK_API_KEY", "").strip())


# ---------------------------------------------------------------------------
# 成长档案
# ---------------------------------------------------------------------------


def _record_or_404(db: Session, user: User, record_id: str) -> GrowthRecord:
    item = db.get(GrowthRecord, record_id)
    if item is None or item.owner_id != user.id:
        raise GrowthError("成长档案记录不存在", 404)
    return item


def _record_dict(item: GrowthRecord, today: date | None = None) -> dict[str, Any]:
    today = today or _today()
    days = (item.expires_on - today).days if item.expires_on else None
    return {
        "id": item.id,
        "record_type": item.record_type,
        "record_type_label": _record_type_label(item.record_type),
        "title": item.title,
        "issuer": item.issuer,
        "issued_on": item.issued_on,
        "expires_on": item.expires_on,
        "certificate_no": item.certificate_no,
        "credit_hours": item.credit_hours,
        "verification_status": item.verification_status,
        "verification_status_label": _verification_label(item.verification_status),
        "reminder_enabled": item.reminder_enabled,
        "evidence_summary": item.evidence_summary,
        "description": item.description,
        "tags": _tags_from_json(item.tags_json),
        "local_path": item.local_path,
        "days_to_expiry": days,
        "is_expired": bool(days is not None and days < 0),
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_records(
    db: Session,
    *,
    user: User,
    record_type: str | None = None,
    verification_status: str | None = None,
    search: str = "",
) -> list[dict[str, Any]]:
    query = select(GrowthRecord).where(GrowthRecord.owner_id == user.id)
    if record_type:
        if record_type not in RECORD_TYPES:
            raise GrowthError("档案类型不正确", 400)
        query = query.where(GrowthRecord.record_type == record_type)
    if verification_status:
        if verification_status not in VERIFICATION_STATUSES:
            raise GrowthError("核验状态不正确", 400)
        query = query.where(GrowthRecord.verification_status == verification_status)
    items = list(
        db.scalars(
            query.order_by(
                GrowthRecord.issued_on.is_(None),
                GrowthRecord.issued_on.desc(),
                GrowthRecord.updated_at.desc(),
            )
        ).all()
    )
    needle = search.strip().lower()
    if needle:
        items = [
            item
            for item in items
            if needle in item.title.lower()
            or needle in item.issuer.lower()
            or needle in item.description.lower()
            or needle in item.tags_json.lower()
        ]
    today = _today()
    return [_record_dict(item, today) for item in items]


def create_record(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    record_type = payload.get("record_type", "certificate")
    if record_type not in RECORD_TYPES:
        raise GrowthError("档案类型不正确", 400)
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise GrowthError("请填写档案标题", 400)
    verification_status = payload.get("verification_status", "pending")
    if verification_status not in VERIFICATION_STATUSES:
        raise GrowthError("核验状态不正确", 400)
    issued_on = payload.get("issued_on")
    expires_on = payload.get("expires_on")
    if issued_on and expires_on and expires_on < issued_on:
        raise GrowthError("到期日期不能早于取得日期", 400)
    credit_hours = float(payload.get("credit_hours") or 0)
    if credit_hours < 0:
        raise GrowthError("学时不能为负数", 400)
    item = GrowthRecord(
        owner_id=user.id,
        record_type=record_type,
        title=title,
        issuer=_clean_text(payload.get("issuer"), max_len=160),
        issued_on=issued_on,
        expires_on=expires_on,
        certificate_no=_clean_text(payload.get("certificate_no"), max_len=120),
        credit_hours=credit_hours,
        verification_status=verification_status,
        reminder_enabled=bool(payload.get("reminder_enabled", True)),
        evidence_summary=_clean_text(payload.get("evidence_summary")),
        description=_clean_text(payload.get("description")),
        tags_json=json.dumps(_normalize_tags(payload.get("tags")), ensure_ascii=False),
        local_path=_clean_optional(payload.get("local_path"), max_len=500),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _record_dict(item)


def update_record(
    db: Session,
    *,
    user: User,
    record_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _record_or_404(db, user, record_id)
    if "record_type" in payload and payload["record_type"] is not None:
        if payload["record_type"] not in RECORD_TYPES:
            raise GrowthError("档案类型不正确", 400)
        item.record_type = payload["record_type"]
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise GrowthError("档案标题不能为空", 400)
        item.title = title
    if "issuer" in payload and payload["issuer"] is not None:
        item.issuer = _clean_text(payload["issuer"], max_len=160)
    if "issued_on" in payload:
        item.issued_on = payload["issued_on"]
    if "expires_on" in payload:
        item.expires_on = payload["expires_on"]
    if item.issued_on and item.expires_on and item.expires_on < item.issued_on:
        raise GrowthError("到期日期不能早于取得日期", 400)
    if "certificate_no" in payload and payload["certificate_no"] is not None:
        item.certificate_no = _clean_text(payload["certificate_no"], max_len=120)
    if "credit_hours" in payload and payload["credit_hours"] is not None:
        credit_hours = float(payload["credit_hours"])
        if credit_hours < 0:
            raise GrowthError("学时不能为负数", 400)
        item.credit_hours = credit_hours
    if "verification_status" in payload and payload["verification_status"] is not None:
        if payload["verification_status"] not in VERIFICATION_STATUSES:
            raise GrowthError("核验状态不正确", 400)
        item.verification_status = payload["verification_status"]
    if "reminder_enabled" in payload and payload["reminder_enabled"] is not None:
        item.reminder_enabled = bool(payload["reminder_enabled"])
    if "evidence_summary" in payload and payload["evidence_summary"] is not None:
        item.evidence_summary = _clean_text(payload["evidence_summary"])
    if "description" in payload and payload["description"] is not None:
        item.description = _clean_text(payload["description"])
    if "tags" in payload and payload["tags"] is not None:
        item.tags_json = json.dumps(_normalize_tags(payload["tags"]), ensure_ascii=False)
    if "local_path" in payload:
        item.local_path = _clean_optional(payload["local_path"], max_len=500)
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _record_dict(item)


def delete_record(db: Session, *, user: User, record_id: str) -> dict[str, bool]:
    item = _record_or_404(db, user, record_id)
    db.delete(item)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# 提醒与概览
# ---------------------------------------------------------------------------


def _reminder_kind(item: GrowthRecord) -> tuple[str, str]:
    if item.record_type == "training":
        return "continuing_education", "继续教育"
    return "certificate_expiry", "证书到期"


def _build_reminders(
    db: Session,
    *,
    user: User,
    today: date | None = None,
    sync_notifications: bool = False,
) -> list[dict[str, Any]]:
    today = today or _today()
    records = list(
        db.scalars(
            select(GrowthRecord)
            .where(
                GrowthRecord.owner_id == user.id,
                GrowthRecord.reminder_enabled.is_(True),
                GrowthRecord.expires_on.is_not(None),
            )
            .order_by(GrowthRecord.expires_on.asc())
        ).all()
    )
    reminders: list[dict[str, Any]] = []
    created = False
    for item in records:
        if item.expires_on is None:
            continue
        days_left = (item.expires_on - today).days
        if days_left > 90:
            continue
        kind, kind_label = _reminder_kind(item)
        if days_left < 0:
            level = "expired"
            message = f"已过期 {abs(days_left)} 天，请及时核对或更新"
        elif days_left <= 30:
            level = "urgent"
            message = f"还有 {days_left} 天到期，请尽快准备延续或复核材料"
        elif days_left <= 60:
            level = "due_soon"
            message = f"还有 {days_left} 天到期，建议提前检查材料"
        else:
            level = "upcoming"
            message = f"还有 {days_left} 天到期"
        reminders.append(
            {
                "record_id": item.id,
                "kind": kind,
                "kind_label": kind_label,
                "title": item.title,
                "expires_on": item.expires_on,
                "days_left": days_left,
                "level": level,
                "message": message,
            }
        )
        if sync_notifications and days_left <= 60:
            dedupe_key = f"growth:{kind}:{item.id}:{item.expires_on.isoformat()}"
            notification_service.create_notification(
                db,
                owner_id=user.id,
                notify_type=kind,
                title=f"{kind_label}提醒：{item.title}",
                body=f"{message}。到期日：{item.expires_on.isoformat()}。",
                priority="high" if days_left <= 30 else "normal",
                source="growth",
                payload={"record_id": item.id, "route": "/growth?view=records"},
                dedupe_key=dedupe_key,
                status="unread",
            )
            created = True
    if created:
        db.commit()
    return reminders


def list_reminders(
    db: Session,
    *,
    user: User,
    sync_notifications: bool = True,
) -> list[dict[str, Any]]:
    return _build_reminders(
        db,
        user=user,
        sync_notifications=sync_notifications,
    )


def build_overview(db: Session, *, user: User) -> dict[str, Any]:
    today = _today()
    records = list(
        db.scalars(
            select(GrowthRecord)
            .where(GrowthRecord.owner_id == user.id)
            .order_by(GrowthRecord.updated_at.desc())
        ).all()
    )
    counts = {key: 0 for key in RECORD_TYPES}
    for item in records:
        counts[item.record_type] = counts.get(item.record_type, 0) + 1
    pending_count = sum(1 for item in records if item.verification_status == "pending")
    evidence_gaps = sum(
        1
        for item in records
        if item.verification_status == "missing"
        or (
            item.record_type in {"certificate", "honor"}
            and not item.local_path
            and not item.evidence_summary
        )
    )
    activities = list(
        db.scalars(
            select(EducationActivity)
            .where(EducationActivity.owner_id == user.id)
            .order_by(EducationActivity.updated_at.desc())
        ).all()
    )
    reflections = list(
        db.scalars(
            select(AfterClassReflection)
            .where(AfterClassReflection.owner_id == user.id)
            .order_by(AfterClassReflection.updated_at.desc())
        ).all()
    )
    summaries = list(
        db.scalars(
            select(WorkSummary)
            .where(WorkSummary.owner_id == user.id)
            .order_by(WorkSummary.updated_at.desc())
        ).all()
    )
    updated_values = [
        item.updated_at
        for item in [*records, *activities, *reflections, *summaries]
        if item.updated_at is not None
    ]
    classes = list(
        db.scalars(
            select(SchoolClass).order_by(
                SchoolClass.grade_name,
                SchoolClass.class_no,
                SchoolClass.name,
            )
        ).all()
    )
    return {
        "record_count": len(records),
        "certificate_count": counts.get("certificate", 0),
        "honor_count": counts.get("honor", 0),
        "training_count": counts.get("training", 0),
        "observation_count": counts.get("observation", 0),
        "open_class_count": counts.get("open_class", 0),
        "research_count": counts.get("research", 0),
        "pending_verification_count": pending_count,
        "evidence_gap_count": evidence_gaps,
        "activity_count": len(activities),
        "reflection_count": len(reflections),
        "summary_count": len(summaries),
        "last_updated_at": max(updated_values) if updated_values else None,
        "ai_available": _ai_available(),
        "reminders": _build_reminders(
            db,
            user=user,
            today=today,
            sync_notifications=True,
        ),
        "recent_records": [_record_dict(item, today) for item in records[:5]],
        "classes": [
            {
                "id": item.id,
                "name": item.name,
                "grade_name": item.grade_name,
                "class_no": item.class_no,
            }
            for item in classes
        ],
    }


# ---------------------------------------------------------------------------
# 教育活动与图片
# ---------------------------------------------------------------------------


def _activity_or_404(db: Session, user: User, activity_id: str) -> EducationActivity:
    item = db.get(EducationActivity, activity_id)
    if item is None or item.owner_id != user.id:
        raise GrowthError("教育活动不存在", 404)
    return item


def _image_url(activity_id: str, image_id: str) -> str:
    prefix = get_settings().api_prefix.rstrip("/")
    return f"{prefix}/growth/activities/{activity_id}/images/{image_id}/file"


def _image_dict(item: ActivityImage) -> dict[str, Any]:
    return {
        "id": item.id,
        "activity_id": item.activity_id,
        "filename": item.filename,
        "caption": item.caption,
        "content_type": item.content_type,
        "size_bytes": item.size_bytes,
        "url": _image_url(item.activity_id, item.id),
        "created_at": item.created_at,
    }


def _activity_images(db: Session, activity_id: str) -> list[ActivityImage]:
    return list(
        db.scalars(
            select(ActivityImage)
            .where(ActivityImage.activity_id == activity_id)
            .order_by(ActivityImage.sort_order.asc(), ActivityImage.created_at.asc())
        ).all()
    )


def _activity_dict(db: Session, item: EducationActivity) -> dict[str, Any]:
    images = _activity_images(db, item.id)
    return {
        "id": item.id,
        "title": item.title,
        "activity_type": item.activity_type,
        "activity_type_label": ACTIVITY_TYPES.get(item.activity_type, item.activity_type),
        "role": item.role,
        "activity_date": item.activity_date,
        "location": item.location,
        "participant_scope": item.participant_scope,
        "description": item.description,
        "outcome": item.outcome,
        "tags": _tags_from_json(item.tags_json),
        "images": [_image_dict(image) for image in images],
        "image_count": len(images),
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_activities(
    db: Session,
    *,
    user: User,
    search: str = "",
) -> list[dict[str, Any]]:
    items = list(
        db.scalars(
            select(EducationActivity)
            .where(EducationActivity.owner_id == user.id)
            .order_by(EducationActivity.activity_date.desc(), EducationActivity.updated_at.desc())
        ).all()
    )
    needle = search.strip().lower()
    if needle:
        items = [
            item
            for item in items
            if needle in item.title.lower()
            or needle in item.role.lower()
            or needle in item.description.lower()
            or needle in item.outcome.lower()
            or needle in item.tags_json.lower()
        ]
    return [_activity_dict(db, item) for item in items]


def create_activity(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise GrowthError("请填写活动名称", 400)
    activity_type = payload.get("activity_type", "theme_class")
    if activity_type not in ACTIVITY_TYPES:
        raise GrowthError("活动类型不正确", 400)
    item = EducationActivity(
        owner_id=user.id,
        title=title,
        activity_type=activity_type,
        role=_clean_text(payload.get("role"), max_len=80),
        activity_date=payload.get("activity_date") or _today(),
        location=_clean_text(payload.get("location"), max_len=160),
        participant_scope=_clean_text(payload.get("participant_scope"), max_len=120),
        description=_clean_text(payload.get("description")),
        outcome=_clean_text(payload.get("outcome")),
        tags_json=json.dumps(_normalize_tags(payload.get("tags")), ensure_ascii=False),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _activity_dict(db, item)


def update_activity(
    db: Session,
    *,
    user: User,
    activity_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _activity_or_404(db, user, activity_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise GrowthError("活动名称不能为空", 400)
        item.title = title
    if "activity_type" in payload and payload["activity_type"] is not None:
        if payload["activity_type"] not in ACTIVITY_TYPES:
            raise GrowthError("活动类型不正确", 400)
        item.activity_type = payload["activity_type"]
    if "role" in payload and payload["role"] is not None:
        item.role = _clean_text(payload["role"], max_len=80)
    if "activity_date" in payload and payload["activity_date"] is not None:
        item.activity_date = payload["activity_date"]
    if "location" in payload and payload["location"] is not None:
        item.location = _clean_text(payload["location"], max_len=160)
    if "participant_scope" in payload and payload["participant_scope"] is not None:
        item.participant_scope = _clean_text(payload["participant_scope"], max_len=120)
    if "description" in payload and payload["description"] is not None:
        item.description = _clean_text(payload["description"])
    if "outcome" in payload and payload["outcome"] is not None:
        item.outcome = _clean_text(payload["outcome"])
    if "tags" in payload and payload["tags"] is not None:
        item.tags_json = json.dumps(_normalize_tags(payload["tags"]), ensure_ascii=False)
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _activity_dict(db, item)


def _safe_remove_file(path: Path) -> None:
    try:
        root = get_settings().data_dir.resolve()
        resolved = path.resolve()
        if resolved.is_relative_to(root):
            resolved.unlink(missing_ok=True)
    except OSError:
        return


def delete_activity(db: Session, *, user: User, activity_id: str) -> dict[str, bool]:
    item = _activity_or_404(db, user, activity_id)
    images = _activity_images(db, item.id)
    image_paths = [_image_path(image.owner_id, image.activity_id, image.stored_name) for image in images]
    db.delete(item)
    db.commit()
    for path in image_paths:
        _safe_remove_file(path)
    return {"ok": True}


def _image_root(owner_id: str, activity_id: str) -> Path:
    return get_settings().data_dir / "growth" / owner_id / activity_id


def _image_path(owner_id: str, activity_id: str, stored_name: str) -> Path:
    return _image_root(owner_id, activity_id) / stored_name


def upload_activity_image(
    db: Session,
    *,
    user: User,
    activity_id: str,
    filename: str,
    content: bytes,
    content_type: str = "",
    caption: str = "",
) -> dict[str, Any]:
    activity = _activity_or_404(db, user, activity_id)
    if not content:
        raise GrowthError("图片内容为空", 400)
    if len(content) > MAX_IMAGE_BYTES:
        raise GrowthError("单张图片不能超过 8MB", 400)
    original = Path(filename or "activity-image").name
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED_IMAGE_SUFFIXES:
        raise GrowthError("仅支持 jpg、jpeg、png、webp、gif、bmp 图片", 400)
    mime = _clean_text(content_type, max_len=80) or {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".bmp": "image/bmp",
    }.get(suffix, "image/jpeg")
    if not mime.lower().startswith("image/"):
        mime = "image/jpeg"
    stored_name = f"{new_id()}{suffix}"
    target_dir = _image_root(user.id, activity.id)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / stored_name
    target.write_bytes(content)
    max_order = db.scalar(
        select(func.coalesce(func.max(ActivityImage.sort_order), -1)).where(
            ActivityImage.activity_id == activity.id
        )
    )
    image = ActivityImage(
        owner_id=user.id,
        activity_id=activity.id,
        filename=original[:255],
        stored_name=stored_name,
        content_type=mime,
        caption=_clean_text(caption, max_len=240),
        sort_order=int(max_order or 0) + 1,
        size_bytes=len(content),
    )
    db.add(image)
    try:
        db.commit()
    except Exception:
        _safe_remove_file(target)
        raise
    db.refresh(image)
    return _image_dict(image)


def _image_or_404(db: Session, user: User, activity_id: str, image_id: str) -> ActivityImage:
    _activity_or_404(db, user, activity_id)
    image = db.get(ActivityImage, image_id)
    if image is None or image.owner_id != user.id or image.activity_id != activity_id:
        raise GrowthError("活动图片不存在", 404)
    return image


def get_activity_image_file(
    db: Session,
    *,
    user: User,
    activity_id: str,
    image_id: str,
) -> tuple[ActivityImage, Path]:
    image = _image_or_404(db, user, activity_id, image_id)
    path = _image_path(image.owner_id, image.activity_id, image.stored_name)
    if not path.exists():
        raise GrowthError("活动图片文件不存在", 404)
    return image, path


def delete_activity_image(
    db: Session,
    *,
    user: User,
    activity_id: str,
    image_id: str,
) -> dict[str, bool]:
    image = _image_or_404(db, user, activity_id, image_id)
    path = _image_path(image.owner_id, image.activity_id, image.stored_name)
    db.delete(image)
    db.commit()
    _safe_remove_file(path)
    return {"ok": True}


# ---------------------------------------------------------------------------
# 课后复盘
# ---------------------------------------------------------------------------


def _reflection_or_404(db: Session, user: User, reflection_id: str) -> AfterClassReflection:
    item = db.get(AfterClassReflection, reflection_id)
    if item is None or item.owner_id != user.id:
        raise GrowthError("课后复盘不存在", 404)
    return item


def _reflection_dict(db: Session, item: AfterClassReflection) -> dict[str, Any]:
    return {
        "id": item.id,
        "class_id": item.class_id,
        "class_name": _class_name(db, item.class_id),
        "lesson_plan_id": item.lesson_plan_id,
        "lesson_title": item.lesson_title,
        "reflection_date": item.reflection_date,
        "smooth": item.smooth,
        "blocker": item.blocker,
        "next_adjustment": item.next_adjustment,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _validate_reflection_targets(
    db: Session,
    user: User,
    *,
    class_id: str | None,
    lesson_plan_id: str | None,
) -> tuple[SchoolClass | None, LessonPlan | None]:
    school_class: SchoolClass | None = None
    if class_id:
        school_class = db.get(SchoolClass, class_id)
        if school_class is None:
            raise GrowthError("班级不存在", 404)
    lesson: LessonPlan | None = None
    if lesson_plan_id:
        lesson = db.get(LessonPlan, lesson_plan_id)
        if lesson is None or lesson.owner_id != user.id:
            raise GrowthError("教案不存在", 404)
    return school_class, lesson


def list_reflections(db: Session, *, user: User) -> list[dict[str, Any]]:
    items = list(
        db.scalars(
            select(AfterClassReflection)
            .where(AfterClassReflection.owner_id == user.id)
            .order_by(
                AfterClassReflection.reflection_date.desc(),
                AfterClassReflection.created_at.desc(),
            )
        ).all()
    )
    return [_reflection_dict(db, item) for item in items]


def create_reflection(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    school_class, lesson = _validate_reflection_targets(
        db,
        user,
        class_id=payload.get("class_id"),
        lesson_plan_id=payload.get("lesson_plan_id"),
    )
    smooth = _clean_text(payload.get("smooth"))
    blocker = _clean_text(payload.get("blocker"))
    next_adjustment = _clean_text(payload.get("next_adjustment"))
    if not (smooth or blocker or next_adjustment):
        raise GrowthError("请至少填写“顺利、卡点、下次调整”中的一项", 400)
    lesson_title = _clean_text(payload.get("lesson_title"), max_len=160)
    if not lesson_title and lesson is not None:
        lesson_title = lesson.title
    item = AfterClassReflection(
        owner_id=user.id,
        class_id=school_class.id if school_class else None,
        lesson_plan_id=lesson.id if lesson else None,
        lesson_title=lesson_title,
        reflection_date=payload.get("reflection_date") or _today(),
        smooth=smooth,
        blocker=blocker,
        next_adjustment=next_adjustment,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _reflection_dict(db, item)


def update_reflection(
    db: Session,
    *,
    user: User,
    reflection_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _reflection_or_404(db, user, reflection_id)
    if "class_id" in payload or "lesson_plan_id" in payload:
        class_id = payload["class_id"] if "class_id" in payload else item.class_id
        lesson_plan_id = (
            payload["lesson_plan_id"] if "lesson_plan_id" in payload else item.lesson_plan_id
        )
        school_class, lesson = _validate_reflection_targets(
            db,
            user,
            class_id=class_id,
            lesson_plan_id=lesson_plan_id,
        )
        item.class_id = school_class.id if school_class else None
        item.lesson_plan_id = lesson.id if lesson else None
        if "lesson_plan_id" in payload and lesson is not None and not item.lesson_title:
            item.lesson_title = lesson.title
    if "lesson_title" in payload and payload["lesson_title"] is not None:
        item.lesson_title = _clean_text(payload["lesson_title"], max_len=160)
    if "reflection_date" in payload and payload["reflection_date"] is not None:
        item.reflection_date = payload["reflection_date"]
    for field in ("smooth", "blocker", "next_adjustment"):
        if field in payload and payload[field] is not None:
            setattr(item, field, _clean_text(payload[field]))
    if not (item.smooth or item.blocker or item.next_adjustment):
        raise GrowthError("请至少填写“顺利、卡点、下次调整”中的一项", 400)
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _reflection_dict(db, item)


def delete_reflection(db: Session, *, user: User, reflection_id: str) -> dict[str, bool]:
    item = _reflection_or_404(db, user, reflection_id)
    db.delete(item)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# 工作总结：原始记录聚合
# ---------------------------------------------------------------------------


def _in_range(day: date | None, start: date, end: date) -> bool:
    return day is not None and start <= day <= end


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def _resolve_period(
    db: Session,
    period_type: str,
    period_start: date | None,
    period_end: date | None,
    today: date,
) -> tuple[date, date]:
    if period_type not in PERIOD_TYPES:
        raise GrowthError("总结周期类型不正确", 400)
    if period_type == "custom":
        if period_start is None or period_end is None:
            raise GrowthError("自定义区间需要填写开始和结束日期", 400)
        if period_start > period_end:
            raise GrowthError("开始日期不能晚于结束日期", 400)
        return period_start, period_end
    if period_type == "month":
        base = period_start or today
        return _month_bounds(base.year, base.month)
    if period_type == "quarter":
        base = period_start or today
        quarter = (base.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 2
        start = date(base.year, start_month, 1)
        _, end = _month_bounds(base.year, end_month)
        return start, end
    if period_type == "year":
        base = period_start or today
        return date(base.year, 1, 1), date(base.year, 12, 31)
    if period_start and period_end:
        if period_start > period_end:
            raise GrowthError("开始日期不能晚于结束日期", 400)
        return period_start, period_end
    active_semester = db.scalars(
        select(Semester)
        .where(
            Semester.is_active.is_(True),
            Semester.start_date <= today,
            Semester.end_date >= today,
        )
        .order_by(Semester.start_date.desc())
    ).first()
    if active_semester is not None:
        return active_semester.start_date, active_semester.end_date
    if 2 <= today.month <= 7:
        return date(today.year, 2, 1), date(today.year, 7, 31)
    if today.month >= 8:
        return date(today.year, 9, 1), date(today.year + 1, 1, 31)
    return date(today.year - 1, 9, 1), date(today.year, 1, 31)


def _period_label(period_type: str, start: date, end: date) -> str:
    if period_type == "month":
        return f"{start.year}年{start.month}月"
    if period_type == "quarter":
        return f"{start.year}年第{(start.month - 1) // 3 + 1}季度"
    if period_type == "year":
        return f"{start.year}年度"
    if period_type == "semester":
        if start.month == 9:
            return f"{start.year}年秋季学期"
        if start.month == 2:
            return f"{start.year}年春季学期"
        return f"{start.isoformat()} 至 {end.isoformat()}"
    return f"{start.isoformat()} 至 {end.isoformat()}"


def _snapshot_payload(
    summary: WorkSummary,
    sections: list[WorkSummarySection],
    evidences: list[WorkSummaryEvidence],
) -> dict[str, Any]:
    return {
        "title": summary.title,
        "period_type": summary.period_type,
        "period_start": summary.period_start.isoformat(),
        "period_end": summary.period_end.isoformat(),
        "status": summary.status,
        "message": summary.message,
        "is_sufficient": summary.is_sufficient,
        "source_count": summary.source_count,
        "stats": summary_export.safe_json_loads(summary.stats_json),
        "version_no": summary.version_no,
        "sections": [
            {
                "section_key": item.section_key,
                "title": item.title,
                "content": item.content,
                "sort_order": item.sort_order,
                "source_kind": item.source_kind,
                "ai_draft": item.ai_draft,
            }
            for item in sections
        ],
        "evidences": [
            {
                "section_key": item.section_key,
                "section_keys": _json_list(item.section_keys_json),
                "source_type": item.source_type,
                "source_id": item.source_id,
                "occurred_on": item.occurred_on.isoformat() if item.occurred_on else None,
                "title": item.title,
                "excerpt": item.excerpt,
                "route": item.route,
            }
            for item in evidences
        ],
    }


def _json_list(raw: str) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]


def _summary_or_404(db: Session, user: User, summary_id: str) -> WorkSummary:
    item = db.get(WorkSummary, summary_id)
    if item is None or item.owner_id != user.id:
        raise GrowthError("工作总结不存在", 404)
    return item


def _summary_sections(db: Session, summary_id: str) -> list[WorkSummarySection]:
    return list(
        db.scalars(
            select(WorkSummarySection)
            .where(WorkSummarySection.summary_id == summary_id)
            .order_by(WorkSummarySection.sort_order.asc())
        ).all()
    )


def _summary_evidences(db: Session, summary_id: str) -> list[WorkSummaryEvidence]:
    return list(
        db.scalars(
            select(WorkSummaryEvidence)
            .where(WorkSummaryEvidence.summary_id == summary_id)
            .order_by(WorkSummaryEvidence.sort_order.asc())
        ).all()
    )


def _summary_versions(db: Session, summary_id: str) -> list[WorkSummaryVersion]:
    return list(
        db.scalars(
            select(WorkSummaryVersion)
            .where(WorkSummaryVersion.summary_id == summary_id)
            .order_by(WorkSummaryVersion.version_no.desc())
        ).all()
    )


def _create_version(
    db: Session,
    summary: WorkSummary,
    sections: list[WorkSummarySection],
    evidences: list[WorkSummaryEvidence],
    *,
    note: str,
) -> WorkSummaryVersion:
    version = WorkSummaryVersion(
        summary_id=summary.id,
        version_no=summary.version_no,
        title=summary.title,
        note=note[:240],
        snapshot_json=json.dumps(
            _snapshot_payload(summary, sections, evidences),
            ensure_ascii=False,
            default=str,
        ),
    )
    db.add(version)
    return version


def _summary_out(summary: WorkSummary) -> dict[str, Any]:
    return {
        "id": summary.id,
        "title": summary.title,
        "period_type": summary.period_type,
        "period_type_label": PERIOD_TYPES.get(summary.period_type, summary.period_type),
        "period_start": summary.period_start,
        "period_end": summary.period_end,
        "period_label": _period_label(
            summary.period_type,
            summary.period_start,
            summary.period_end,
        ),
        "status": summary.status,
        "status_label": SUMMARY_STATUSES.get(summary.status, summary.status),
        "is_sufficient": summary.is_sufficient,
        "message": summary.message,
        "source_count": summary.source_count,
        "version_no": summary.version_no,
        "use_ai": summary.use_ai,
        "ai_polished": summary.ai_polished,
        "ai_available": _ai_available(),
        "generated_at": summary.generated_at,
        "created_at": summary.created_at,
        "updated_at": summary.updated_at,
    }


def _evidence_dict(item: WorkSummaryEvidence) -> dict[str, Any]:
    keys = _json_list(item.section_keys_json)
    if item.section_key and item.section_key not in keys:
        keys.insert(0, item.section_key)
    return {
        "id": item.id,
        "section_key": item.section_key,
        "section_keys": keys,
        "source_type": item.source_type,
        "source_type_label": SOURCE_TYPE_LABELS.get(item.source_type, item.source_type),
        "source_id": item.source_id,
        "occurred_on": item.occurred_on,
        "title": item.title,
        "excerpt": item.excerpt,
        "route": item.route,
    }


def _summary_detail(db: Session, summary: WorkSummary) -> dict[str, Any]:
    sections = _summary_sections(db, summary.id)
    evidences = _summary_evidences(db, summary.id)
    versions = _summary_versions(db, summary.id)
    data = _summary_out(summary)
    data["stats"] = {
        str(key): int(value)
        for key, value in summary_export.safe_json_loads(summary.stats_json).items()
    }
    data["sections"] = [
        {
            "id": section.id,
            "section_key": section.section_key,
            "title": section.title,
            "content": section.content,
            "sort_order": section.sort_order,
            "source_kind": section.source_kind,
            "ai_draft": section.ai_draft,
            "evidence": [
                _evidence_dict(evidence)
                for evidence in evidences
                if section.section_key in _json_list(evidence.section_keys_json)
                or evidence.section_key == section.section_key
            ],
        }
        for section in sections
    ]
    data["versions"] = [
        {
            "id": version.id,
            "version_no": version.version_no,
            "title": version.title,
            "note": version.note,
            "created_at": version.created_at,
        }
        for version in versions
    ]
    return data


def list_summaries(db: Session, *, user: User) -> list[dict[str, Any]]:
    items = list(
        db.scalars(
            select(WorkSummary)
            .where(WorkSummary.owner_id == user.id)
            .order_by(WorkSummary.period_start.desc(), WorkSummary.updated_at.desc())
        ).all()
    )
    return [_summary_out(item) for item in items]


def _fact(
    *,
    section_keys: list[str],
    source_type: str,
    source_id: str,
    occurred_on: date | None,
    title: str,
    excerpt: str,
    route: str,
    counted: bool = True,
) -> dict[str, Any]:
    return {
        "section_keys": section_keys,
        "source_type": source_type,
        "source_id": source_id,
        "occurred_on": occurred_on,
        "title": _clean_text(title, max_len=240),
        "excerpt": _clean_text(excerpt, max_len=360),
        "route": route,
        "counted": counted,
    }


def _duration_minutes(start: datetime, end: datetime | None) -> int:
    if end is None:
        return 0
    return max(0, int((end - start).total_seconds() // 60))


def _collect_period_facts(
    db: Session,
    *,
    user: User,
    start: date,
    end: date,
    today: date,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    classes = {item.id: item.name for item in db.scalars(select(SchoolClass)).all()}
    facts: list[dict[str, Any]] = []

    lesson_plans = db.scalars(
        select(LessonPlan).where(LessonPlan.owner_id == user.id)
    ).all()
    for item in lesson_plans:
        day = item.lesson_date or _local_date(item.created_at)
        if not _in_range(day, start, end):
            continue
        details = [
            LESSON_STATUSES.get(item.status, item.status),
            _class_name(db, item.class_id) or "",
            _clean_text(item.key_points, max_len=80),
            _clean_text(item.reflection, max_len=100),
        ]
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="lesson_plan",
                source_id=item.id,
                occurred_on=day,
                title=f"教案《{item.title}》",
                excerpt="；".join(part for part in details if part),
                route="/teaching?view=lesson-prep",
            )
        )

    for item in db.scalars(select(TermPlanItem).where(TermPlanItem.owner_id == user.id)).all():
        day = item.start_date or _local_date(item.created_at)
        if not _in_range(day, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="term_plan",
                source_id=item.id,
                occurred_on=day,
                title=f"学期计划《{item.title}》",
                excerpt="；".join(
                    part
                    for part in (
                        item.semester_label,
                        f"第 {item.week_no} 周" if item.week_no else "",
                        _clean_text(item.focus, max_len=100),
                    )
                    if part
                ),
                route="/teaching?view=lesson-prep",
            )
        )

    for item in db.scalars(select(Assignment).where(Assignment.owner_id == user.id)).all():
        if not _in_range(item.assigned_on, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="assignment",
                source_id=item.id,
                occurred_on=item.assigned_on,
                title=f"作业《{item.title}》",
                excerpt=(
                    f"{classes.get(item.class_id or '', '未关联班级')}；"
                    f"{ASSIGNMENT_STATUSES.get(item.status, item.status)}；"
                    f"已交 {item.submitted_count} 人，已批 {item.graded_count} 人"
                ),
                route="/teaching?view=assignments",
            )
        )

    score_counts: dict[str, dict[str, int]] = {}
    for score in db.scalars(select(ExamScore).where(ExamScore.owner_id == user.id)).all():
        group = score_counts.setdefault(score.exam_id, {"recorded": 0, "missing": 0})
        if score.status == "missing":
            group["missing"] += 1
        else:
            group["recorded"] += 1
    for item in db.scalars(select(Exam).where(Exam.owner_id == user.id)).all():
        if not _in_range(item.exam_date, start, end):
            continue
        counts = score_counts.get(item.id, {"recorded": 0, "missing": 0})
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="exam",
                source_id=item.id,
                occurred_on=item.exam_date,
                title=f"考试《{item.name}》",
                excerpt=(
                    f"{classes.get(item.class_id or '', '未关联班级')}；"
                    f"满分 {item.full_score:g} 分；已录入 {counts['recorded']} 人，"
                    f"未录入 {counts['missing']} 人"
                ),
                route="/teaching?view=exams",
            )
        )

    for item in db.scalars(
        select(TeachingAdjustment).where(
            TeachingAdjustment.owner_id == user.id,
            TeachingAdjustment.confirmed_at.is_not(None),
        )
    ).all():
        if not _in_range(item.change_date, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="teaching_adjustment",
                source_id=item.id,
                occurred_on=item.change_date,
                title=(
                    f"调代课：{ADJUSTMENT_TYPES.get(item.change_type, item.change_type)} "
                    f"{item.class_name} {item.subject_name}"
                ),
                excerpt=(
                    f"{item.start_time}—{item.end_time}"
                    + (f"；{item.room}" if item.room else "")
                    + (f"；原因：{item.reason}" if item.reason else "")
                ),
                route="/teaching?view=adjustments",
            )
        )

    weekly_by_class = db.scalars(
        select(ClassWeeklyReport).where(ClassWeeklyReport.owner_id == user.id)
    ).all()
    for item in weekly_by_class:
        if not _in_range(item.week_start, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["classroom"],
                source_type="class_weekly_report",
                source_id=item.id,
                occurred_on=item.week_start,
                title=f"班级周报：{classes.get(item.class_id, '未知班级')}",
                excerpt="；".join(
                    part
                    for part in (
                        item.title,
                        _clean_text(item.content, max_len=130),
                    )
                    if part
                ),
                route="/class?view=weekly",
            )
        )

    for item in db.scalars(
        select(FamilyContactRecord).where(FamilyContactRecord.owner_id == user.id)
    ).all():
        if not _in_range(item.contact_date, start, end):
            continue
        student_name = ""
        if item.student_id:
            student = db.get(Student, item.student_id)
            student_name = student.name if student is not None else ""
        facts.append(
            _fact(
                section_keys=["classroom"],
                source_type="family_contact",
                source_id=item.id,
                occurred_on=item.contact_date,
                title=f"家校沟通：{student_name or '学生'}",
                excerpt="；".join(
                    part
                    for part in (
                        classes.get(item.class_id, ""),
                        item.topic,
                        item.channel,
                        _clean_text(item.content, max_len=100),
                    )
                    if part
                ),
                route="/class?view=family",
            )
        )

    for item in db.scalars(
        select(StudentTimelineRecord).where(StudentTimelineRecord.owner_id == user.id)
    ).all():
        if not _in_range(item.occurred_on, start, end):
            continue
        student = db.get(Student, item.student_id)
        facts.append(
            _fact(
                section_keys=["classroom"],
                source_type="student_timeline",
                source_id=item.id,
                occurred_on=item.occurred_on,
                title=f"学生记录：{student.name if student else '学生'} · {item.title}",
                excerpt="；".join(
                    part
                    for part in (
                        classes.get(item.class_id, ""),
                        _clean_text(item.content, max_len=130),
                    )
                    if part
                ),
                route="/class?view=timeline",
            )
        )

    for item in db.scalars(
        select(TeacherStatus).where(
            TeacherStatus.owner_id == user.id,
            TeacherStatus.source == "manual",
        )
    ).all():
        day = _local_date(item.start_at)
        if not _in_range(day, start, end):
            continue
        minutes = _duration_minutes(item.start_at, item.end_at)
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="teacher_status",
                source_id=item.id,
                occurred_on=day,
                title=f"状态记录：{STATUS_NAMES.get(item.status_type, item.status_type)}",
                excerpt="；".join(
                    part
                    for part in (
                        f"{_format_local_time(item.start_at)} 开始",
                        f"约 {minutes} 分钟" if minutes else "",
                        _clean_text(item.note, max_len=100),
                    )
                    if part
                ),
                route="/today",
            )
        )

    for item in db.scalars(
        select(TodoItem).where(
            TodoItem.owner_id == user.id,
            TodoItem.status == "done",
            TodoItem.completed_at.is_not(None),
        )
    ).all():
        day = _local_date(item.completed_at) if item.completed_at else None
        if not _in_range(day, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="todo",
                source_id=item.id,
                occurred_on=day,
                title=f"完成待办：{item.title}",
                excerpt=_clean_text(item.note, max_len=130),
                route="/today",
            )
        )

    for item in db.scalars(select(InboxItem).where(InboxItem.owner_id == user.id)).all():
        day = _local_date(item.created_at)
        if not _in_range(day, start, end):
            continue
        facts.append(
            _fact(
                section_keys=["teaching"],
                source_type="inbox_item",
                source_id=item.id,
                occurred_on=day,
                title="收集记录",
                excerpt=_clean_text(item.content, max_len=130),
                route="/today",
            )
        )

    for item in db.scalars(
        select(GrowthRecord).where(GrowthRecord.owner_id == user.id)
    ).all():
        day = item.issued_on or _local_date(item.created_at)
        if not _in_range(day, start, end):
            continue
        section_keys = (
            ["professional"]
            if item.record_type in {"training", "observation", "open_class", "research"}
            else ["achievements"]
        )
        if item.local_path or item.evidence_summary or item.certificate_no:
            section_keys.append("evidence")
        excerpt_parts = [
            _record_type_label(item.record_type),
            item.issuer,
            f"学时 {item.credit_hours:g}" if item.credit_hours else "",
            f"到期 {item.expires_on.isoformat()}" if item.expires_on else "",
            f"核验：{_verification_label(item.verification_status)}",
            _clean_text(item.evidence_summary, max_len=90),
        ]
        facts.append(
            _fact(
                section_keys=section_keys,
                source_type="growth_record",
                source_id=item.id,
                occurred_on=day,
                title=f"成长档案《{item.title}》",
                excerpt="；".join(part for part in excerpt_parts if part),
                route="/growth?view=records",
            )
        )

    image_counts = {
        activity_id: count
        for activity_id, count in db.execute(
            select(ActivityImage.activity_id, func.count(ActivityImage.id))
            .where(ActivityImage.owner_id == user.id)
            .group_by(ActivityImage.activity_id)
        ).all()
    }
    for item in db.scalars(
        select(EducationActivity).where(EducationActivity.owner_id == user.id)
    ).all():
        if not _in_range(item.activity_date, start, end):
            continue
        image_count = int(image_counts.get(item.id, 0))
        section_keys = ["classroom", "professional"]
        if image_count:
            section_keys.append("evidence")
        facts.append(
            _fact(
                section_keys=section_keys,
                source_type="education_activity",
                source_id=item.id,
                occurred_on=item.activity_date,
                title=f"教育活动《{item.title}》",
                excerpt="；".join(
                    part
                    for part in (
                        ACTIVITY_TYPES.get(item.activity_type, item.activity_type),
                        item.role,
                        item.location,
                        f"过程图片 {image_count} 张" if image_count else "",
                        _clean_text(item.outcome, max_len=90),
                    )
                    if part
                ),
                route="/growth?view=activities",
            )
        )

    for item in db.scalars(
        select(AfterClassReflection).where(AfterClassReflection.owner_id == user.id)
    ).all():
        if not _in_range(item.reflection_date, start, end):
            continue
        section_keys = ["professional"]
        if item.next_adjustment:
            section_keys.append("next_plan")
        facts.append(
            _fact(
                section_keys=section_keys,
                source_type="after_class_reflection",
                source_id=item.id,
                occurred_on=item.reflection_date,
                title=f"课后复盘：{item.lesson_title or _class_name(db, item.class_id) or '课堂'}",
                excerpt="；".join(
                    part
                    for part in (
                        f"顺利：{_clean_text(item.smooth, max_len=70)}" if item.smooth else "",
                        f"卡点：{_clean_text(item.blocker, max_len=70)}" if item.blocker else "",
                        (
                            f"下次调整：{_clean_text(item.next_adjustment, max_len=80)}"
                            if item.next_adjustment
                            else ""
                        ),
                    )
                    if part
                ),
                route="/growth?view=reflection",
            )
        )

    source_count = len(facts)

    open_todos = list(
        db.scalars(
            select(TodoItem)
            .where(TodoItem.owner_id == user.id, TodoItem.status == "open")
            .order_by(TodoItem.due_date.is_(None), TodoItem.due_date.asc(), TodoItem.created_at.desc())
        ).all()
    )
    for item in open_todos[:8]:
        facts.append(
            _fact(
                section_keys=["next_plan"],
                source_type="todo",
                source_id=item.id,
                occurred_on=item.due_date or _local_date(item.created_at),
                title=f"仍待处理：{item.title}",
                excerpt="；".join(
                    part
                    for part in (
                        f"截止 {item.due_date.isoformat()}" if item.due_date else "",
                        _clean_text(item.note, max_len=130),
                    )
                    if part
                ),
                route="/today",
                counted=False,
            )
        )

    active_version = db.scalars(
        select(TimetableVersion)
        .where(TimetableVersion.status == "active")
        .order_by(TimetableVersion.created_at.desc())
    ).first()
    if active_version is not None:
        slots = list(
            db.scalars(
                select(TimetableSlot).where(
                    TimetableSlot.version_id == active_version.id,
                    TimetableSlot.owner_user_id == user.id,
                )
            ).all()
        )
        if slots:
            regular = sum(1 for slot in slots if slot.period_type == "regular")
            morning = sum(1 for slot in slots if slot.period_type == "morning_test")
            evening = sum(1 for slot in slots if slot.period_type == "evening_study")
            class_names = sorted({classes.get(slot.class_id, "") for slot in slots} - {""})
            facts.append(
                _fact(
                    section_keys=["teaching"],
                    source_type="timetable",
                    source_id=active_version.id,
                    occurred_on=None,
                    title="个人周课表",
                    excerpt=(
                        f"每周常规课 {regular} 节，早测 {morning} 次，晚修 {evening} 次"
                        + (f"；授课班级：{'、'.join(class_names[:6])}" if class_names else "")
                    ),
                    route="/teaching?view=timetable",
                    counted=False,
                )
            )

    stats: dict[str, int] = {}
    for item in facts:
        if not item["counted"]:
            continue
        stats[item["source_type"]] = stats.get(item["source_type"], 0) + 1
    stats["open_todo"] = len(open_todos)
    return facts, stats


def _section_content(
    key: str,
    title: str,
    *,
    facts: list[dict[str, Any]],
    stats: dict[str, int],
    source_count: int,
    is_sufficient: bool,
) -> str:
    if key == "overview":
        lines: list[str] = []
        if is_sufficient:
            lines.append(f"本期共汇总 {source_count} 条真实记录。")
        else:
            lines.append(
                f"本期记录不足（共 {source_count} 条真实记录）。"
                "系统仅整理已记录内容，不补充推测、虚构活动、日期或荣誉。"
            )
        active_stats = [
            f"{STAT_LABELS.get(name, name)} {value} 条/项"
            for name, value in stats.items()
            if value > 0 and name != "open_todo"
        ]
        if active_stats:
            lines.append("主要记录：" + "、".join(active_stats) + "。")
        lines.append("当前为事实版总结，每条内容均保留来源与证据；未配置 AI 时不影响使用。")
        return "\n".join(lines)
    if key == "statistics":
        lines = [
            f"{STAT_LABELS.get(name, name)}：{value}"
            for name, value in stats.items()
            if value > 0
        ]
        return "\n".join(lines) if lines else "本期暂无可统计数据。"
    section_facts = [item for item in facts if key in item["section_keys"]]
    if not section_facts:
        if key == "next_plan":
            return "本期未记录下一步调整。可在待办或课后复盘中补充，系统不会自动编造计划。"
        if key == "evidence":
            return "本期暂无带附件、证书编号或佐证说明的档案记录。"
        return f"本期暂无{title}相关记录。"
    lines = []
    for index, item in enumerate(section_facts, start=1):
        occurred = item["occurred_on"]
        prefix = f"{occurred.isoformat()} · " if occurred else ""
        line = f"{index}. {prefix}{item['title']}"
        if item["excerpt"]:
            line += f"：{item['excerpt']}"
        lines.append(line)
    return "\n".join(lines)


def generate_summary(
    db: Session,
    *,
    user: User,
    period_type: str = "month",
    period_start: date | None = None,
    period_end: date | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    today = _today()
    start, end = _resolve_period(db, period_type, period_start, period_end, today)
    period_label = _period_label(period_type, start, end)
    summary_title = _clean_text(title, max_len=160) or f"{period_label}工作总结"
    facts, stats = _collect_period_facts(
        db,
        user=user,
        start=start,
        end=end,
        today=today,
    )
    source_count = sum(1 for item in facts if item["counted"])
    is_sufficient = source_count >= 3
    message = (
        f"已根据 {source_count} 条真实记录生成事实版总结，每条内容均可查看来源证据。"
        if is_sufficient
        else f"本期记录不足（共 {source_count} 条真实记录）。仅整理已记录内容，不补充推测或虚构信息。"
    )
    now = utcnow()
    summary = WorkSummary(
        owner_id=user.id,
        title=summary_title,
        period_type=period_type,
        period_start=start,
        period_end=end,
        status="draft",
        is_sufficient=is_sufficient,
        message=message,
        source_count=source_count,
        stats_json=json.dumps(stats, ensure_ascii=False),
        version_no=1,
        use_ai=False,
        ai_polished=False,
        generated_at=now,
    )
    db.add(summary)
    db.flush()

    sections: list[WorkSummarySection] = []
    for order, (key, section_title) in enumerate(SECTION_DEFS):
        content = _section_content(
            key,
            section_title,
            facts=facts,
            stats=stats,
            source_count=source_count,
            is_sufficient=is_sufficient,
        )
        section = WorkSummarySection(
            summary_id=summary.id,
            section_key=key,
            title=section_title,
            content=content,
            sort_order=order,
            source_kind="rule",
            ai_draft=False,
        )
        db.add(section)
        sections.append(section)

    evidences: list[WorkSummaryEvidence] = []
    for order, item in enumerate(facts):
        keys = item["section_keys"]
        evidence = WorkSummaryEvidence(
            summary_id=summary.id,
            section_key=keys[0] if keys else "overview",
            section_keys_json=json.dumps(keys, ensure_ascii=False),
            source_type=item["source_type"],
            source_id=item["source_id"],
            sort_order=order,
            occurred_on=item["occurred_on"],
            title=item["title"],
            excerpt=item["excerpt"],
            route=item["route"],
        )
        db.add(evidence)
        evidences.append(evidence)

    db.flush()
    _create_version(
        db,
        summary,
        sections,
        evidences,
        note="系统生成事实版",
    )
    db.commit()
    db.refresh(summary)
    return _summary_detail(db, summary)


def get_summary_detail(
    db: Session,
    *,
    user: User,
    summary_id: str,
) -> dict[str, Any]:
    summary = _summary_or_404(db, user, summary_id)
    return _summary_detail(db, summary)


def update_summary(
    db: Session,
    *,
    user: User,
    summary_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    summary = _summary_or_404(db, user, summary_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise GrowthError("总结标题不能为空", 400)
        summary.title = title
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in SUMMARY_STATUSES:
            raise GrowthError("总结状态不正确", 400)
        summary.status = payload["status"]
    sections = _summary_sections(db, summary.id)
    section_map = {item.section_key: item for item in sections}
    changed = False
    for update in payload.get("sections") or []:
        key = _clean_text(update.get("section_key"), max_len=32)
        section = section_map.get(key)
        if section is None:
            continue
        new_content = _clean_text(update.get("content"))
        if section.content != new_content:
            section.content = new_content
            section.source_kind = "manual"
            section.ai_draft = False
            section.updated_at = utcnow()
            changed = True
    if summary.updated_at is None or changed:
        summary.updated_at = utcnow()
    summary.version_no = max(summary.version_no, 0) + 1
    evidences = _summary_evidences(db, summary.id)
    note = _clean_text(payload.get("version_note"), max_len=240) or "教师保存修改"
    _create_version(db, summary, sections, evidences, note=note)
    db.commit()
    db.refresh(summary)
    return _summary_detail(db, summary)


def delete_summary(db: Session, *, user: User, summary_id: str) -> dict[str, bool]:
    summary = _summary_or_404(db, user, summary_id)
    db.delete(summary)
    db.commit()
    return {"ok": True}


def _sanitize_for_ai(db: Session, user: User, text: str) -> str:
    names = list(
        db.scalars(
            select(Student.name).where(
                Student.owner_id == user.id,
                Student.deleted_at.is_(None),
            )
        ).all()
    )
    cleaned = text
    for name in sorted({item for item in names if item and len(item) >= 2}, key=len, reverse=True):
        cleaned = cleaned.replace(name, "某学生")
    return cleaned


def _strip_code_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def polish_summary_with_ai(
    db: Session,
    *,
    user: User,
    summary_id: str,
) -> dict[str, Any]:
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise GrowthError("尚未配置 DeepSeek API Key；事实版总结仍可完整使用", 400)
    summary = _summary_or_404(db, user, summary_id)
    sections = _summary_sections(db, summary.id)
    source = {
        item.section_key: {
            "title": item.title,
            "content": _sanitize_for_ai(db, user, item.content),
        }
        for item in sections
    }
    prompt = (
        "你是教师工作总结润色助手。只能改写已有事实，不得增加任何新事实、数字、日期、"
        "证书、荣誉、活动或个人姓名。保持中文、简洁、正式。"
        "输入为多段 JSON，请返回 JSON 对象："
        '{"sections":{"section_key":"润色后的正文"}}。'
        "不要输出 Markdown 代码块。\n\n"
        + json.dumps({"sections": source}, ensure_ascii=False)
    )
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    payload = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": "只润色事实，不新增事实。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib_request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib_request.urlopen(req, timeout=30) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except (urllib_error.URLError, TimeoutError, ValueError) as exc:
        raise GrowthError("AI 润色请求失败，请稍后重试；事实版不受影响", 502) from exc
    try:
        content = response_data["choices"][0]["message"]["content"]
        result = json.loads(_strip_code_fence(content))
        polished = result["sections"]
        if not isinstance(polished, dict):
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise GrowthError("AI 返回格式无法解析，事实版不受影响", 502) from exc

    changed = False
    for section in sections:
        value = polished.get(section.section_key)
        if isinstance(value, str) and value.strip():
            section.content = value.strip()
            section.source_kind = "ai"
            section.ai_draft = True
            section.updated_at = utcnow()
            changed = True
    if not changed:
        raise GrowthError("AI 未返回可用的润色内容", 502)
    summary.use_ai = True
    summary.ai_polished = True
    summary.updated_at = utcnow()
    summary.version_no += 1
    evidences = _summary_evidences(db, summary.id)
    _create_version(
        db,
        summary,
        sections,
        evidences,
        note="AI 润色草稿，需教师审定",
    )
    db.commit()
    db.refresh(summary)
    return {
        "detail": _summary_detail(db, summary),
        "message": "已生成 AI 润色草稿，请逐段审定后再定稿。",
    }


def export_summary(
    db: Session,
    *,
    user: User,
    summary_id: str,
    file_format: str,
) -> tuple[bytes, str, str]:
    summary = _summary_or_404(db, user, summary_id)
    detail = _summary_detail(db, summary)
    safe_title = re.sub(r'[\\/:*?"<>|]+', "_", summary.title).strip() or "工作总结"
    if file_format == "docx":
        return (
            summary_export.build_summary_docx(detail),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{safe_title}.docx",
        )
    if file_format == "pdf":
        return (
            summary_export.build_summary_pdf(detail),
            "application/pdf",
            f"{safe_title}.pdf",
        )
    raise GrowthError("导出格式仅支持 docx 或 pdf", 400)
