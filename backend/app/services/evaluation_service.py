"""S9 教学评价服务：知识点树管理、别名映射与错题四维分析。"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import (
    AssessmentPaper,
    AssessmentQuestion,
    Exam,
    GradingItem,
    GradingRecord,
    KnowledgePoint,
    KnowledgePointAlias,
    SchoolClass,
    User,
)
from app.services.analysis_engine import (
    AttemptFact,
    KnowledgeNode,
    normalize_knowledge_label,
    summarize_attempts,
)
from app.services.errors import TeachingError
from app.services.grading_engine import GradingError, normalize_question_type

FORMAL_RECORD_STATUSES = ("reviewed", "confirmed")
PAPER_TYPES = {"exam", "homework", "practice"}


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    if max_len is not None:
        return text[:max_len]
    return text


def _clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = _clean_text(value, max_len=max_len)
    return text or None


def _clean_aliases(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_text(value, max_len=120)
        key = normalize_knowledge_label(text)
        if key and key not in seen:
            seen.add(key)
            result.append(text)
    return result


def _json_strings(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [_clean_text(item) for item in data if _clean_text(item)]


def _knowledge_point_or_404(
    db: Session,
    user: User,
    knowledge_point_id: str,
) -> KnowledgePoint:
    point = db.get(KnowledgePoint, knowledge_point_id)
    if point is None or point.owner_id != user.id:
        raise TeachingError("知识点不存在", 404)
    return point


def _aliases_by_point(
    db: Session,
    owner_id: str,
    point_ids: list[str] | None = None,
) -> dict[str, list[str]]:
    if point_ids is not None and not point_ids:
        return {}
    query = select(KnowledgePointAlias).where(KnowledgePointAlias.owner_id == owner_id)
    if point_ids is not None:
        query = query.where(KnowledgePointAlias.knowledge_point_id.in_(point_ids))
    rows = db.scalars(
        query.order_by(KnowledgePointAlias.created_at, KnowledgePointAlias.alias)
    ).all()
    result: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        result[row.knowledge_point_id].append(row.alias)
    return result


def _knowledge_point_dict(point: KnowledgePoint, aliases: list[str]) -> dict[str, Any]:
    return {
        "id": point.id,
        "name": point.name,
        "subject_name": point.subject_name,
        "parent_id": point.parent_id,
        "description": point.description,
        "sort_order": point.sort_order,
        "aliases": aliases,
        "created_at": point.created_at,
        "updated_at": point.updated_at,
    }


def _validate_parent(
    db: Session,
    user: User,
    *,
    parent_id: str | None,
    subject_name: str,
    current_id: str | None = None,
) -> KnowledgePoint | None:
    if not parent_id:
        return None
    parent = db.get(KnowledgePoint, parent_id)
    if parent is None or parent.owner_id != user.id:
        raise TeachingError("父级知识点不存在", 404)
    if parent.subject_name != subject_name:
        raise TeachingError("知识点父子节点需属于同一学科", 400)
    if current_id:
        cursor: KnowledgePoint | None = parent
        seen: set[str] = set()
        while cursor is not None:
            if cursor.id == current_id:
                raise TeachingError("不能把当前知识点或其下级节点设为父节点", 400)
            if cursor.id in seen:
                break
            seen.add(cursor.id)
            cursor = (
                db.get(KnowledgePoint, cursor.parent_id)
                if cursor.parent_id
                else None
            )
    return parent


def _validate_identity(
    db: Session,
    user: User,
    *,
    subject_name: str,
    name: str,
    aliases: list[str],
    exclude_id: str | None = None,
) -> list[str]:
    name_key = normalize_knowledge_label(name)
    if not name_key:
        raise TeachingError("知识点名称不能为空", 400)

    points = db.scalars(
        select(KnowledgePoint).where(
            KnowledgePoint.owner_id == user.id,
            KnowledgePoint.subject_name == subject_name,
        )
    ).all()
    other_names: set[str] = set()
    for point in points:
        if point.id == exclude_id:
            continue
        other_names.add(normalize_knowledge_label(point.name))
    if name_key in other_names:
        raise TeachingError(f"知识点“{name}”已存在", 400)

    alias_rows = db.scalars(
        select(KnowledgePointAlias).where(
            KnowledgePointAlias.owner_id == user.id,
            KnowledgePointAlias.subject_name == subject_name,
        )
    ).all()
    other_alias_keys = {
        row.alias_key
        for row in alias_rows
        if row.knowledge_point_id != exclude_id
    }
    if name_key in other_alias_keys:
        raise TeachingError(f"知识点名称“{name}”已被其他知识点用作别名", 400)

    cleaned = _clean_aliases(aliases)
    for alias in cleaned:
        key = normalize_knowledge_label(alias)
        if not key or key == name_key:
            continue
        if key in other_names or key in other_alias_keys:
            raise TeachingError(f"知识点别名“{alias}”已存在", 400)
    return cleaned


def _replace_aliases(
    db: Session,
    user: User,
    point: KnowledgePoint,
    aliases: list[str],
) -> list[str]:
    existing = db.scalars(
        select(KnowledgePointAlias).where(
            KnowledgePointAlias.owner_id == user.id,
            KnowledgePointAlias.knowledge_point_id == point.id,
        )
    ).all()
    for row in existing:
        db.delete(row)
    db.flush()

    name_key = normalize_knowledge_label(point.name)
    cleaned: list[str] = []
    seen: set[str] = set()
    for alias in _clean_aliases(aliases):
        key = normalize_knowledge_label(alias)
        if not key or key == name_key or key in seen:
            continue
        seen.add(key)
        cleaned.append(alias)
        db.add(
            KnowledgePointAlias(
                owner_id=user.id,
                knowledge_point_id=point.id,
                subject_name=point.subject_name,
                alias=alias,
                alias_key=key,
            )
        )
    return cleaned


def list_knowledge_tree(
    db: Session,
    *,
    user: User,
    subject_name: str | None = None,
) -> list[dict[str, Any]]:
    query = select(KnowledgePoint).where(KnowledgePoint.owner_id == user.id)
    if subject_name:
        query = query.where(KnowledgePoint.subject_name == subject_name)
    points = list(
        db.scalars(
            query.order_by(
                KnowledgePoint.sort_order,
                KnowledgePoint.name,
                KnowledgePoint.id,
            )
        ).all()
    )
    aliases = _aliases_by_point(db, user.id, [point.id for point in points])
    nodes: dict[str, dict[str, Any]] = {}
    for point in points:
        node = _knowledge_point_dict(point, aliases.get(point.id, []))
        node["children"] = []
        nodes[point.id] = node

    roots: list[dict[str, Any]] = []
    for point in points:
        node = nodes[point.id]
        parent = nodes.get(point.parent_id) if point.parent_id else None
        if parent is not None:
            parent["children"].append(node)
        else:
            roots.append(node)
    return roots


def create_knowledge_point(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    name = _clean_text(payload.get("name"), max_len=120)
    if not name:
        raise TeachingError("请填写知识点名称", 400)
    subject_name = _clean_text(payload.get("subject_name") or "数学", max_len=80)
    parent = _validate_parent(
        db,
        user,
        parent_id=payload.get("parent_id"),
        subject_name=subject_name,
    )
    aliases = _validate_identity(
        db,
        user,
        subject_name=subject_name,
        name=name,
        aliases=_clean_aliases(payload.get("aliases") or []),
    )
    point = KnowledgePoint(
        owner_id=user.id,
        parent_id=parent.id if parent is not None else None,
        subject_name=subject_name,
        name=name,
        description=_clean_text(payload.get("description")),
        sort_order=int(payload.get("sort_order") or 0),
    )
    db.add(point)
    db.flush()
    stored_aliases = _replace_aliases(db, user, point, aliases)
    db.commit()
    db.refresh(point)
    return _knowledge_point_dict(point, stored_aliases)


def update_knowledge_point(
    db: Session,
    *,
    user: User,
    knowledge_point_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    point = _knowledge_point_or_404(db, user, knowledge_point_id)
    previous_subject = point.subject_name
    name = point.name
    if "name" in payload and payload["name"] is not None:
        name = _clean_text(payload["name"], max_len=120)
        if not name:
            raise TeachingError("知识点名称不能为空", 400)
    subject_name = point.subject_name
    if "subject_name" in payload and payload["subject_name"] is not None:
        subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"

    if subject_name != previous_subject:
        child_count = int(
            db.scalar(
                select(func.count(KnowledgePoint.id)).where(
                    KnowledgePoint.owner_id == user.id,
                    KnowledgePoint.parent_id == point.id,
                )
            )
            or 0
        )
        if child_count:
            raise TeachingError("该知识点存在子节点，不能直接修改学科", 400)

    parent_id = payload.get("parent_id", point.parent_id)
    parent = _validate_parent(
        db,
        user,
        parent_id=parent_id,
        subject_name=subject_name,
        current_id=point.id,
    )

    existing_alias_rows = db.scalars(
        select(KnowledgePointAlias).where(
            KnowledgePointAlias.owner_id == user.id,
            KnowledgePointAlias.knowledge_point_id == point.id,
        )
    ).all()
    if "aliases" in payload and payload["aliases"] is not None:
        aliases = _clean_aliases(payload["aliases"])
    else:
        aliases = [row.alias for row in existing_alias_rows]
    aliases = _validate_identity(
        db,
        user,
        subject_name=subject_name,
        name=name,
        aliases=aliases,
        exclude_id=point.id,
    )

    point.name = name
    point.subject_name = subject_name
    point.parent_id = parent.id if parent is not None else None
    if "description" in payload and payload["description"] is not None:
        point.description = _clean_text(payload["description"])
    if "sort_order" in payload and payload["sort_order"] is not None:
        point.sort_order = int(payload["sort_order"])
    point.updated_at = utcnow()
    db.flush()

    if "aliases" in payload and payload["aliases"] is not None:
        stored_aliases = _replace_aliases(db, user, point, aliases)
    else:
        if subject_name != previous_subject:
            for row in existing_alias_rows:
                row.subject_name = subject_name
        stored_aliases = [row.alias for row in existing_alias_rows]
    db.commit()
    db.refresh(point)
    return _knowledge_point_dict(point, stored_aliases)


def build_evaluation_analysis(
    db: Session,
    *,
    user: User,
    paper_id: str | None = None,
    class_id: str | None = None,
    exam_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    question_type: str | None = None,
    paper_type: str | None = None,
    subject_name: str | None = None,
) -> dict[str, Any]:
    if date_from and date_to and date_from > date_to:
        raise TeachingError("开始日期不能晚于结束日期", 400)
    if paper_type:
        paper_type = _clean_text(paper_type)
        if paper_type not in PAPER_TYPES:
            raise TeachingError("试卷类型不正确", 400)
    canonical_type: str | None = None
    if question_type:
        try:
            canonical_type = normalize_question_type(question_type)
        except GradingError as exc:
            raise TeachingError(str(exc), 400) from exc
    subject_name = _clean_optional(subject_name, max_len=80)

    if paper_id:
        paper = db.get(AssessmentPaper, paper_id)
        if paper is None or paper.owner_id != user.id:
            raise TeachingError("试卷不存在", 404)
    if exam_id:
        exam = db.get(Exam, exam_id)
        if exam is None or exam.owner_id != user.id:
            raise TeachingError("考试记录不存在", 404)

    class_column = func.coalesce(GradingRecord.class_id, AssessmentPaper.class_id)
    stmt = (
        select(
            GradingItem,
            GradingRecord,
            AssessmentPaper,
            AssessmentQuestion,
            Exam,
            SchoolClass,
        )
        .join(GradingRecord, GradingRecord.id == GradingItem.record_id)
        .join(AssessmentPaper, AssessmentPaper.id == GradingRecord.paper_id)
        .join(AssessmentQuestion, AssessmentQuestion.id == GradingItem.question_id)
        .outerjoin(Exam, Exam.id == AssessmentPaper.exam_id)
        .outerjoin(SchoolClass, SchoolClass.id == class_column)
        .where(
            GradingItem.owner_id == user.id,
            GradingRecord.owner_id == user.id,
            AssessmentPaper.owner_id == user.id,
            GradingRecord.status.in_(FORMAL_RECORD_STATUSES),
            GradingItem.needs_grading.is_(False),
        )
    )
    if paper_id:
        stmt = stmt.where(AssessmentPaper.id == paper_id)
    if class_id:
        stmt = stmt.where(class_column == class_id)
    if exam_id:
        stmt = stmt.where(AssessmentPaper.exam_id == exam_id)
    if date_from:
        stmt = stmt.where(AssessmentPaper.paper_date >= date_from)
    if date_to:
        stmt = stmt.where(AssessmentPaper.paper_date <= date_to)
    if canonical_type:
        stmt = stmt.where(AssessmentQuestion.question_type == canonical_type)
    if paper_type:
        stmt = stmt.where(AssessmentPaper.paper_type == paper_type)
    if subject_name:
        stmt = stmt.where(AssessmentPaper.subject_name == subject_name)

    rows = db.execute(
        stmt.order_by(
            AssessmentPaper.paper_date,
            GradingRecord.id,
            AssessmentQuestion.sequence,
            GradingItem.id,
        )
    ).all()
    facts: list[AttemptFact] = []
    for item, record, paper, question, linked_exam, school_class in rows:
        facts.append(
            AttemptFact(
                paper_id=paper.id,
                paper_title=paper.title,
                paper_type=paper.paper_type,
                subject_name=paper.subject_name,
                paper_date=paper.paper_date,
                exam_id=paper.exam_id,
                exam_name=linked_exam.name if linked_exam is not None else None,
                class_id=record.class_id or paper.class_id,
                class_name=school_class.name if school_class is not None else None,
                record_id=record.id,
                student_id=record.student_id,
                student_no=record.student_no,
                student_name=record.student_name,
                question_id=question.id,
                question_no=question.question_no,
                question_type=question.question_type,
                prompt=question.prompt,
                full_score=item.full_score,
                score=item.score,
                is_wrong=item.is_wrong,
                is_blank=item.is_blank,
                is_full_mark=item.is_full_mark,
                student_answer=item.student_answer,
                normalized_answer=item.normalized_answer,
                knowledge_points=tuple(_json_strings(question.knowledge_points_json)),
            )
        )

    kp_stmt = select(KnowledgePoint).where(KnowledgePoint.owner_id == user.id)
    if subject_name:
        kp_stmt = kp_stmt.where(KnowledgePoint.subject_name == subject_name)
    points = list(db.scalars(kp_stmt).all())
    aliases = _aliases_by_point(db, user.id, [point.id for point in points])
    nodes = [
        KnowledgeNode(
            id=point.id,
            name=point.name,
            parent_id=point.parent_id,
            aliases=tuple(aliases.get(point.id, [])),
            subject_name=point.subject_name,
            sort_order=point.sort_order,
        )
        for point in points
    ]
    return summarize_attempts(facts, nodes)
