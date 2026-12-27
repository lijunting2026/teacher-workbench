"""教学模块服务：备课、学期计划、作业、考试、学情、打印、资源与调代课。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import math
import unicodedata
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import local_now, parse_hhmm, utcnow
from app.models import (
    Assignment,
    Exam,
    ExamScore,
    LearningReport,
    LessonPlan,
    LessonPlanResourceLink,
    PrintDocument,
    SchoolClass,
    Student,
    TeachingAdjustment,
    TeachingResource,
    TermPlanItem,
    TimetableSlot,
    User,
    WrongQuestion,
)
from app.services.errors import TeachingError
from app.services.xlsx_reader import XlsxReadError, column_letter, read_xlsx

LESSON_STATUSES = {"draft", "ready", "archived"}
TERM_STATUSES = {"planned", "in_progress", "done"}
ASSIGNMENT_STATUSES = {"assigned", "collecting", "grading", "reviewed"}
RESOURCE_TYPES = {"courseware", "worksheet", "link", "video", "other"}
DIFFICULTIES = {"easy", "medium", "hard"}
PRINT_DOC_TYPES = {"exam", "homework", "practice"}
ORIENTATIONS = {"portrait", "landscape"}
QUESTION_TYPES = {"choice", "fill", "solution"}
ADJUSTMENT_TYPES = {
    "swap": "调课",
    "substitute": "代课",
    "cancel": "停课",
    "extra": "临时增加",
}
REPORT_SCOPES = {"class", "student"}

HEADER_HINTS = {
    "student_no": ("学号", "考号", "编号", "座号"),
    "student_name": ("姓名", "名字", "学生"),
    "score": ("成绩", "分数", "得分", "总分"),
}
MISSING_WORDS = {"", "-", "—", "--", "缺考", "缺", "未考", "未录入", "空白"}


def _today() -> date:
    return local_now().date()


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    if max_len is not None:
        return text[:max_len]
    return text


def _clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = _clean_text(value, max_len=max_len)
    return text or None


def _class_or_404(db: Session, class_id: str | None) -> SchoolClass | None:
    if not class_id:
        return None
    school_class = db.get(SchoolClass, class_id)
    if school_class is None:
        raise TeachingError("班级不存在", 404)
    return school_class


def _class_name(db: Session, class_id: str | None) -> str | None:
    if not class_id:
        return None
    school_class = db.get(SchoolClass, class_id)
    return school_class.name if school_class is not None else None


def _student_count(db: Session, user_id: str, class_id: str | None) -> int:
    if not class_id:
        return 0
    return int(
        db.scalar(
            select(func.count(Student.id)).where(
                Student.owner_id == user_id,
                Student.class_id == class_id,
                Student.deleted_at.is_(None),
            )
        )
        or 0
    )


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


def _resource_or_404(db: Session, user: User, resource_id: str | None) -> TeachingResource | None:
    if not resource_id:
        return None
    resource = db.get(TeachingResource, resource_id)
    if resource is None or resource.owner_id != user.id:
        raise TeachingError("教学资源不存在", 404)
    return resource


def _lesson_or_404(db: Session, user: User, lesson_id: str) -> LessonPlan:
    lesson = db.get(LessonPlan, lesson_id)
    if lesson is None or lesson.owner_id != user.id:
        raise TeachingError("教案不存在", 404)
    return lesson


def _term_plan_or_404(db: Session, user: User, item_id: str) -> TermPlanItem:
    item = db.get(TermPlanItem, item_id)
    if item is None or item.owner_id != user.id:
        raise TeachingError("学期计划项不存在", 404)
    return item


def _assignment_or_404(db: Session, user: User, assignment_id: str) -> Assignment:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or assignment.owner_id != user.id:
        raise TeachingError("作业记录不存在", 404)
    return assignment


def _exam_or_404(db: Session, user: User, exam_id: str) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("考试记录不存在", 404)
    return exam


def _print_or_404(db: Session, user: User, document_id: str) -> PrintDocument:
    document = db.get(PrintDocument, document_id)
    if document is None or document.owner_id != user.id:
        raise TeachingError("打印文档不存在", 404)
    return document


def _wrong_question_or_404(db: Session, user: User, question_id: str) -> WrongQuestion:
    question = db.get(WrongQuestion, question_id)
    if question is None or question.owner_id != user.id:
        raise TeachingError("错题记录不存在", 404)
    return question


def _validate_hhmm(value: str, label: str) -> str:
    cleaned = _clean_text(value)
    try:
        parse_hhmm(cleaned)
    except ValueError as exc:
        raise TeachingError(f"{label}格式应为 HH:MM", 400) from exc
    return cleaned


# ---------------------------------------------------------------------------
# 总览
# ---------------------------------------------------------------------------


def build_overview(db: Session, *, user: User) -> dict[str, Any]:
    today = _today()
    classes = db.scalars(
        select(SchoolClass).order_by(
            SchoolClass.grade_name,
            SchoolClass.class_no,
            SchoolClass.name,
        )
    ).all()
    return {
        "lesson_plan_count": int(
            db.scalar(
                select(func.count(LessonPlan.id)).where(LessonPlan.owner_id == user.id)
            )
            or 0
        ),
        "lesson_plan_draft_count": int(
            db.scalar(
                select(func.count(LessonPlan.id)).where(
                    LessonPlan.owner_id == user.id,
                    LessonPlan.status == "draft",
                )
            )
            or 0
        ),
        "term_plan_count": int(
            db.scalar(
                select(func.count(TermPlanItem.id)).where(TermPlanItem.owner_id == user.id)
            )
            or 0
        ),
        "term_plan_open_count": int(
            db.scalar(
                select(func.count(TermPlanItem.id)).where(
                    TermPlanItem.owner_id == user.id,
                    TermPlanItem.status != "done",
                )
            )
            or 0
        ),
        "assignment_count": int(
            db.scalar(
                select(func.count(Assignment.id)).where(Assignment.owner_id == user.id)
            )
            or 0
        ),
        "assignment_open_count": int(
            db.scalar(
                select(func.count(Assignment.id)).where(
                    Assignment.owner_id == user.id,
                    Assignment.status != "reviewed",
                )
            )
            or 0
        ),
        "exam_count": int(
            db.scalar(select(func.count(Exam.id)).where(Exam.owner_id == user.id)) or 0
        ),
        "resource_count": int(
            db.scalar(
                select(func.count(TeachingResource.id)).where(
                    TeachingResource.owner_id == user.id
                )
            )
            or 0
        ),
        "print_document_count": int(
            db.scalar(
                select(func.count(PrintDocument.id)).where(PrintDocument.owner_id == user.id)
            )
            or 0
        ),
        "today_adjustment_count": int(
            db.scalar(
                select(func.count(TeachingAdjustment.id)).where(
                    TeachingAdjustment.owner_id == user.id,
                    TeachingAdjustment.change_date == today,
                    TeachingAdjustment.confirmed_at.is_not(None),
                )
            )
            or 0
        ),
        "classes": [
            {
                "id": item.id,
                "name": item.name,
                "grade_name": item.grade_name,
                "class_no": item.class_no,
                "student_count": _student_count(db, user.id, item.id),
            }
            for item in classes
        ],
    }


# ---------------------------------------------------------------------------
# 备课与学期计划
# ---------------------------------------------------------------------------


def _lesson_resource_ids(db: Session, lesson_id: str) -> list[str]:
    return list(
        db.scalars(
            select(LessonPlanResourceLink.resource_id)
            .where(LessonPlanResourceLink.lesson_plan_id == lesson_id)
            .order_by(LessonPlanResourceLink.created_at.asc())
        ).all()
    )


def _lesson_plan_dict(
    db: Session,
    plan: LessonPlan,
    *,
    resource_ids: list[str] | None = None,
) -> dict[str, Any]:
    ids = resource_ids if resource_ids is not None else _lesson_resource_ids(db, plan.id)
    return {
        "id": plan.id,
        "title": plan.title,
        "subject_name": plan.subject_name,
        "grade_name": plan.grade_name,
        "class_id": plan.class_id,
        "class_name": _class_name(db, plan.class_id),
        "lesson_date": plan.lesson_date,
        "status": plan.status,
        "objectives": plan.objectives,
        "key_points": plan.key_points,
        "difficulties": plan.difficulties,
        "procedure": plan.procedure,
        "board_design": plan.board_design,
        "homework": plan.homework,
        "reflection": plan.reflection,
        "weak_points": plan.weak_points,
        "resource_ids": ids,
        "resource_count": len(ids),
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }


def _sync_lesson_resources(
    db: Session,
    user: User,
    plan: LessonPlan,
    resource_ids: list[str] | None,
) -> list[str]:
    if resource_ids is None:
        return _lesson_resource_ids(db, plan.id)
    cleaned: list[str] = []
    for resource_id in resource_ids:
        if resource_id and resource_id not in cleaned:
            resource = _resource_or_404(db, user, resource_id)
            if resource is not None:
                cleaned.append(resource.id)
    existing = db.scalars(
        select(LessonPlanResourceLink).where(
            LessonPlanResourceLink.owner_id == user.id,
            LessonPlanResourceLink.lesson_plan_id == plan.id,
        )
    ).all()
    existing_by_resource = {link.resource_id: link for link in existing}
    for resource_id, link in existing_by_resource.items():
        if resource_id not in cleaned:
            db.delete(link)
    for resource_id in cleaned:
        if resource_id not in existing_by_resource:
            db.add(
                LessonPlanResourceLink(
                    owner_id=user.id,
                    lesson_plan_id=plan.id,
                    resource_id=resource_id,
                )
            )
    return cleaned


def list_lesson_plans(
    db: Session,
    *,
    user: User,
    class_id: str | None = None,
    search: str = "",
) -> list[dict[str, Any]]:
    query = select(LessonPlan).where(LessonPlan.owner_id == user.id)
    if class_id:
        query = query.where(LessonPlan.class_id == class_id)
    plans = list(
        db.scalars(
            query.order_by(
                LessonPlan.lesson_date.is_(None),
                LessonPlan.lesson_date.desc(),
                LessonPlan.updated_at.desc(),
            )
        ).all()
    )
    needle = search.strip().lower()
    if needle:
        plans = [
            item
            for item in plans
            if needle in item.title.lower()
            or needle in item.subject_name.lower()
            or needle in item.objectives.lower()
            or needle in item.key_points.lower()
        ]
    return [_lesson_plan_dict(db, item) for item in plans]


def create_lesson_plan(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写教案标题", 400)
    status = payload.get("status", "draft")
    if status not in LESSON_STATUSES:
        raise TeachingError("教案状态不正确", 400)
    school_class = _class_or_404(db, payload.get("class_id"))
    plan = LessonPlan(
        owner_id=user.id,
        class_id=school_class.id if school_class else None,
        title=title,
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        grade_name=_clean_optional(payload.get("grade_name"), max_len=40)
        or (school_class.grade_name if school_class else None),
        lesson_date=payload.get("lesson_date"),
        status=status,
        objectives=_clean_text(payload.get("objectives")),
        key_points=_clean_text(payload.get("key_points")),
        difficulties=_clean_text(payload.get("difficulties")),
        procedure=_clean_text(payload.get("procedure")),
        board_design=_clean_text(payload.get("board_design")),
        homework=_clean_text(payload.get("homework")),
        reflection=_clean_text(payload.get("reflection")),
        weak_points=_clean_text(payload.get("weak_points")),
    )
    db.add(plan)
    db.flush()
    ids = _sync_lesson_resources(db, user, plan, list(payload.get("resource_ids") or []))
    db.commit()
    db.refresh(plan)
    return _lesson_plan_dict(db, plan, resource_ids=ids)


def build_lesson_plan_detail(
    db: Session,
    *,
    user: User,
    lesson_id: str,
) -> dict[str, Any]:
    plan = _lesson_or_404(db, user, lesson_id)
    ids = _lesson_resource_ids(db, plan.id)
    resources: list[dict[str, Any]] = []
    if ids:
        resource_rows = db.scalars(
            select(TeachingResource).where(
                TeachingResource.owner_id == user.id,
                TeachingResource.id.in_(ids),
            )
        ).all()
        resource_map = {item.id: item for item in resource_rows}
        resources = [
            {
                "id": item.id,
                "title": item.title,
                "resource_type": item.resource_type,
                "tags": _tags_from_json(item.tags_json),
            }
            for item_id in ids
            if (item := resource_map.get(item_id)) is not None
        ]
    wrong_questions = db.scalars(
        select(WrongQuestion)
        .where(
            WrongQuestion.owner_id == user.id,
            WrongQuestion.lesson_plan_id == plan.id,
        )
        .order_by(WrongQuestion.updated_at.desc())
    ).all()
    data = _lesson_plan_dict(db, plan, resource_ids=ids)
    data["resources"] = resources
    data["wrong_questions"] = [
        {
            "id": item.id,
            "question_no": item.question_no,
            "knowledge_point": item.knowledge_point,
            "wrong_count": item.wrong_count,
            "total_count": item.total_count,
            "difficulty": item.difficulty,
        }
        for item in wrong_questions
    ]
    return data


def update_lesson_plan(
    db: Session,
    *,
    user: User,
    lesson_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = _lesson_or_404(db, user, lesson_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("教案标题不能为空", 400)
        plan.title = title
    if "subject_name" in payload and payload["subject_name"] is not None:
        plan.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "class_id" in payload:
        school_class = _class_or_404(db, payload["class_id"])
        plan.class_id = school_class.id if school_class else None
        if school_class and not plan.grade_name:
            plan.grade_name = school_class.grade_name
    if "grade_name" in payload:
        plan.grade_name = _clean_optional(payload["grade_name"], max_len=40)
    if "lesson_date" in payload:
        plan.lesson_date = payload["lesson_date"]
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in LESSON_STATUSES:
            raise TeachingError("教案状态不正确", 400)
        plan.status = payload["status"]
    for field in (
        "objectives",
        "key_points",
        "difficulties",
        "procedure",
        "board_design",
        "homework",
        "reflection",
        "weak_points",
    ):
        if field in payload and payload[field] is not None:
            setattr(plan, field, _clean_text(payload[field]))
    ids = _sync_lesson_resources(db, user, plan, payload.get("resource_ids"))
    plan.updated_at = utcnow()
    db.commit()
    db.refresh(plan)
    return _lesson_plan_dict(db, plan, resource_ids=ids)


def _term_plan_dict(item: TermPlanItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "semester_label": item.semester_label,
        "subject_name": item.subject_name,
        "week_no": item.week_no,
        "title": item.title,
        "focus": item.focus,
        "status": item.status,
        "start_date": item.start_date,
        "end_date": item.end_date,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_term_plan(
    db: Session,
    *,
    user: User,
    semester_label: str = "",
) -> list[dict[str, Any]]:
    query = select(TermPlanItem).where(TermPlanItem.owner_id == user.id)
    if semester_label.strip():
        query = query.where(TermPlanItem.semester_label == semester_label.strip())
    items = db.scalars(
        query.order_by(
            TermPlanItem.week_no.is_(None),
            TermPlanItem.week_no.asc(),
            TermPlanItem.created_at.asc(),
        )
    ).all()
    return [_term_plan_dict(item) for item in items]


def _validate_term_dates(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise TeachingError("开始日期不能晚于结束日期", 400)


def create_term_plan_item(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写学期计划标题", 400)
    status = payload.get("status", "planned")
    if status not in TERM_STATUSES:
        raise TeachingError("学期计划状态不正确", 400)
    _validate_term_dates(payload.get("start_date"), payload.get("end_date"))
    item = TermPlanItem(
        owner_id=user.id,
        semester_label=_clean_text(payload.get("semester_label"), max_len=80),
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        week_no=payload.get("week_no"),
        title=title,
        focus=_clean_text(payload.get("focus")),
        status=status,
        start_date=payload.get("start_date"),
        end_date=payload.get("end_date"),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _term_plan_dict(item)


def update_term_plan_item(
    db: Session,
    *,
    user: User,
    item_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _term_plan_or_404(db, user, item_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("学期计划标题不能为空", 400)
        item.title = title
    if "semester_label" in payload and payload["semester_label"] is not None:
        item.semester_label = _clean_text(payload["semester_label"], max_len=80)
    if "subject_name" in payload and payload["subject_name"] is not None:
        item.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "week_no" in payload:
        item.week_no = payload["week_no"]
    if "focus" in payload and payload["focus"] is not None:
        item.focus = _clean_text(payload["focus"])
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in TERM_STATUSES:
            raise TeachingError("学期计划状态不正确", 400)
        item.status = payload["status"]
    start_date = payload.get("start_date", item.start_date)
    end_date = payload.get("end_date", item.end_date)
    _validate_term_dates(start_date, end_date)
    if "start_date" in payload:
        item.start_date = payload["start_date"]
    if "end_date" in payload:
        item.end_date = payload["end_date"]
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _term_plan_dict(item)


# ---------------------------------------------------------------------------
# 教学资源
# ---------------------------------------------------------------------------


def _resource_dict(item: TeachingResource) -> dict[str, Any]:
    return {
        "id": item.id,
        "title": item.title,
        "resource_type": item.resource_type,
        "subject_name": item.subject_name,
        "grade_name": item.grade_name,
        "description": item.description,
        "tags": _tags_from_json(item.tags_json),
        "external_url": item.external_url,
        "local_path": item.local_path,
        "content": item.content,
        "favorite": item.favorite,
        "use_count": item.use_count,
        "last_used_at": item.last_used_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_resources(
    db: Session,
    *,
    user: User,
    resource_type: str | None = None,
    search: str = "",
) -> list[dict[str, Any]]:
    query = select(TeachingResource).where(TeachingResource.owner_id == user.id)
    if resource_type:
        if resource_type not in RESOURCE_TYPES:
            raise TeachingError("资源类型不正确", 400)
        query = query.where(TeachingResource.resource_type == resource_type)
    items = list(
        db.scalars(
            query.order_by(
                TeachingResource.favorite.desc(),
                TeachingResource.last_used_at.is_(None),
                TeachingResource.last_used_at.desc(),
                TeachingResource.updated_at.desc(),
            )
        ).all()
    )
    needle = search.strip().lower()
    if needle:
        items = [
            item
            for item in items
            if needle in item.title.lower()
            or needle in item.description.lower()
            or needle in item.subject_name.lower()
            or needle in " ".join(_tags_from_json(item.tags_json)).lower()
        ]
    return [_resource_dict(item) for item in items]


def create_resource(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写资源标题", 400)
    resource_type = payload.get("resource_type", "courseware")
    if resource_type not in RESOURCE_TYPES:
        raise TeachingError("资源类型不正确", 400)
    item = TeachingResource(
        owner_id=user.id,
        title=title,
        resource_type=resource_type,
        subject_name=_clean_text(payload.get("subject_name"), max_len=80),
        grade_name=_clean_text(payload.get("grade_name"), max_len=40),
        description=_clean_text(payload.get("description")),
        tags_json=json.dumps(
            _normalize_tags(payload.get("tags")),
            ensure_ascii=False,
        ),
        external_url=_clean_optional(payload.get("external_url"), max_len=500),
        local_path=_clean_optional(payload.get("local_path"), max_len=500),
        content=_clean_text(payload.get("content")),
        favorite=bool(payload.get("favorite", False)),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _resource_dict(item)


def update_resource(
    db: Session,
    *,
    user: User,
    resource_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _resource_or_404(db, user, resource_id)
    if item is None:
        raise TeachingError("教学资源不存在", 404)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("资源标题不能为空", 400)
        item.title = title
    if "resource_type" in payload and payload["resource_type"] is not None:
        if payload["resource_type"] not in RESOURCE_TYPES:
            raise TeachingError("资源类型不正确", 400)
        item.resource_type = payload["resource_type"]
    if "subject_name" in payload and payload["subject_name"] is not None:
        item.subject_name = _clean_text(payload["subject_name"], max_len=80)
    if "grade_name" in payload and payload["grade_name"] is not None:
        item.grade_name = _clean_text(payload["grade_name"], max_len=40)
    if "description" in payload and payload["description"] is not None:
        item.description = _clean_text(payload["description"])
    if "tags" in payload and payload["tags"] is not None:
        item.tags_json = json.dumps(_normalize_tags(payload["tags"]), ensure_ascii=False)
    if "external_url" in payload:
        item.external_url = _clean_optional(payload["external_url"], max_len=500)
    if "local_path" in payload:
        item.local_path = _clean_optional(payload["local_path"], max_len=500)
    if "content" in payload and payload["content"] is not None:
        item.content = _clean_text(payload["content"])
    if "favorite" in payload and payload["favorite"] is not None:
        item.favorite = bool(payload["favorite"])
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _resource_dict(item)


def use_resource(
    db: Session,
    *,
    user: User,
    resource_id: str,
) -> dict[str, Any]:
    item = _resource_or_404(db, user, resource_id)
    if item is None:
        raise TeachingError("教学资源不存在", 404)
    item.use_count += 1
    item.last_used_at = utcnow()
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _resource_dict(item)


# ---------------------------------------------------------------------------
# 作业
# ---------------------------------------------------------------------------


def _assignment_dict(db: Session, item: Assignment, *, total_students: int | None = None) -> dict[str, Any]:
    total = total_students if total_students is not None else _student_count(db, item.owner_id, item.class_id)
    submitted_rate = round((item.submitted_count / total) * 100, 1) if total > 0 else 0.0
    graded_rate = round((item.graded_count / total) * 100, 1) if total > 0 else 0.0
    resource = db.get(TeachingResource, item.resource_id) if item.resource_id else None
    return {
        "id": item.id,
        "class_id": item.class_id,
        "class_name": _class_name(db, item.class_id),
        "resource_id": item.resource_id,
        "resource_title": resource.title if resource is not None and resource.owner_id == item.owner_id else None,
        "title": item.title,
        "subject_name": item.subject_name,
        "description": item.description,
        "assigned_on": item.assigned_on,
        "due_on": item.due_on,
        "status": item.status,
        "submitted_count": item.submitted_count,
        "graded_count": item.graded_count,
        "total_students": total,
        "submitted_rate": submitted_rate,
        "graded_rate": graded_rate,
        "grading_notes": item.grading_notes,
        "review_points": item.review_points,
        "layered_plan": item.layered_plan,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _validate_assignment_counts(
    *,
    submitted_count: int,
    graded_count: int,
    total_students: int,
) -> None:
    if submitted_count < 0 or graded_count < 0:
        raise TeachingError("提交和批改数量不能为负数", 400)
    if graded_count > submitted_count:
        raise TeachingError("已批改数量不能超过已提交数量", 400)
    if total_students > 0 and submitted_count > total_students:
        raise TeachingError(f"已提交数量不能超过班级人数 {total_students}", 400)


def list_assignments(
    db: Session,
    *,
    user: User,
    class_id: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    query = select(Assignment).where(Assignment.owner_id == user.id)
    if class_id:
        query = query.where(Assignment.class_id == class_id)
    if status:
        if status not in ASSIGNMENT_STATUSES:
            raise TeachingError("作业状态不正确", 400)
        query = query.where(Assignment.status == status)
    items = db.scalars(
        query.order_by(Assignment.assigned_on.desc(), Assignment.updated_at.desc())
    ).all()
    totals: dict[str | None, int] = {}
    result: list[dict[str, Any]] = []
    for item in items:
        if item.class_id not in totals:
            totals[item.class_id] = _student_count(db, user.id, item.class_id)
        result.append(_assignment_dict(db, item, total_students=totals[item.class_id]))
    return result


def create_assignment(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写作业标题", 400)
    status = payload.get("status", "assigned")
    if status not in ASSIGNMENT_STATUSES:
        raise TeachingError("作业状态不正确", 400)
    school_class = _class_or_404(db, payload.get("class_id"))
    resource = _resource_or_404(db, user, payload.get("resource_id"))
    assigned_on = payload.get("assigned_on") or _today()
    due_on = payload.get("due_on")
    if due_on and due_on < assigned_on:
        raise TeachingError("截止日期不能早于布置日期", 400)
    submitted_count = int(payload.get("submitted_count") or 0)
    graded_count = int(payload.get("graded_count") or 0)
    total_students = _student_count(db, user.id, school_class.id if school_class else None)
    _validate_assignment_counts(
        submitted_count=submitted_count,
        graded_count=graded_count,
        total_students=total_students,
    )
    item = Assignment(
        owner_id=user.id,
        class_id=school_class.id if school_class else None,
        resource_id=resource.id if resource else None,
        title=title,
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        description=_clean_text(payload.get("description")),
        assigned_on=assigned_on,
        due_on=due_on,
        status=status,
        submitted_count=submitted_count,
        graded_count=graded_count,
        grading_notes=_clean_text(payload.get("grading_notes")),
        review_points=_clean_text(payload.get("review_points")),
        layered_plan=_clean_text(payload.get("layered_plan")),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _assignment_dict(db, item, total_students=total_students)


def update_assignment(
    db: Session,
    *,
    user: User,
    assignment_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _assignment_or_404(db, user, assignment_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("作业标题不能为空", 400)
        item.title = title
    if "subject_name" in payload and payload["subject_name"] is not None:
        item.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "class_id" in payload:
        school_class = _class_or_404(db, payload["class_id"])
        item.class_id = school_class.id if school_class else None
    if "resource_id" in payload:
        resource = _resource_or_404(db, user, payload["resource_id"])
        item.resource_id = resource.id if resource else None
    if "description" in payload and payload["description"] is not None:
        item.description = _clean_text(payload["description"])
    if "assigned_on" in payload and payload["assigned_on"] is not None:
        item.assigned_on = payload["assigned_on"]
    if "due_on" in payload:
        item.due_on = payload["due_on"]
    if item.due_on and item.due_on < item.assigned_on:
        raise TeachingError("截止日期不能早于布置日期", 400)
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in ASSIGNMENT_STATUSES:
            raise TeachingError("作业状态不正确", 400)
        item.status = payload["status"]
    submitted = payload.get("submitted_count", item.submitted_count)
    graded = payload.get("graded_count", item.graded_count)
    total_students = _student_count(db, user.id, item.class_id)
    _validate_assignment_counts(
        submitted_count=int(submitted),
        graded_count=int(graded),
        total_students=total_students,
    )
    if "submitted_count" in payload and payload["submitted_count"] is not None:
        item.submitted_count = int(payload["submitted_count"])
    if "graded_count" in payload and payload["graded_count"] is not None:
        item.graded_count = int(payload["graded_count"])
    for field in ("grading_notes", "review_points", "layered_plan"):
        if field in payload and payload[field] is not None:
            setattr(item, field, _clean_text(payload[field]))
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _assignment_dict(db, item, total_students=total_students)


# ---------------------------------------------------------------------------
# 考试、成绩与学情
# ---------------------------------------------------------------------------


def _exam_scores(db: Session, exam_id: str) -> list[ExamScore]:
    scores = list(
        db.scalars(
            select(ExamScore)
            .where(ExamScore.exam_id == exam_id)
            .order_by(ExamScore.student_no, ExamScore.student_name)
        ).all()
    )
    return sorted(scores, key=lambda item: (item.student_no or "~", item.student_name or "", item.id))


def _score_stats(
    scores: list[ExamScore],
    *,
    full_score: float,
    pass_score: float,
) -> dict[str, Any]:
    recorded = [item.score for item in scores if item.score is not None]
    if recorded:
        pass_count = sum(1 for value in recorded if value >= pass_score)
        excellent_count = sum(1 for value in recorded if value >= full_score * 0.85)
        return {
            "score_total": len(scores),
            "recorded_count": len(recorded),
            "missing_count": len(scores) - len(recorded),
            "average": round(sum(recorded) / len(recorded), 1),
            "highest": round(max(recorded), 1),
            "lowest": round(min(recorded), 1),
            "pass_rate": round((pass_count / len(recorded)) * 100, 1),
            "excellent_rate": round((excellent_count / len(recorded)) * 100, 1),
        }
    return {
        "score_total": len(scores),
        "recorded_count": 0,
        "missing_count": len(scores),
        "average": None,
        "highest": None,
        "lowest": None,
        "pass_rate": None,
        "excellent_rate": None,
    }


def _wrong_question_count(db: Session, exam_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(WrongQuestion.id)).where(WrongQuestion.exam_id == exam_id)
        )
        or 0
    )


def _exam_dict(db: Session, exam: Exam, *, scores: list[ExamScore] | None = None) -> dict[str, Any]:
    score_rows = scores if scores is not None else _exam_scores(db, exam.id)
    stats = _score_stats(
        score_rows,
        full_score=exam.full_score,
        pass_score=exam.pass_score,
    )
    return {
        "id": exam.id,
        "class_id": exam.class_id,
        "class_name": _class_name(db, exam.class_id),
        "name": exam.name,
        "subject_name": exam.subject_name,
        "exam_date": exam.exam_date,
        "full_score": exam.full_score,
        "pass_score": exam.pass_score,
        "description": exam.description,
        **stats,
        "wrong_question_count": _wrong_question_count(db, exam.id),
        "created_at": exam.created_at,
        "updated_at": exam.updated_at,
    }


def _score_dict(item: ExamScore) -> dict[str, Any]:
    return {
        "id": item.id,
        "student_id": item.student_id,
        "student_no": item.student_no,
        "student_name": item.student_name,
        "score": item.score,
        "status": item.status,
        "source": item.source,
        "updated_at": item.updated_at,
    }


def _learning_report_dict(item: LearningReport) -> dict[str, Any]:
    return {
        "id": item.id,
        "exam_id": item.exam_id,
        "class_id": item.class_id,
        "student_id": item.student_id,
        "scope": item.scope,
        "title": item.title,
        "content": item.content,
        "updated_at": item.updated_at,
    }


def list_exams(
    db: Session,
    *,
    user: User,
    class_id: str | None = None,
) -> list[dict[str, Any]]:
    query = select(Exam).where(Exam.owner_id == user.id)
    if class_id:
        query = query.where(Exam.class_id == class_id)
    exams = db.scalars(query.order_by(Exam.exam_date.desc(), Exam.updated_at.desc())).all()
    return [_exam_dict(db, item) for item in exams]


def create_exam(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    name = _clean_text(payload.get("name"), max_len=160)
    if not name:
        raise TeachingError("请填写考试名称", 400)
    school_class = _class_or_404(db, payload.get("class_id"))
    full_score = float(payload.get("full_score") or 100)
    pass_score = float(payload.get("pass_score") or 60)
    if full_score <= 0:
        raise TeachingError("满分必须大于 0", 400)
    if pass_score < 0 or pass_score > full_score:
        raise TeachingError("及格分必须在 0 与满分之间", 400)
    exam = Exam(
        owner_id=user.id,
        class_id=school_class.id if school_class else None,
        name=name,
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        exam_date=payload.get("exam_date") or _today(),
        full_score=full_score,
        pass_score=pass_score,
        description=_clean_text(payload.get("description")),
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return _exam_dict(db, exam)


def update_exam(
    db: Session,
    *,
    user: User,
    exam_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    if "name" in payload and payload["name"] is not None:
        name = _clean_text(payload["name"], max_len=160)
        if not name:
            raise TeachingError("考试名称不能为空", 400)
        exam.name = name
    if "subject_name" in payload and payload["subject_name"] is not None:
        exam.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "class_id" in payload:
        school_class = _class_or_404(db, payload["class_id"])
        exam.class_id = school_class.id if school_class else None
    if "exam_date" in payload and payload["exam_date"] is not None:
        exam.exam_date = payload["exam_date"]
    full_score = float(payload.get("full_score", exam.full_score))
    pass_score = float(payload.get("pass_score", exam.pass_score))
    if full_score <= 0:
        raise TeachingError("满分必须大于 0", 400)
    if pass_score < 0 or pass_score > full_score:
        raise TeachingError("及格分必须在 0 与满分之间", 400)
    if "full_score" in payload and payload["full_score"] is not None:
        exam.full_score = full_score
    if "pass_score" in payload and payload["pass_score"] is not None:
        exam.pass_score = pass_score
    if "description" in payload and payload["description"] is not None:
        exam.description = _clean_text(payload["description"])
    exam.updated_at = utcnow()
    db.commit()
    db.refresh(exam)
    return _exam_dict(db, exam)


def _wrong_question_dict(db: Session, item: WrongQuestion) -> dict[str, Any]:
    exam = db.get(Exam, item.exam_id) if item.exam_id else None
    lesson = db.get(LessonPlan, item.lesson_plan_id) if item.lesson_plan_id else None
    wrong_rate = (
        round((item.wrong_count / item.total_count) * 100, 1)
        if item.total_count > 0
        else 0.0
    )
    return {
        "id": item.id,
        "exam_id": item.exam_id,
        "exam_name": exam.name if exam is not None and exam.owner_id == item.owner_id else None,
        "class_id": item.class_id,
        "class_name": _class_name(db, item.class_id),
        "lesson_plan_id": item.lesson_plan_id,
        "lesson_plan_title": lesson.title
        if lesson is not None and lesson.owner_id == item.owner_id
        else None,
        "question_no": item.question_no,
        "knowledge_point": item.knowledge_point,
        "question_type": item.question_type,
        "wrong_count": item.wrong_count,
        "total_count": item.total_count,
        "wrong_rate": wrong_rate,
        "difficulty": item.difficulty,
        "note": item.note,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_wrong_questions(
    db: Session,
    *,
    user: User,
    exam_id: str | None = None,
    class_id: str | None = None,
    lesson_plan_id: str | None = None,
) -> list[dict[str, Any]]:
    query = select(WrongQuestion).where(WrongQuestion.owner_id == user.id)
    if exam_id:
        query = query.where(WrongQuestion.exam_id == exam_id)
    if class_id:
        query = query.where(WrongQuestion.class_id == class_id)
    if lesson_plan_id:
        query = query.where(WrongQuestion.lesson_plan_id == lesson_plan_id)
    items = db.scalars(
        query.order_by(
            WrongQuestion.wrong_count.desc(),
            WrongQuestion.updated_at.desc(),
        )
    ).all()
    return [_wrong_question_dict(db, item) for item in items]


def _find_learning_report(
    db: Session,
    user: User,
    *,
    exam_id: str | None,
    scope: str,
    student_id: str | None,
) -> LearningReport | None:
    query = select(LearningReport).where(
        LearningReport.owner_id == user.id,
        LearningReport.scope == scope,
    )
    if exam_id:
        query = query.where(LearningReport.exam_id == exam_id)
    else:
        query = query.where(LearningReport.exam_id.is_(None))
    if student_id:
        query = query.where(LearningReport.student_id == student_id)
    else:
        query = query.where(LearningReport.student_id.is_(None))
    return db.scalars(query.order_by(LearningReport.updated_at.desc())).first()


def build_exam_detail(
    db: Session,
    *,
    user: User,
    exam_id: str,
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    scores = _exam_scores(db, exam.id)
    data = _exam_dict(db, exam, scores=scores)
    data["scores"] = [_score_dict(item) for item in scores]
    wrong_questions = list_wrong_questions(db, user=user, exam_id=exam.id)
    data["wrong_questions"] = wrong_questions
    report = _find_learning_report(
        db,
        user,
        exam_id=exam.id,
        scope="class",
        student_id=None,
    )
    data["learning_report"] = _learning_report_dict(report) if report is not None else None
    return data


def _normalize_header_label(value: str) -> str:
    return unicodedata.normalize("NFKC", value or "").strip()


def _detect_score_header(sheet) -> tuple[int, dict[str, int], list[dict[str, Any]]]:
    best_row = 0
    best_mapping: dict[str, int] = {}
    for row_no in sheet.iter_rows()[:20]:
        mapping: dict[str, int] = {}
        for col, raw in sorted(sheet.rows.get(row_no, {}).items()):
            label = _normalize_header_label(raw)
            if not label:
                continue
            if "student_no" not in mapping and any(
                hint in label for hint in HEADER_HINTS["student_no"]
            ):
                mapping["student_no"] = col
            elif "student_name" not in mapping and any(
                hint in label for hint in HEADER_HINTS["student_name"]
            ):
                mapping["student_name"] = col
            elif "score" not in mapping and any(
                hint in label for hint in HEADER_HINTS["score"]
            ):
                mapping["score"] = col
        if "student_name" in mapping and "score" in mapping:
            best_row = row_no
            best_mapping = mapping
            break
    if not best_row:
        raise TeachingError("未找到包含“姓名”和“成绩/分数”的表头行", 400)
    columns: list[dict[str, Any]] = []
    max_col = max(
        (max(row.keys(), default=0) for row in sheet.rows.values() if row),
        default=0,
    )
    for col in range(1, max_col + 1):
        label = _normalize_header_label(sheet.value(best_row, col))
        if not label:
            continue
        samples: list[str] = []
        for row_no in sheet.iter_rows():
            if row_no <= best_row:
                continue
            sample = _normalize_header_label(sheet.value(row_no, col))
            if sample:
                samples.append(sample)
            if len(samples) >= 3:
                break
        columns.append(
            {
                "index": col,
                "letter": column_letter(col),
                "label": label,
                "samples": samples,
            }
        )
    return best_row, best_mapping, columns


def _parse_score_raw(raw: str, full_score: float) -> tuple[float | None, str | None]:
    text = _normalize_header_label(raw).replace(" ", "").replace("\u3000", "")
    if text in MISSING_WORDS:
        return None, "成绩为空或标记为缺考，将记为未录入（不记为 0 分）"
    if text.endswith("分"):
        text = text[:-1]
    try:
        value = float(text)
    except ValueError:
        return None, f"成绩不是数字：{raw}"
    if not math.isfinite(value):
        return None, f"成绩不是有效数字：{raw}"
    if value < 0 or value > full_score:
        return None, f"成绩超出范围 0—{full_score:g}：{raw}"
    return value, None


def _score_key(
    *,
    student_id: str | None,
    student_no: str,
    student_name: str,
) -> tuple[str, str]:
    if student_id:
        return ("student", student_id)
    if student_no:
        return ("no", student_no)
    return ("name", student_name)


def _active_roster(db: Session, user: User, class_id: str | None) -> list[Student]:
    if not class_id:
        return []
    return list(
        db.scalars(
            select(Student).where(
                Student.owner_id == user.id,
                Student.class_id == class_id,
                Student.deleted_at.is_(None),
            )
        ).all()
    )


def _preview_exam_scores(
    db: Session,
    *,
    user: User,
    exam: Exam,
    filename: str,
    content: bytes,
    sheet_name: str | None = None,
) -> dict[str, Any]:
    try:
        workbook = read_xlsx(content)
    except XlsxReadError as exc:
        raise TeachingError(str(exc), 400) from exc
    sheets = [sheet.name for sheet in workbook.sheets]
    if not workbook.sheets:
        raise TeachingError("工作簿中没有工作表", 400)
    sheet = workbook.find_sheet(sheet_name) if sheet_name else workbook.sheets[0]
    if sheet is None:
        raise TeachingError("未找到所选工作表", 400)
    header_row, mapping, columns = _detect_score_header(sheet)

    roster = _active_roster(db, user, exam.class_id)
    roster_by_no = {item.student_no: item for item in roster if item.student_no}
    roster_by_name: dict[str, Student | None] = {}
    for student in roster:
        roster_by_name[student.name] = None if student.name in roster_by_name else student

    existing = {_score_key(student_id=item.student_id, student_no=item.student_no, student_name=item.student_name): item for item in _exam_scores(db, exam.id)}
    seen: set[tuple[str, str]] = set()
    rows: list[dict[str, Any]] = []
    issues: list[str] = []
    for row_no in sheet.iter_rows():
        if row_no <= header_row:
            continue
        student_no = _normalize_header_label(
            sheet.value(row_no, mapping.get("student_no", 0)) if mapping.get("student_no") else ""
        )
        student_name = _normalize_header_label(
            sheet.value(row_no, mapping["student_name"])
        )
        raw_score = sheet.value(row_no, mapping["score"])
        if not student_no and not student_name and not raw_score.strip():
            continue
        if not student_name and not student_no:
            continue
        status = "new"
        message = "可导入"
        existing_id: str | None = None
        score: float | None = None
        if not student_name:
            status = "error"
            message = "缺少姓名，无法导入"
        else:
            score, score_error = _parse_score_raw(raw_score, exam.full_score)
            roster_student: Student | None = None
            if roster:
                roster_student = roster_by_no.get(student_no) if student_no else None
                if roster_student is None:
                    roster_student = roster_by_name.get(student_name)
                if roster_student is None:
                    status = "error"
                    message = f"当前班级名册中未找到该学生：{student_name}（学号/姓名不匹配）"
            if status != "error" and score_error:
                if "未录入" in score_error:
                    status = "missing"
                    message = score_error
                else:
                    status = "error"
                    message = score_error
            elif status != "error" and roster_student is not None and roster_student.student_no and student_no and roster_student.student_no != student_no:
                status = "error"
                message = f"学号与名册不一致：名册为 {roster_student.student_no}"
            if status != "error":
                key = _score_key(
                    student_id=roster_student.id if roster_student else None,
                    student_no=student_no,
                    student_name=student_name,
                )
                if key in seen:
                    status = "error"
                    message = "文件内存在重复学生，已跳过"
                else:
                    seen.add(key)
                existing_row = existing.get(key)
                if existing_row is not None:
                    existing_id = existing_row.id
                    if existing_row.score == score:
                        status = "unchanged"
                        message = "成绩未变化，将跳过"
                    elif status != "missing":
                        status = "update"
                        message = "将更新已有成绩"
        rows.append(
            {
                "row_no": row_no,
                "student_no": student_no,
                "student_name": student_name,
                "score": score,
                "status": status,
                "message": message,
                "existing_id": existing_id,
            }
        )
    summary = {
        "total_rows": len(rows),
        "new_count": sum(1 for row in rows if row["status"] == "new"),
        "update_count": sum(1 for row in rows if row["status"] == "update"),
        "unchanged_count": sum(1 for row in rows if row["status"] == "unchanged"),
        "missing_count": sum(1 for row in rows if row["status"] == "missing"),
        "error_count": sum(1 for row in rows if row["status"] == "error"),
    }
    summary["importable_count"] = summary["total_rows"] - summary["error_count"]
    if not rows:
        issues.append("工作表中没有解析到成绩行，请检查表头与数据区域")
    for row in rows:
        if row["status"] == "error":
            issues.append(f"第 {row['row_no']} 行：{row['message']}")
    return {
        "exam_id": exam.id,
        "exam_name": exam.name,
        "filename": filename,
        "sheet": sheet.name,
        "sheets": sheets,
        "header_row": header_row,
        "columns": columns,
        "mapping": {
            "student_no": mapping.get("student_no"),
            "student_name": mapping.get("student_name"),
            "score": mapping.get("score"),
        },
        "rows": rows,
        "summary": summary,
        "issues": issues,
    }


def preview_exam_scores(
    db: Session,
    *,
    user: User,
    exam_id: str,
    filename: str,
    content: bytes,
    sheet_name: str | None = None,
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    return _preview_exam_scores(
        db,
        user=user,
        exam=exam,
        filename=filename,
        content=content,
        sheet_name=sheet_name,
    )


def commit_exam_scores(
    db: Session,
    *,
    user: User,
    exam_id: str,
    filename: str,
    content: bytes,
    sheet_name: str | None = None,
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    preview = _preview_exam_scores(
        db,
        user=user,
        exam=exam,
        filename=filename,
        content=content,
        sheet_name=sheet_name,
    )
    roster = _active_roster(db, user, exam.class_id)
    roster_by_no = {item.student_no: item for item in roster if item.student_no}
    roster_by_name: dict[str, Student] = {}
    for student in roster:
        roster_by_name.setdefault(student.name, student)
    existing_rows = _exam_scores(db, exam.id)
    existing_by_key = {
        _score_key(
            student_id=item.student_id,
            student_no=item.student_no,
            student_name=item.student_name,
        ): item
        for item in existing_rows
    }
    created_count = 0
    updated_count = 0
    skipped_count = 0
    failed_count = 0
    issues = list(preview["issues"])
    represented: set[str] = set()
    for row in preview["rows"]:
        status = row["status"]
        student: Student | None = None
        if exam.class_id:
            student = roster_by_no.get(row["student_no"]) if row["student_no"] else None
            if student is None:
                student = roster_by_name.get(row["student_name"])
        if student is not None:
            represented.add(student.id)
        if status == "error":
            failed_count += 1
            continue
        key = _score_key(
            student_id=student.id if student else None,
            student_no=row["student_no"],
            student_name=row["student_name"],
        )
        existing = existing_by_key.get(key)
        if status == "unchanged":
            skipped_count += 1
            continue
        if existing is not None:
            existing.student_id = student.id if student else existing.student_id
            existing.student_no = row["student_no"]
            existing.student_name = row["student_name"]
            existing.score = row["score"]
            existing.status = "recorded" if row["score"] is not None else "missing"
            existing.source = "xlsx"
            existing.updated_at = utcnow()
            updated_count += 1
        else:
            new_row = ExamScore(
                owner_id=user.id,
                exam_id=exam.id,
                student_id=student.id if student else None,
                student_no=row["student_no"],
                student_name=row["student_name"],
                score=row["score"],
                status="recorded" if row["score"] is not None else "missing",
                source="xlsx",
            )
            db.add(new_row)
            existing_by_key[key] = new_row
            created_count += 1
    if exam.class_id:
        for student in roster:
            if student.id in represented:
                continue
            existing = next(
                (
                    item
                    for item in existing_rows
                    if item.student_id == student.id
                    or (student.student_no and item.student_no == student.student_no)
                ),
                None,
            )
            if existing is not None:
                continue
            db.add(
                ExamScore(
                    owner_id=user.id,
                    exam_id=exam.id,
                    student_id=student.id,
                    student_no=student.student_no,
                    student_name=student.name,
                    score=None,
                    status="missing",
                    source="xlsx",
                )
            )
            created_count += 1
    db.flush()
    all_scores = _exam_scores(db, exam.id)
    recorded_count = sum(1 for item in all_scores if item.score is not None)
    missing_count = sum(1 for item in all_scores if item.score is None)
    db.commit()
    total_rows = preview["summary"]["total_rows"]
    message = (
        f"成绩导入完成：新增 {created_count} 条，更新 {updated_count} 条，"
        f"跳过 {skipped_count} 条，失败 {failed_count} 条；"
        f"当前已录入 {recorded_count} 人，未录入 {missing_count} 人。"
    )
    return {
        "exam_id": exam.id,
        "exam_name": exam.name,
        "filename": filename,
        "message": message,
        "total_rows": total_rows,
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "failed_count": failed_count,
        "recorded_count": recorded_count,
        "missing_count": missing_count,
        "issues": issues,
    }


def update_exam_score(
    db: Session,
    *,
    user: User,
    exam_id: str,
    score_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    row = db.get(ExamScore, score_id)
    if row is None or row.owner_id != user.id or row.exam_id != exam.id:
        raise TeachingError("成绩记录不存在", 404)
    if "score" in payload:
        score = payload["score"]
        if score is not None:
            score = float(score)
            if score < 0 or score > exam.full_score:
                raise TeachingError(f"成绩必须在 0—{exam.full_score:g} 之间", 400)
        row.score = score
        row.status = "recorded" if score is not None else "missing"
    elif "status" in payload and payload["status"] == "missing":
        row.score = None
        row.status = "missing"
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _score_dict(row)


def create_wrong_question(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    knowledge_point = _clean_text(payload.get("knowledge_point"), max_len=120)
    if not knowledge_point:
        raise TeachingError("请填写知识点", 400)
    difficulty = payload.get("difficulty", "medium")
    if difficulty not in DIFFICULTIES:
        raise TeachingError("难度必须在 easy、medium、hard 中", 400)
    exam = _exam_or_404(db, user, payload.get("exam_id")) if payload.get("exam_id") else None
    lesson = (
        _lesson_or_404(db, user, payload["lesson_plan_id"])
        if payload.get("lesson_plan_id")
        else None
    )
    class_id = payload.get("class_id") or (exam.class_id if exam else None) or (
        lesson.class_id if lesson else None
    )
    school_class = _class_or_404(db, class_id)
    wrong_count = int(payload.get("wrong_count") or 0)
    total_count = int(payload.get("total_count") or 0)
    if wrong_count < 0 or total_count < 0:
        raise TeachingError("错题人数不能为负数", 400)
    if total_count > 0 and wrong_count > total_count:
        raise TeachingError("答错人数不能超过参考人数", 400)
    item = WrongQuestion(
        owner_id=user.id,
        exam_id=exam.id if exam else None,
        class_id=school_class.id if school_class else None,
        lesson_plan_id=lesson.id if lesson else None,
        question_no=_clean_text(payload.get("question_no"), max_len=40),
        knowledge_point=knowledge_point,
        question_type=_clean_text(payload.get("question_type") or "解答题", max_len=24),
        wrong_count=wrong_count,
        total_count=total_count,
        difficulty=difficulty,
        note=_clean_text(payload.get("note")),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _wrong_question_dict(db, item)


def update_wrong_question(
    db: Session,
    *,
    user: User,
    question_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _wrong_question_or_404(db, user, question_id)
    if "lesson_plan_id" in payload:
        lesson = _lesson_or_404(db, user, payload["lesson_plan_id"]) if payload["lesson_plan_id"] else None
        item.lesson_plan_id = lesson.id if lesson else None
    if "question_no" in payload and payload["question_no"] is not None:
        item.question_no = _clean_text(payload["question_no"], max_len=40)
    if "knowledge_point" in payload and payload["knowledge_point"] is not None:
        point = _clean_text(payload["knowledge_point"], max_len=120)
        if not point:
            raise TeachingError("知识点不能为空", 400)
        item.knowledge_point = point
    if "question_type" in payload and payload["question_type"] is not None:
        item.question_type = _clean_text(payload["question_type"], max_len=24) or "解答题"
    wrong_count = int(payload.get("wrong_count", item.wrong_count))
    total_count = int(payload.get("total_count", item.total_count))
    if wrong_count < 0 or total_count < 0:
        raise TeachingError("错题人数不能为负数", 400)
    if total_count > 0 and wrong_count > total_count:
        raise TeachingError("答错人数不能超过参考人数", 400)
    if "wrong_count" in payload and payload["wrong_count"] is not None:
        item.wrong_count = wrong_count
    if "total_count" in payload and payload["total_count"] is not None:
        item.total_count = total_count
    if "difficulty" in payload and payload["difficulty"] is not None:
        if payload["difficulty"] not in DIFFICULTIES:
            raise TeachingError("难度必须在 easy、medium、hard 中", 400)
        item.difficulty = payload["difficulty"]
    if "note" in payload and payload["note"] is not None:
        item.note = _clean_text(payload["note"])
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _wrong_question_dict(db, item)


def list_learning_reports(
    db: Session,
    *,
    user: User,
    exam_id: str | None = None,
    scope: str | None = None,
    student_id: str | None = None,
) -> list[dict[str, Any]]:
    query = select(LearningReport).where(LearningReport.owner_id == user.id)
    if exam_id:
        query = query.where(LearningReport.exam_id == exam_id)
    if scope:
        query = query.where(LearningReport.scope == scope)
    if student_id:
        query = query.where(LearningReport.student_id == student_id)
    items = db.scalars(query.order_by(LearningReport.updated_at.desc())).all()
    return [_learning_report_dict(item) for item in items]


def build_report_draft(
    db: Session,
    *,
    user: User,
    exam_id: str,
    scope: str,
    student_id: str | None = None,
) -> dict[str, str]:
    if scope not in REPORT_SCOPES:
        raise TeachingError("学情报告视角不正确", 400)
    exam = _exam_or_404(db, user, exam_id)
    scores = _exam_scores(db, exam.id)
    stats = _score_stats(scores, full_score=exam.full_score, pass_score=exam.pass_score)
    wrong_questions = list_wrong_questions(db, user=user, exam_id=exam.id)
    class_name = _class_name(db, exam.class_id) or "当前班级"
    if scope == "student":
        if not student_id:
            raise TeachingError("请选择学生", 400)
        student = db.get(Student, student_id)
        if student is None or student.owner_id != user.id:
            raise TeachingError("学生不存在", 404)
        row = next((item for item in scores if item.student_id == student.id), None)
        if row is None:
            raise TeachingError("该学生在本场考试中暂无成绩记录", 404)
        title = f"{exam.name} · {student.name}学情报告"
        if row.score is None:
            content = (
                f"{student.name}同学在《{exam.name}》中尚未录入成绩。\n"
                "系统严格区分“未录入”和“0 分”，请先核对原始成绩后再补充分析。"
            )
        else:
            diff_text = ""
            if stats["average"] is not None:
                diff = round(row.score - float(stats["average"]), 1)
                direction = "高于" if diff > 0 else "低于" if diff < 0 else "等于"
                diff_text = f"，{direction}班级平均分 {abs(diff):g} 分" if diff != 0 else "，与班级平均分持平"
            content = (
                f"【成绩概况】{student.name}同学在《{exam.name}》中得分 {row.score:g} 分"
                f"（满分 {exam.full_score:g} 分，及格线 {exam.pass_score:g} 分）{diff_text}。\n"
                f"【班级参照】本次已录入 {stats['recorded_count']} 人，平均分 {stats['average']} 分，"
                f"最高分 {stats['highest']} 分，最低分 {stats['lowest']} 分，及格率 {stats['pass_rate']}%。\n"
                "【后续关注】结合该生课堂表现与作业情况，补充具体改进建议；本报告仅作教师内部参考，不会自动发送。"
            )
        return {"title": title, "content": content}

    title = f"{exam.name} · {class_name}学情报告"
    lines = [
        f"【考试概况】{class_name}参加《{exam.name}》成绩记录 {stats['score_total']} 人，"
        f"已录入 {stats['recorded_count']} 人，未录入 {stats['missing_count']} 人（未录入与 0 分分开统计）。"
    ]
    if stats["recorded_count"] > 0:
        lines.append(
            f"【成绩统计】平均分 {stats['average']} 分，最高分 {stats['highest']} 分，"
            f"最低分 {stats['lowest']} 分，及格率 {stats['pass_rate']}%，"
            f"优秀率（≥85% 满分）{stats['excellent_rate']}%。"
        )
    else:
        lines.append("【成绩统计】目前没有已录入成绩，暂不生成平均值和比例结论。")
    if wrong_questions:
        top = sorted(
            wrong_questions,
            key=lambda item: (-item["wrong_rate"], -item["wrong_count"]),
        )[:3]
        lines.append("【薄弱知识点】")
        for item in top:
            total = item["total_count"]
            suffix = f"（{item['wrong_count']}/{total}，{item['wrong_rate']}%）" if total else ""
            lines.append(f"- {item['knowledge_point']}{suffix}")
        lines.append(
            f"【后续建议】优先围绕“{top[0]['knowledge_point']}”安排错题讲评和变式练习，"
            "再结合课堂反馈补充分层作业。"
        )
    else:
        lines.append("【薄弱知识点】暂未录入错题统计，可在本场考试中补充后重新生成。")
    lines.append("说明：以上内容按真实成绩与错题统计生成，可在编辑区修改；不会自动发送。")
    return {"title": title, "content": "\n".join(lines)}


def save_learning_report(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    scope = payload.get("scope", "class")
    if scope not in REPORT_SCOPES:
        raise TeachingError("学情报告视角不正确", 400)
    exam = _exam_or_404(db, user, payload.get("exam_id")) if payload.get("exam_id") else None
    student: Student | None = None
    if scope == "student":
        if not payload.get("student_id"):
            raise TeachingError("个人学情报告需要选择学生", 400)
        student = db.get(Student, payload["student_id"])
        if student is None or student.owner_id != user.id:
            raise TeachingError("学生不存在", 404)
    class_id = payload.get("class_id") or (exam.class_id if exam else None) or (
        student.class_id if student else None
    )
    school_class = _class_or_404(db, class_id)
    title = _clean_text(payload.get("title"), max_len=160)
    if not title and exam is not None:
        title = f"{exam.name} · {student.name if student else _class_name(db, class_id) or '班级'}学情报告"
    if not title:
        title = "学情报告"
    report = _find_learning_report(
        db,
        user,
        exam_id=exam.id if exam else None,
        scope=scope,
        student_id=student.id if student else None,
    )
    if report is None:
        report = LearningReport(
            owner_id=user.id,
            exam_id=exam.id if exam else None,
            class_id=school_class.id if school_class else None,
            student_id=student.id if student else None,
            scope=scope,
        )
        db.add(report)
    report.title = title
    report.content = _clean_text(payload.get("content"))
    report.class_id = school_class.id if school_class else None
    report.updated_at = utcnow()
    db.commit()
    db.refresh(report)
    return _learning_report_dict(report)


# ---------------------------------------------------------------------------
# 试卷 / 作业打印
# ---------------------------------------------------------------------------


def _normalize_print_questions(questions: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for index, item in enumerate(questions or [], start=1):
        question_type = item.get("question_type") or "solution"
        if question_type not in QUESTION_TYPES:
            raise TeachingError(f"第 {index} 题题型不正确", 400)
        answer_space = int(item.get("answer_space_mm") or 0)
        if answer_space < 0 or answer_space > 160:
            raise TeachingError(f"第 {index} 题答题空间需在 0—160mm 之间", 400)
        score = float(item.get("score") or 0)
        if score < 0:
            raise TeachingError(f"第 {index} 题分值不能为负数", 400)
        options = [
            _clean_text(option, max_len=200)
            for option in (item.get("options") or [])
            if _clean_text(option)
        ]
        cleaned.append(
            {
                "number": _clean_text(item.get("number") or str(index), max_len=20),
                "question_type": question_type,
                "prompt": _clean_text(item.get("prompt")),
                "score": score,
                "answer_space_mm": answer_space,
                "options": options[:8],
            }
        )
    return cleaned


def _print_questions(document: PrintDocument) -> list[dict[str, Any]]:
    try:
        data = json.loads(document.questions_json or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    result: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        result.append(
            {
                "number": str(item.get("number") or ""),
                "question_type": str(item.get("question_type") or "solution"),
                "prompt": str(item.get("prompt") or ""),
                "score": float(item.get("score") or 0),
                "answer_space_mm": int(item.get("answer_space_mm") or 0),
                "options": [str(option) for option in item.get("options") or []],
            }
        )
    return result


def _print_document_dict(document: PrintDocument) -> dict[str, Any]:
    questions = _print_questions(document)
    return {
        "id": document.id,
        "title": document.title,
        "doc_type": document.doc_type,
        "subject_name": document.subject_name,
        "class_name": document.class_name,
        "exam_date": document.exam_date,
        "duration_minutes": document.duration_minutes,
        "orientation": document.orientation,
        "margin_mm": document.margin_mm,
        "header_text": document.header_text,
        "footer_text": document.footer_text,
        "show_answer_card": document.show_answer_card,
        "answer_card_content": document.answer_card_content,
        "show_answer_page": document.show_answer_page,
        "answer_content": document.answer_content,
        "questions": questions,
        "question_count": len(questions),
        "total_score": round(sum(item["score"] for item in questions), 1),
        "created_at": document.created_at,
        "updated_at": document.updated_at,
    }


def list_print_documents(
    db: Session,
    *,
    user: User,
    doc_type: str | None = None,
) -> list[dict[str, Any]]:
    query = select(PrintDocument).where(PrintDocument.owner_id == user.id)
    if doc_type:
        if doc_type not in PRINT_DOC_TYPES:
            raise TeachingError("打印文档类型不正确", 400)
        query = query.where(PrintDocument.doc_type == doc_type)
    items = db.scalars(
        query.order_by(PrintDocument.updated_at.desc(), PrintDocument.created_at.desc())
    ).all()
    return [_print_document_dict(item) for item in items]


def create_print_document(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写试卷或作业标题", 400)
    doc_type = payload.get("doc_type", "exam")
    if doc_type not in PRINT_DOC_TYPES:
        raise TeachingError("打印文档类型不正确", 400)
    orientation = payload.get("orientation", "portrait")
    if orientation not in ORIENTATIONS:
        raise TeachingError("纸张方向必须是 portrait 或 landscape", 400)
    margin = int(payload.get("margin_mm") or 15)
    if margin < 10 or margin > 25:
        raise TeachingError("页边距需在 10—25mm 之间", 400)
    questions = _normalize_print_questions(payload.get("questions") or [])
    document = PrintDocument(
        owner_id=user.id,
        title=title,
        doc_type=doc_type,
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        class_name=_clean_text(payload.get("class_name"), max_len=80),
        exam_date=payload.get("exam_date"),
        duration_minutes=payload.get("duration_minutes"),
        orientation=orientation,
        margin_mm=margin,
        header_text=_clean_text(payload.get("header_text"), max_len=240),
        footer_text=_clean_text(payload.get("footer_text"), max_len=240),
        show_answer_card=bool(payload.get("show_answer_card", True)),
        answer_card_content=_clean_text(payload.get("answer_card_content")),
        show_answer_page=bool(payload.get("show_answer_page", True)),
        answer_content=_clean_text(payload.get("answer_content")),
        questions_json=json.dumps(questions, ensure_ascii=False),
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return _print_document_dict(document)


def update_print_document(
    db: Session,
    *,
    user: User,
    document_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    document = _print_or_404(db, user, document_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("标题不能为空", 400)
        document.title = title
    if "doc_type" in payload and payload["doc_type"] is not None:
        if payload["doc_type"] not in PRINT_DOC_TYPES:
            raise TeachingError("打印文档类型不正确", 400)
        document.doc_type = payload["doc_type"]
    if "subject_name" in payload and payload["subject_name"] is not None:
        document.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "class_name" in payload and payload["class_name"] is not None:
        document.class_name = _clean_text(payload["class_name"], max_len=80)
    if "exam_date" in payload:
        document.exam_date = payload["exam_date"]
    if "duration_minutes" in payload:
        document.duration_minutes = payload["duration_minutes"]
    if "orientation" in payload and payload["orientation"] is not None:
        if payload["orientation"] not in ORIENTATIONS:
            raise TeachingError("纸张方向必须是 portrait 或 landscape", 400)
        document.orientation = payload["orientation"]
    if "margin_mm" in payload and payload["margin_mm"] is not None:
        margin = int(payload["margin_mm"])
        if margin < 10 or margin > 25:
            raise TeachingError("页边距需在 10—25mm 之间", 400)
        document.margin_mm = margin
    if "header_text" in payload and payload["header_text"] is not None:
        document.header_text = _clean_text(payload["header_text"], max_len=240)
    if "footer_text" in payload and payload["footer_text"] is not None:
        document.footer_text = _clean_text(payload["footer_text"], max_len=240)
    if "show_answer_card" in payload and payload["show_answer_card"] is not None:
        document.show_answer_card = bool(payload["show_answer_card"])
    if "answer_card_content" in payload and payload["answer_card_content"] is not None:
        document.answer_card_content = _clean_text(payload["answer_card_content"])
    if "show_answer_page" in payload and payload["show_answer_page"] is not None:
        document.show_answer_page = bool(payload["show_answer_page"])
    if "answer_content" in payload and payload["answer_content"] is not None:
        document.answer_content = _clean_text(payload["answer_content"])
    if "questions" in payload and payload["questions"] is not None:
        questions = _normalize_print_questions(payload["questions"])
        document.questions_json = json.dumps(questions, ensure_ascii=False)
    document.updated_at = utcnow()
    db.commit()
    db.refresh(document)
    return _print_document_dict(document)


# ---------------------------------------------------------------------------
# 调代课
# ---------------------------------------------------------------------------


def _adjustment_dict(item: TeachingAdjustment) -> dict[str, Any]:
    return {
        "id": item.id,
        "base_slot_id": item.base_slot_id,
        "change_date": item.change_date,
        "change_type": item.change_type,
        "change_type_label": ADJUSTMENT_TYPES.get(item.change_type, item.change_type),
        "class_id": item.class_id,
        "class_name": item.class_name,
        "subject_name": item.subject_name,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "room": item.room,
        "original_text": item.original_text,
        "after_text": item.after_text,
        "reason": item.reason,
        "confirmed_at": item.confirmed_at,
        "created_at": item.created_at,
    }


def list_adjustments(
    db: Session,
    *,
    user: User,
    change_date: date | None = None,
) -> list[dict[str, Any]]:
    query = select(TeachingAdjustment).where(TeachingAdjustment.owner_id == user.id)
    if change_date:
        query = query.where(TeachingAdjustment.change_date == change_date)
    items = db.scalars(
        query.order_by(
            TeachingAdjustment.confirmed_at.is_(None),
            TeachingAdjustment.change_date.desc(),
            TeachingAdjustment.created_at.desc(),
        )
    ).all()
    return [_adjustment_dict(item) for item in items]


def _slot_summary(slot: TimetableSlot, school_class: SchoolClass | None) -> str:
    class_name = school_class.name if school_class else "未知班级"
    return (
        f"{class_name} {slot.subject_name} "
        f"{slot.start_time}—{slot.end_time}"
        + (f" · {slot.room}" if slot.room else "")
    )


def create_adjustment(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if not payload.get("confirmed"):
        raise TeachingError("请先勾选“已人工确认”，再保存调代课记录", 400)
    change_type = payload.get("change_type")
    if change_type not in ADJUSTMENT_TYPES:
        raise TeachingError("调代课类型不正确", 400)
    change_date = payload.get("change_date")
    if change_date is None:
        raise TeachingError("请选择调代课日期", 400)

    base_slot: TimetableSlot | None = None
    base_class: SchoolClass | None = None
    original_text = ""
    if payload.get("base_slot_id"):
        base_slot = db.get(TimetableSlot, payload["base_slot_id"])
        if base_slot is None:
            raise TeachingError("原课表课程不存在", 404)
        if base_slot.owner_user_id != user.id:
            raise TeachingError("只能针对自己课表中的课程记录调代课", 409)
        base_class = db.get(SchoolClass, base_slot.class_id)
        original_text = f"原安排：{_slot_summary(base_slot, base_class)}"

    if change_type == "cancel" and base_slot is None:
        raise TeachingError("停课记录请先选择原课表课程", 400)
    if change_type in {"extra", "substitute"} and base_slot is None:
        if not payload.get("class_id") and not _clean_text(payload.get("class_name")):
            raise TeachingError("请选择班级或填写班级名称", 400)

    school_class = _class_or_404(db, payload.get("class_id")) if payload.get("class_id") else None
    class_name = school_class.name if school_class else _clean_text(payload.get("class_name"), max_len=80)
    if not class_name and base_class is not None:
        class_name = base_class.name
    if not class_name:
        # 允许按名称匹配已有班级
        candidate = _clean_text(payload.get("class_name"), max_len=80)
        if candidate:
            found = db.scalars(select(SchoolClass).where(SchoolClass.name == candidate)).first()
            if found is not None:
                school_class = found
                class_name = found.name
    if not class_name:
        raise TeachingError("请填写班级", 400)

    subject_name = _clean_text(payload.get("subject_name"), max_len=80)
    if not subject_name and base_slot is not None:
        subject_name = base_slot.subject_name
    if not subject_name:
        raise TeachingError("请填写学科", 400)

    start_time = _clean_text(payload.get("start_time"))
    end_time = _clean_text(payload.get("end_time"))
    if change_type == "cancel":
        if base_slot is not None:
            start_time = start_time or base_slot.start_time
            end_time = end_time or base_slot.end_time
        else:
            raise TeachingError("停课记录缺少原课程时间", 400)
    else:
        if not start_time and base_slot is not None:
            start_time = base_slot.start_time
        if not end_time and base_slot is not None:
            end_time = base_slot.end_time
    start_time = _validate_hhmm(start_time, "开始时间")
    end_time = _validate_hhmm(end_time, "结束时间")
    if change_type != "cancel" and parse_hhmm(start_time) >= parse_hhmm(end_time):
        raise TeachingError("结束时间必须晚于开始时间", 400)

    room = _clean_optional(payload.get("room"), max_len=160)
    if room is None and base_slot is not None and change_type != "cancel":
        room = base_slot.room
    reason = _clean_text(payload.get("reason"), max_len=240)

    if base_slot is not None:
        duplicate = db.scalars(
            select(TeachingAdjustment).where(
                TeachingAdjustment.owner_id == user.id,
                TeachingAdjustment.base_slot_id == base_slot.id,
                TeachingAdjustment.change_date == change_date,
            )
        ).first()
        if duplicate is not None:
            raise TeachingError("该课程在这一天已有调代课记录，请先核对", 409)

    if change_type == "cancel":
        after_text = "停课" + (f"（{reason}）" if reason else "")
    else:
        after_text = (
            f"调整后：{class_name} {subject_name} {start_time}—{end_time}"
            + (f" · {room}" if room else "")
            + f"（{ADJUSTMENT_TYPES[change_type]}）"
        )
    if not original_text:
        original_text = "临时安排（无原课表记录）"

    item = TeachingAdjustment(
        owner_id=user.id,
        base_slot_id=base_slot.id if base_slot else None,
        class_id=school_class.id if school_class else None,
        change_date=change_date,
        change_type=change_type,
        class_name=class_name,
        subject_name=subject_name,
        start_time=start_time,
        end_time=end_time,
        room=room,
        original_text=original_text,
        after_text=after_text,
        reason=reason,
        confirmed_at=utcnow(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _adjustment_dict(item)
