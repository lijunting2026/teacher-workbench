"""今日工作台服务：总览、待办、收集箱与周工作简报。"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import SHANGHAI_TZ, local_to_utc, utc_to_local, utcnow
from app.models import (
    HydrationLog,
    InboxItem,
    TeacherStatus,
    TodoItem,
    User,
    WellnessEvent,
)
from app.services import notification_service, status_service, timetable_service, wellness_service
from app.services.errors import TodayError

WEEKDAY_LABELS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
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
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


def _utcnow() -> datetime:
    return utcnow()


def todo_dict(item: TodoItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "title": item.title,
        "note": item.note or "",
        "due_date": item.due_date,
        "priority": item.priority,
        "status": item.status,
        "source": item.source,
        "completed_at": item.completed_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def inbox_dict(item: InboxItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "content": item.content,
        "status": item.status,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _todo_sort_key(item: TodoItem) -> tuple:
    due = item.due_date or date.max
    return (
        0 if item.status == "open" else 1,
        due,
        PRIORITY_ORDER.get(item.priority, 1),
        -item.created_at.timestamp(),
    )


def list_todos(
    db: Session,
    user: User,
    *,
    include_done: bool = False,
) -> dict[str, Any]:
    query = select(TodoItem).where(TodoItem.owner_id == user.id)
    if not include_done:
        query = query.where(TodoItem.status == "open")
    items = sorted(db.scalars(query).all(), key=_todo_sort_key)
    open_count = int(
        db.scalar(
            select(func.count(TodoItem.id)).where(
                TodoItem.owner_id == user.id,
                TodoItem.status == "open",
            )
        )
        or 0
    )
    done_count = int(
        db.scalar(
            select(func.count(TodoItem.id)).where(
                TodoItem.owner_id == user.id,
                TodoItem.status == "done",
            )
        )
        or 0
    )
    return {
        "items": [todo_dict(item) for item in items],
        "open_count": open_count,
        "done_count": done_count,
    }


def create_todo(
    db: Session,
    user: User,
    *,
    title: str,
    note: str | None = None,
    due_date: date | None = None,
    priority: str = "normal",
    source: str = "manual",
) -> dict[str, Any]:
    title = title.strip()
    if not title:
        raise TodayError("待办标题不能为空", 400)
    if priority not in PRIORITY_ORDER:
        raise TodayError("优先级不正确", 400)
    now = _utcnow()
    item = TodoItem(
        owner_id=user.id,
        title=title[:200],
        note=note or None,
        due_date=due_date,
        priority=priority,
        status="open",
        source=source,
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return todo_dict(item)


def _find_todo(db: Session, user: User, todo_id: str) -> TodoItem:
    item = db.get(TodoItem, todo_id)
    if item is None or item.owner_id != user.id:
        raise TodayError("待办不存在", 404)
    return item


def update_todo(
    db: Session,
    user: User,
    todo_id: str,
    *,
    title: str | None = None,
    note: str | None = None,
    due_date: date | None = None,
    due_date_provided: bool = False,
    priority: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    item = _find_todo(db, user, todo_id)
    now = _utcnow()
    if title is not None:
        cleaned = title.strip()
        if not cleaned:
            raise TodayError("待办标题不能为空", 400)
        item.title = cleaned[:200]
    if note is not None:
        item.note = note or None
    if due_date_provided:
        item.due_date = due_date
    if priority is not None:
        if priority not in PRIORITY_ORDER:
            raise TodayError("优先级不正确", 400)
        item.priority = priority
    if status is not None:
        if status not in {"open", "done"}:
            raise TodayError("待办状态不正确", 400)
        if status == "done" and item.status != "done":
            item.completed_at = now
        if status == "open":
            item.completed_at = None
        item.status = status
    item.updated_at = now
    db.commit()
    db.refresh(item)
    return todo_dict(item)


def delete_todo(db: Session, user: User, todo_id: str) -> dict[str, bool]:
    item = _find_todo(db, user, todo_id)
    db.delete(item)
    db.commit()
    return {"ok": True}


def list_inbox(db: Session, user: User) -> dict[str, Any]:
    items = list(
        db.scalars(
            select(InboxItem)
            .where(
                InboxItem.owner_id == user.id,
                InboxItem.status == "inbox",
            )
            .order_by(InboxItem.created_at.desc())
        ).all()
    )
    return {
        "items": [inbox_dict(item) for item in items],
        "count": len(items),
    }


def create_inbox(db: Session, user: User, *, content: str) -> dict[str, Any]:
    cleaned = content.strip()
    if not cleaned:
        raise TodayError("收集内容不能为空", 400)
    now = _utcnow()
    item = InboxItem(
        owner_id=user.id,
        content=cleaned[:1000],
        status="inbox",
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return inbox_dict(item)


def _find_inbox(db: Session, user: User, inbox_id: str) -> InboxItem:
    item = db.get(InboxItem, inbox_id)
    if item is None or item.owner_id != user.id:
        raise TodayError("收集项不存在", 404)
    return item


def convert_inbox(db: Session, user: User, inbox_id: str) -> dict[str, Any]:
    item = _find_inbox(db, user, inbox_id)
    if item.status != "inbox":
        raise TodayError("这条收集已经处理过了", 409)
    title = item.content.strip().splitlines()[0][:200] if item.content.strip() else "收集箱事项"
    todo = create_todo(
        db,
        user,
        title=title,
        note=item.content if len(item.content) > len(title) else None,
        source="inbox",
    )
    item.status = "converted"
    item.updated_at = _utcnow()
    db.commit()
    db.refresh(item)
    return {"inbox_item": inbox_dict(item), "todo": todo}


def delete_inbox(db: Session, user: User, inbox_id: str) -> dict[str, bool]:
    item = _find_inbox(db, user, inbox_id)
    db.delete(item)
    db.commit()
    return {"ok": True}


def _local_day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min, tzinfo=SHANGHAI_TZ)
    end_local = start_local + timedelta(days=1)
    return local_to_utc(start_local), local_to_utc(end_local)


def build_overview(
    db: Session,
    user: User,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    local = utc_to_local(now)
    if local.hour < 6:
        greeting_word = "夜深了"
    elif local.hour < 11:
        greeting_word = "早上好"
    elif local.hour < 13:
        greeting_word = "中午好"
    elif local.hour < 18:
        greeting_word = "下午好"
    else:
        greeting_word = "晚上好"
    display_name = user.display_name or user.username
    timetable = timetable_service.build_today_briefing(db, user=user, now_utc=now)
    status = status_service.get_current_status(db, user=user, now_utc=now)
    wellness = wellness_service.get_wellness_today(db, user=user, now_utc=now)
    todos = list_todos(db, user, include_done=False)
    inbox = list_inbox(db, user)
    notifications = notification_service.list_notifications(
        db,
        owner_id=user.id,
        now=now,
        limit=12,
    )
    is_friday = local.isoweekday() == 5
    return {
        "date": local.date(),
        "weekday": local.isoweekday(),
        "weekday_label": WEEKDAY_LABELS[local.weekday()],
        "now": local.strftime("%H:%M"),
        "greeting": f"{greeting_word}，{display_name}",
        "timetable": timetable,
        "status": status,
        "wellness": wellness,
        "todos": todos["items"][:8],
        "todos_open_count": todos["open_count"],
        "todos_done_count": todos["done_count"],
        "inbox": inbox["items"][:6],
        "inbox_count": inbox["count"],
        "notifications": {
            "unread_count": notifications["unread_count"],
            "queued_count": notifications["queued_count"],
            "items": notifications["items"][:4],
        },
        "is_friday": is_friday,
        "weekly_brief_label": "周五 · 本周简报" if is_friday else "本周简报",
    }


def build_weekly_brief(
    db: Session,
    user: User,
    *,
    week_start: date | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    local_today = utc_to_local(now).date()
    week_start_date = timetable_service.monday_of(week_start or local_today)
    week_end_date = week_start_date + timedelta(days=6)
    start_utc, _ = _local_day_bounds_utc(week_start_date)
    _, end_utc = _local_day_bounds_utc(week_end_date)

    view = timetable_service.build_week_view(
        db,
        user=user,
        scope="personal",
        week_start=week_start_date,
        now_utc=now,
    )
    summary = view["summary"]
    teaching_total = (
        summary["my_regular_count"]
        + summary["my_morning_test_count"]
        + summary["my_evening_study_count"]
    )
    class_names = sorted({slot["class_name"] for slot in view["slots"]})
    teaching_items: list[str] = []
    if summary["my_regular_count"]:
        teaching_items.append(f"常规课 {summary['my_regular_count']} 节")
    if summary["my_morning_test_count"]:
        teaching_items.append(f"早测 {summary['my_morning_test_count']} 次")
    if summary["my_evening_study_count"]:
        teaching_items.append(f"晚修 {summary['my_evening_study_count']} 次")
    if class_names:
        teaching_items.append(f"涉及班级：{'、'.join(class_names[:6])}")

    completed_todos = list(
        db.scalars(
            select(TodoItem)
            .where(
                TodoItem.owner_id == user.id,
                TodoItem.status == "done",
                TodoItem.completed_at.is_not(None),
                TodoItem.completed_at >= start_utc,
                TodoItem.completed_at < end_utc,
            )
            .order_by(TodoItem.completed_at.desc())
        ).all()
    )
    open_todos = list(
        db.scalars(
            select(TodoItem).where(
                TodoItem.owner_id == user.id,
                TodoItem.status == "open",
            )
        ).all()
    )
    todo_items = [f"已完成：{item.title}" for item in completed_todos[:3]]
    if open_todos:
        todo_items.append(f"仍待处理 {len(open_todos)} 项")
        for item in open_todos[:2]:
            todo_items.append(f"待办：{item.title}")

    status_rows = list(
        db.scalars(
            select(TeacherStatus)
            .where(
                TeacherStatus.owner_id == user.id,
                TeacherStatus.source == "manual",
                TeacherStatus.start_at >= start_utc,
                TeacherStatus.start_at < end_utc,
            )
            .order_by(TeacherStatus.start_at.asc())
        ).all()
    )
    status_groups: dict[str, dict[str, int]] = {}
    for row in status_rows:
        end_at = row.end_at or now
        minutes = max(0, int((min(end_at, now) - row.start_at).total_seconds() // 60))
        group = status_groups.setdefault(row.status_type, {"count": 0, "minutes": 0})
        group["count"] += 1
        group["minutes"] += minutes
    status_items = [
        f"{STATUS_NAMES.get(code, code)} {data['count']} 次 · 约 {data['minutes']} 分钟"
        for code, data in sorted(
            status_groups.items(),
            key=lambda pair: (-pair[1]["count"], -pair[1]["minutes"]),
        )[:5]
    ]

    inbox_rows = list(
        db.scalars(
            select(InboxItem)
            .where(
                InboxItem.owner_id == user.id,
                InboxItem.created_at >= start_utc,
                InboxItem.created_at < end_utc,
            )
            .order_by(InboxItem.created_at.desc())
        ).all()
    )
    inbox_items = [item.content.strip().splitlines()[0][:80] for item in inbox_rows[:3]]

    hydration_count = int(
        db.scalar(
            select(func.count(HydrationLog.id)).where(
                HydrationLog.owner_id == user.id,
                HydrationLog.logged_at >= start_utc,
                HydrationLog.logged_at < end_utc,
            )
        )
        or 0
    )
    hydration_ml = int(
        db.scalar(
            select(func.coalesce(func.sum(HydrationLog.amount_ml), 0)).where(
                HydrationLog.owner_id == user.id,
                HydrationLog.logged_at >= start_utc,
                HydrationLog.logged_at < end_utc,
            )
        )
        or 0
    )
    break_count = int(
        db.scalar(
            select(func.count(WellnessEvent.id)).where(
                WellnessEvent.owner_id == user.id,
                WellnessEvent.event_type == "sedentary",
                WellnessEvent.action == "done",
                WellnessEvent.created_at >= start_utc,
                WellnessEvent.created_at < end_utc,
            )
        )
        or 0
    )
    health_items: list[str] = []
    if hydration_count:
        health_items.append(f"喝水 {hydration_count} 次，共约 {hydration_ml} ml")
    if break_count:
        health_items.append(f"起身活动 {break_count} 次")
    if not health_items:
        health_items.append("本周还没有健康记录")

    sections = [
        {
            "key": "teaching",
            "title": "本周教学",
            "summary": (
                f"常规课 {summary['my_regular_count']} 节，"
                f"早测 {summary['my_morning_test_count']} 次，"
                f"晚修 {summary['my_evening_study_count']} 次"
            ),
            "items": teaching_items or ["本周暂无个人课表记录"],
            "count": teaching_total,
        },
        {
            "key": "todos",
            "title": "待办与完成",
            "summary": f"完成 {len(completed_todos)} 项，仍待处理 {len(open_todos)} 项",
            "items": todo_items or ["本周没有待办记录"],
            "count": len(completed_todos) + len(open_todos),
        },
        {
            "key": "status",
            "title": "专注状态",
            "summary": f"手动状态记录 {len(status_rows)} 条",
            "items": status_items or ["本周还没有手动状态记录"],
            "count": len(status_rows),
        },
        {
            "key": "inbox",
            "title": "收集与记录",
            "summary": f"收集箱新增 {len(inbox_rows)} 条",
            "items": inbox_items or ["本周没有收集记录"],
            "count": len(inbox_rows),
        },
        {
            "key": "health",
            "title": "健康习惯",
            "summary": f"喝水 {hydration_count} 次，起身活动 {break_count} 次",
            "items": health_items,
            "count": hydration_count + break_count,
        },
    ]
    record_count = (
        len(completed_todos)
        + len(status_rows)
        + len(inbox_rows)
        + hydration_count
        + break_count
    )
    is_sufficient = record_count > 0 or teaching_total > 0
    if not is_sufficient:
        message = "本周记录不足，先完成几项工作或记几笔再生成。"
    elif record_count == 0:
        message = "已根据本周课表生成简报，其他工作记录还不多。"
    else:
        message = "简报已根据本周真实记录生成，可复制或导出 Markdown。"

    total_slots = int(summary["total_slots"])
    generated_at = utc_to_local(now)
    lines = [
        f"# 本周工作简报（{week_start_date.isoformat()} 至 {week_end_date.isoformat()}）",
        "",
        f"> 生成时间：{generated_at.strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    for section in sections:
        lines.append(f"## {section['title']}")
        for item in section["items"]:
            lines.append(f"- {item}")
        lines.append("")

    return {
        "week_start": week_start_date,
        "week_end": week_end_date,
        "week_number": view["week_number"],
        "generated_at": generated_at,
        "is_friday": local_today.isoweekday() == 5,
        "is_sufficient": is_sufficient,
        "message": message,
        "sections": sections,
        "total_slots": total_slots,
        "record_count": record_count,
        "summary_text": "\n".join(lines).strip() + "\n",
    }
