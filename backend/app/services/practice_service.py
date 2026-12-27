"""S9-6 题库与练习篮服务：同类题组题、变式题与 A4 打印衔接。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.time import local_now, utcnow
from app.models import (
    AssessmentPaper,
    AssessmentQuestion,
    Exam,
    GradingItem,
    GradingRecord,
    KnowledgePoint,
    KnowledgePointAlias,
    PracticeBasketItem,
    QuestionBankItem,
    User,
)
from app.services import teaching_service
from app.services.analysis_engine import (
    QUESTION_TYPE_LABELS,
    KnowledgeNode,
    normalize_knowledge_label,
)
from app.services.errors import TeachingError
from app.services.grading_engine import GradingError, normalize_question_type
from app.services.practice_engine import (
    DIFFICULTY_LABELS,
    PracticeQuestionSnapshot,
    SimilarQuestionCandidate,
    rank_similar_candidates,
)

FORMAL_RECORD_STATUSES = ("reviewed", "confirmed")
DIFFICULTIES = {"easy", "medium", "hard"}
BANK_SOURCES = {"manual", "exam", "wrong", "variant", "import"}
BANK_SOURCE_LABELS = {
    "manual": "手动录入",
    "exam": "试卷导入",
    "wrong": "错题派生",
    "variant": "变式题",
    "import": "导入题库",
}
BASKET_SOURCE_LABELS = {
    "original": "原题重做",
    "similar": "同类题",
    "variant": "变式题",
    "bank": "题库题",
}
PRINT_QUESTION_TYPES = {
    "choice": "choice",
    "multi": "choice",
    "judge": "choice",
    "blank": "fill",
    "fill": "fill",
    "solution": "solution",
}


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _clean_list(values: Any, *, max_items: int = 20, max_len: int = 200) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_text(value, max_len=max_len)
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            result.append(text)
    return result[:max_items]


def _json_strings(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [_clean_text(item) for item in data if _clean_text(item)]


def _json_values(values: list[str]) -> str:
    return json.dumps(values, ensure_ascii=False)


def _normalize_type(value: Any) -> str:
    try:
        return normalize_question_type(str(value or ""))
    except GradingError as exc:
        raise TeachingError(str(exc), 400) from exc


def _normalize_difficulty(value: Any, *, default: str = "medium") -> str:
    text = _clean_text(value) or default
    if text not in DIFFICULTIES:
        raise TeachingError("题目难度不正确", 400)
    return text


def _question_type_label(value: str) -> str:
    return QUESTION_TYPE_LABELS.get(value, value)


def _difficulty_label(value: str) -> str:
    return DIFFICULTY_LABELS.get(value, value)


def _bank_or_404(db: Session, user: User, item_id: str) -> QuestionBankItem:
    item = db.get(QuestionBankItem, item_id)
    if item is None or item.owner_id != user.id:
        raise TeachingError("题库题目不存在", 404)
    return item


def _basket_item_or_404(
    db: Session,
    user: User,
    item_id: str,
) -> PracticeBasketItem:
    item = db.get(PracticeBasketItem, item_id)
    if item is None or item.owner_id != user.id:
        raise TeachingError("练习篮题目不存在", 404)
    return item


def _question_or_404(
    db: Session,
    user: User,
    question_id: str,
) -> tuple[AssessmentQuestion, AssessmentPaper]:
    question = db.get(AssessmentQuestion, question_id)
    if question is None or question.owner_id != user.id:
        raise TeachingError("题目不存在", 404)
    paper = db.get(AssessmentPaper, question.paper_id)
    if paper is None or paper.owner_id != user.id:
        raise TeachingError("试卷不存在", 404)
    return question, paper


def _bank_item_dict(item: QuestionBankItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "subject_name": item.subject_name,
        "question_type": item.question_type,
        "question_type_label": _question_type_label(item.question_type),
        "prompt": item.prompt,
        "options": _json_strings(item.options_json),
        "answer": item.answer,
        "explanation": item.explanation,
        "knowledge_points": _json_strings(item.knowledge_points_json),
        "difficulty": item.difficulty,
        "difficulty_label": _difficulty_label(item.difficulty),
        "score": float(item.score or 0),
        "source": item.source,
        "source_question_id": item.source_question_id,
        "tags": _json_strings(item.tags_json),
        "usage_count": int(item.usage_count or 0),
        "last_used_at": item.last_used_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _basket_item_dict(item: PracticeBasketItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "position": int(item.position or 0),
        "source_type": item.source_type,
        "source_type_label": BASKET_SOURCE_LABELS.get(
            item.source_type,
            item.source_type,
        ),
        "source_question_id": item.source_question_id,
        "bank_item_id": item.bank_item_id,
        "subject_name": item.subject_name,
        "question_type": item.question_type,
        "question_type_label": _question_type_label(item.question_type),
        "prompt": item.prompt,
        "options": _json_strings(item.options_json),
        "answer": item.answer,
        "explanation": item.explanation,
        "knowledge_points": _json_strings(item.knowledge_points_json),
        "difficulty": item.difficulty,
        "difficulty_label": _difficulty_label(item.difficulty),
        "score": float(item.score or 0),
        "source_label": item.source_label,
        "match_reason": item.match_reason,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _basket_items(db: Session, user: User) -> list[PracticeBasketItem]:
    return list(
        db.scalars(
            select(PracticeBasketItem)
            .where(PracticeBasketItem.owner_id == user.id)
            .order_by(
                PracticeBasketItem.position,
                PracticeBasketItem.created_at,
                PracticeBasketItem.id,
            )
        ).all()
    )


def _renumber_basket(db: Session, user: User) -> list[PracticeBasketItem]:
    items = _basket_items(db, user)
    for index, item in enumerate(items):
        item.position = index
    return items


def _basket_dict(db: Session, user: User) -> dict[str, Any]:
    items = _basket_items(db, user)
    payload = [_basket_item_dict(item) for item in items]
    return {
        "items": payload,
        "count": len(payload),
        "total_score": round(sum(item["score"] for item in payload), 1),
    }


def _knowledge_nodes(
    db: Session,
    user: User,
    subject_name: str,
) -> list[KnowledgeNode]:
    points = list(
        db.scalars(
            select(KnowledgePoint)
            .where(
                KnowledgePoint.owner_id == user.id,
                KnowledgePoint.subject_name == subject_name,
            )
            .order_by(KnowledgePoint.sort_order, KnowledgePoint.name, KnowledgePoint.id)
        ).all()
    )
    point_ids = [point.id for point in points]
    aliases: dict[str, list[str]] = {}
    if point_ids:
        rows = db.scalars(
            select(KnowledgePointAlias)
            .where(
                KnowledgePointAlias.owner_id == user.id,
                KnowledgePointAlias.knowledge_point_id.in_(point_ids),
            )
            .order_by(KnowledgePointAlias.alias)
        ).all()
        for row in rows:
            aliases.setdefault(row.knowledge_point_id, []).append(row.alias)
    return [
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


def _bank_config(
    payload: dict[str, Any],
    existing: QuestionBankItem | None = None,
) -> dict[str, Any]:
    def pick(key: str, default: Any) -> Any:
        if key in payload:
            return payload[key]
        if existing is not None:
            return getattr(existing, key)
        return default

    prompt = _clean_text(pick("prompt", ""))
    if not prompt:
        raise TeachingError("请填写题干", 400)

    question_type = _normalize_type(pick("question_type", "solution"))
    options = _clean_list(
        payload.get("options")
        if "options" in payload
        else (
            _json_strings(existing.options_json)
            if existing is not None
            else []
        ),
        max_items=10,
        max_len=200,
    )
    knowledge_points = _clean_list(
        payload.get("knowledge_points")
        if "knowledge_points" in payload
        else (
            _json_strings(existing.knowledge_points_json)
            if existing is not None
            else []
        ),
        max_items=20,
        max_len=80,
    )
    tags = _clean_list(
        payload.get("tags")
        if "tags" in payload
        else (
            _json_strings(existing.tags_json)
            if existing is not None
            else []
        ),
        max_items=20,
        max_len=40,
    )
    source = _clean_text(pick("source", "manual"), max_len=24) or "manual"
    if source not in BANK_SOURCES:
        source = "manual"
    return {
        "subject_name": _clean_text(pick("subject_name", "数学"), max_len=80) or "数学",
        "question_type": question_type,
        "prompt": prompt,
        "options": options,
        "answer": _clean_text(pick("answer", "")),
        "explanation": _clean_text(pick("explanation", "")),
        "knowledge_points": knowledge_points,
        "difficulty": _normalize_difficulty(pick("difficulty", "medium")),
        "score": round(float(pick("score", 5.0) or 0), 2),
        "source": source,
        "tags": tags,
    }


def list_bank_items(
    db: Session,
    *,
    user: User,
    subject_name: str | None = None,
    question_type: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    query = select(QuestionBankItem).where(QuestionBankItem.owner_id == user.id)
    if subject_name:
        query = query.where(QuestionBankItem.subject_name == _clean_text(subject_name))
    if question_type:
        query = query.where(QuestionBankItem.question_type == _normalize_type(question_type))
    if keyword:
        pattern = f"%{_clean_text(keyword)}%"
        query = query.where(
            or_(
                QuestionBankItem.prompt.ilike(pattern),
                QuestionBankItem.answer.ilike(pattern),
                QuestionBankItem.explanation.ilike(pattern),
                QuestionBankItem.knowledge_points_json.ilike(pattern),
            )
        )
    items = db.scalars(
        query.order_by(QuestionBankItem.updated_at.desc(), QuestionBankItem.id)
    ).all()
    return [_bank_item_dict(item) for item in items]


def create_bank_item(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    config = _bank_config(payload)
    source_question_id = _clean_text(payload.get("source_question_id")) or None
    if source_question_id:
        question = db.get(AssessmentQuestion, source_question_id)
        if question is None or question.owner_id != user.id:
            raise TeachingError("来源题目不存在", 404)
        duplicate = db.scalars(
            select(QuestionBankItem.id).where(
                QuestionBankItem.owner_id == user.id,
                QuestionBankItem.source_question_id == source_question_id,
            )
        ).first()
        if duplicate:
            raise TeachingError("该题已在题库中", 400)

    item = QuestionBankItem(
        owner_id=user.id,
        source_question_id=source_question_id,
        options_json=_json_values(config["options"]),
        knowledge_points_json=_json_values(config["knowledge_points"]),
        tags_json=_json_values(config["tags"]),
        **{
            key: config[key]
            for key in (
                "subject_name",
                "question_type",
                "prompt",
                "answer",
                "explanation",
                "difficulty",
                "score",
                "source",
            )
        },
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _bank_item_dict(item)


def update_bank_item(
    db: Session,
    *,
    user: User,
    item_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _bank_or_404(db, user, item_id)
    config = _bank_config(payload, existing=item)
    item.subject_name = config["subject_name"]
    item.question_type = config["question_type"]
    item.prompt = config["prompt"]
    item.options_json = _json_values(config["options"])
    item.answer = config["answer"]
    item.explanation = config["explanation"]
    item.knowledge_points_json = _json_values(config["knowledge_points"])
    item.difficulty = config["difficulty"]
    item.score = config["score"]
    item.source = config["source"]
    item.tags_json = _json_values(config["tags"])
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _bank_item_dict(item)


def delete_bank_item(db: Session, *, user: User, item_id: str) -> None:
    item = _bank_or_404(db, user, item_id)
    basket_refs = db.scalars(
        select(PracticeBasketItem).where(
            PracticeBasketItem.owner_id == user.id,
            PracticeBasketItem.bank_item_id == item.id,
        )
    ).all()
    for ref in basket_refs:
        ref.bank_item_id = None
    db.delete(item)
    db.commit()


def import_exam_questions(
    db: Session,
    *,
    user: User,
    exam_id: str,
) -> dict[str, Any]:
    exam = db.get(Exam, exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("考试记录不存在", 404)

    papers = list(
        db.scalars(
            select(AssessmentPaper)
            .where(
                AssessmentPaper.owner_id == user.id,
                AssessmentPaper.exam_id == exam.id,
            )
            .order_by(AssessmentPaper.created_at, AssessmentPaper.id)
        ).all()
    )
    added = 0
    skipped = 0
    for paper in papers:
        questions = list(
            db.scalars(
                select(AssessmentQuestion)
                .where(AssessmentQuestion.paper_id == paper.id)
                .order_by(
                    AssessmentQuestion.sequence,
                    AssessmentQuestion.created_at,
                    AssessmentQuestion.id,
                )
            ).all()
        )
        for question in questions:
            prompt = _clean_text(question.prompt)
            if not prompt:
                skipped += 1
                continue
            existing = db.scalars(
                select(QuestionBankItem).where(
                    QuestionBankItem.owner_id == user.id,
                    or_(
                        QuestionBankItem.source_question_id == question.id,
                        QuestionBankItem.prompt == prompt,
                    ),
                )
            ).first()
            if existing is not None:
                skipped += 1
                continue
            db.add(
                QuestionBankItem(
                    owner_id=user.id,
                    subject_name=paper.subject_name,
                    question_type=question.question_type,
                    prompt=prompt,
                    options_json=json.dumps(
                        _json_strings(question.options_json),
                        ensure_ascii=False,
                    ),
                    answer=question.answer,
                    explanation=question.explanation,
                    knowledge_points_json=json.dumps(
                        _json_strings(question.knowledge_points_json),
                        ensure_ascii=False,
                    ),
                    difficulty=question.difficulty,
                    score=float(question.score or 0),
                    source="exam",
                    source_question_id=question.id,
                    tags_json="[]",
                    usage_count=0,
                )
            )
            added += 1
    db.commit()
    bank_count = int(
        db.scalar(
            select(func.count(QuestionBankItem.id)).where(
                QuestionBankItem.owner_id == user.id
            )
        )
        or 0
    )
    return {
        "exam_id": exam.id,
        "added_count": added,
        "skipped_count": skipped,
        "bank_count": bank_count,
        "message": (
            f"已导入 {added} 道题到题库，跳过 {skipped} 道已存在或不完整题目。"
            if papers
            else "当前考试还没有关联试卷，暂无可导入题目。"
        ),
    }


def get_basket(db: Session, *, user: User) -> dict[str, Any]:
    return _basket_dict(db, user)


def add_basket_item(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    items = _basket_items(db, user)
    bank_item_id = _clean_text(payload.get("bank_item_id")) or None
    if bank_item_id:
        bank = _bank_or_404(db, user, bank_item_id)
        duplicate = db.scalars(
            select(PracticeBasketItem.id).where(
                PracticeBasketItem.owner_id == user.id,
                PracticeBasketItem.bank_item_id == bank.id,
            )
        ).first()
        if duplicate:
            raise TeachingError("该题已在练习篮中", 400)
        source_type = "bank"
        source_label = (
            _clean_text(payload.get("source_label"), max_len=160)
            or BANK_SOURCE_LABELS.get(bank.source, "题库题")
        )
        item = PracticeBasketItem(
            owner_id=user.id,
            position=len(items),
            source_type=source_type,
            bank_item_id=bank.id,
            source_question_id=bank.source_question_id,
            subject_name=bank.subject_name,
            question_type=bank.question_type,
            prompt=bank.prompt,
            options_json=bank.options_json,
            answer=bank.answer,
            explanation=bank.explanation,
            knowledge_points_json=bank.knowledge_points_json,
            difficulty=bank.difficulty,
            score=float(bank.score or 0),
            source_label=source_label,
            match_reason="",
        )
    else:
        source_type = _clean_text(payload.get("source_type")) or "variant"
        if source_type not in {"bank", "variant"}:
            raise TeachingError("练习篮题目来源不正确", 400)
        prompt = _clean_text(payload.get("prompt"))
        if not prompt:
            raise TeachingError("请填写题目内容", 400)
        item = PracticeBasketItem(
            owner_id=user.id,
            position=len(items),
            source_type=source_type,
            bank_item_id=None,
            source_question_id=None,
            subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80)
            or "数学",
            question_type=_normalize_type(payload.get("question_type") or "solution"),
            prompt=prompt,
            options_json=_json_values(
                _clean_list(payload.get("options") or [], max_items=10, max_len=200)
            ),
            answer=_clean_text(payload.get("answer")),
            explanation=_clean_text(payload.get("explanation")),
            knowledge_points_json=_json_values(
                _clean_list(
                    payload.get("knowledge_points") or [],
                    max_items=20,
                    max_len=80,
                )
            ),
            difficulty=_normalize_difficulty(payload.get("difficulty") or "medium"),
            score=round(float(payload.get("score") if payload.get("score") is not None else 5), 2),
            source_label=_clean_text(payload.get("source_label"), max_len=160)
            or ("教师变式题" if source_type == "variant" else "自编题"),
            match_reason="",
        )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _basket_item_dict(item)


def update_basket_item(
    db: Session,
    *,
    user: User,
    item_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    item = _basket_item_or_404(db, user, item_id)
    if "position" in payload and payload["position"] is not None:
        items = _basket_items(db, user)
        current_index = next(
            (index for index, candidate in enumerate(items) if candidate.id == item.id),
            0,
        )
        target_index = max(0, min(int(payload["position"]), len(items) - 1))
        if target_index != current_index:
            moved = items.pop(current_index)
            items.insert(target_index, moved)
            for index, candidate in enumerate(items):
                candidate.position = index
                candidate.updated_at = utcnow()

    if "source_label" in payload and payload["source_label"] is not None:
        item.source_label = _clean_text(payload["source_label"], max_len=160)
    if "question_type" in payload and payload["question_type"] is not None:
        item.question_type = _normalize_type(payload["question_type"])
    if "prompt" in payload and payload["prompt"] is not None:
        prompt = _clean_text(payload["prompt"])
        if not prompt:
            raise TeachingError("题干不能为空", 400)
        item.prompt = prompt
    if "options" in payload and payload["options"] is not None:
        item.options_json = _json_values(
            _clean_list(payload["options"], max_items=10, max_len=200)
        )
    if "answer" in payload and payload["answer"] is not None:
        item.answer = _clean_text(payload["answer"])
    if "explanation" in payload and payload["explanation"] is not None:
        item.explanation = _clean_text(payload["explanation"])
    if "knowledge_points" in payload and payload["knowledge_points"] is not None:
        item.knowledge_points_json = _json_values(
            _clean_list(payload["knowledge_points"], max_items=20, max_len=80)
        )
    if "difficulty" in payload and payload["difficulty"] is not None:
        item.difficulty = _normalize_difficulty(payload["difficulty"])
    if "score" in payload and payload["score"] is not None:
        item.score = round(float(payload["score"]), 2)
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return _basket_item_dict(item)


def delete_basket_item(db: Session, *, user: User, item_id: str) -> None:
    item = _basket_item_or_404(db, user, item_id)
    db.delete(item)
    db.flush()
    _renumber_basket(db, user)
    db.commit()


def clear_basket(db: Session, *, user: User) -> None:
    items = _basket_items(db, user)
    for item in items:
        db.delete(item)
    db.commit()


def _has_wrong_attempt(
    db: Session,
    user: User,
    *,
    question_id: str,
    class_id: str | None,
    student_id: str | None,
) -> bool:
    query = (
        select(GradingItem.id)
        .join(GradingRecord, GradingRecord.id == GradingItem.record_id)
        .where(
            GradingItem.owner_id == user.id,
            GradingRecord.owner_id == user.id,
            GradingItem.question_id == question_id,
            GradingItem.is_wrong.is_(True),
            GradingItem.needs_grading.is_(False),
            GradingRecord.status.in_(FORMAL_RECORD_STATUSES),
        )
    )
    if class_id:
        query = query.where(GradingRecord.class_id == class_id)
    if student_id:
        query = query.where(GradingRecord.student_id == student_id)
    return db.scalars(query.limit(1)).first() is not None


def generate_from_wrong_question(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    question_id = _clean_text(payload.get("question_id"))
    if not question_id:
        raise TeachingError("请选择错题", 400)
    question, paper = _question_or_404(db, user, question_id)
    exam_id = _clean_text(payload.get("exam_id")) or None
    class_id = _clean_text(payload.get("class_id")) or None
    student_id = _clean_text(payload.get("student_id")) or None
    if exam_id and paper.exam_id != exam_id:
        raise TeachingError("该题不属于当前考试", 400)
    if class_id and paper.class_id and paper.class_id != class_id:
        raise TeachingError("该题不属于当前班级", 400)
    if not _has_wrong_attempt(
        db,
        user,
        question_id=question.id,
        class_id=class_id,
        student_id=student_id,
    ):
        raise TeachingError("该题在当前范围内没有正式错题记录", 400)

    include_original = bool(payload.get("include_original", True))
    similar_count = int(payload.get("similar_count", 2) or 0)
    similar_count = max(0, min(similar_count, 4))
    existing_items = _basket_items(db, user)
    added_items: list[PracticeBasketItem] = []
    notes: list[str] = []
    skipped_original = False

    if include_original:
        existing_original = next(
            (
                item
                for item in existing_items
                if item.source_type == "original"
                and item.source_question_id == question.id
            ),
            None,
        )
        if existing_original is not None:
            return {
                "basket": _basket_dict(db, user),
                "added_count": 0,
                "added_items": [],
                "skipped_original": True,
                "notes": [
                    "原题已在练习篮中，本次未重复生成；如需调整，可清空练习篮后重新生成，或从题库手动添加题目。"
                ],
            }
        else:
            source_label = (
                f"{paper.title} 第{question.question_no or question.sequence}题 · 原题重做"
            )
            original = PracticeBasketItem(
                owner_id=user.id,
                position=len(existing_items) + len(added_items),
                source_type="original",
                source_question_id=question.id,
                bank_item_id=None,
                subject_name=paper.subject_name,
                question_type=question.question_type,
                prompt=question.prompt,
                options_json=question.options_json,
                answer=question.answer,
                explanation=question.explanation,
                knowledge_points_json=question.knowledge_points_json,
                difficulty=question.difficulty,
                score=float(question.score or 0),
                source_label=source_label[:160],
                match_reason="来自本次正式错题",
            )
            db.add(original)
            added_items.append(original)

    if similar_count > 0:
        exclude_bank_ids = {
            item.bank_item_id
            for item in [*existing_items, *added_items]
            if item.bank_item_id
        }
        bank_items = list(
            db.scalars(
                select(QuestionBankItem)
                .where(
                    QuestionBankItem.owner_id == user.id,
                    QuestionBankItem.subject_name == paper.subject_name,
                    QuestionBankItem.source_question_id.is_(None)
                    | (QuestionBankItem.source_question_id != question.id),
                )
                .order_by(QuestionBankItem.usage_count, QuestionBankItem.updated_at.desc())
            ).all()
        )
        candidates = [
            SimilarQuestionCandidate(
                id=bank.id,
                question_type=bank.question_type,
                prompt=bank.prompt,
                knowledge_points=tuple(_json_strings(bank.knowledge_points_json)),
                difficulty=bank.difficulty,
                score=float(bank.score or 0),
                usage_count=int(bank.usage_count or 0),
                last_used_at=bank.last_used_at,
            )
            for bank in bank_items
        ]
        target = PracticeQuestionSnapshot(
            question_type=question.question_type,
            prompt=question.prompt,
            knowledge_points=tuple(_json_strings(question.knowledge_points_json)),
            difficulty=question.difficulty,
            score=float(question.score or 0),
        )
        matches = rank_similar_candidates(
            target,
            candidates,
            knowledge_nodes=_knowledge_nodes(db, user, paper.subject_name),
            exclude_ids=exclude_bank_ids,
            exclude_prompts=[question.prompt],
            limit=similar_count,
            now=utcnow(),
        )
        bank_map = {bank.id: bank for bank in bank_items}
        for match in matches:
            bank = bank_map.get(str(match["candidate_id"]))
            if bank is None:
                continue
            similar = PracticeBasketItem(
                owner_id=user.id,
                position=len(existing_items) + len(added_items),
                source_type="similar",
                source_question_id=None,
                bank_item_id=bank.id,
                subject_name=bank.subject_name,
                question_type=bank.question_type,
                prompt=bank.prompt,
                options_json=bank.options_json,
                answer=bank.answer,
                explanation=bank.explanation,
                knowledge_points_json=bank.knowledge_points_json,
                difficulty=bank.difficulty,
                score=float(bank.score or 0),
                source_label="题库同类题",
                match_reason=_clean_text(match.get("match_reason"), max_len=240),
            )
            db.add(similar)
            added_items.append(similar)
        if not matches:
            if not bank_items:
                notes.append(
                    "题库中暂无可用同类题，已只加入原题；可先导入本卷题目或在题库中添加。"
                )
            else:
                notes.append("题库同类题均已在练习篮或匹配度不足，本次只加入原题。")

    db.commit()
    for item in added_items:
        db.refresh(item)
    _renumber_basket(db, user)
    db.commit()
    return {
        "basket": _basket_dict(db, user),
        "added_count": len(added_items),
        "added_items": [_basket_item_dict(item) for item in added_items],
        "skipped_original": skipped_original,
        "notes": notes,
    }


def _print_type(question_type: str) -> str:
    return PRINT_QUESTION_TYPES.get(question_type, "solution")


def _print_options(item: PracticeBasketItem) -> list[str]:
    options = _json_strings(item.options_json)
    if item.question_type == "judge" and not options:
        return ["A. 正确", "B. 错误"]
    if _print_type(item.question_type) == "choice":
        return options[:8]
    return []


def _answer_space_mm(item: PracticeBasketItem) -> int:
    print_type = _print_type(item.question_type)
    if print_type == "choice":
        return 0
    if print_type == "fill":
        return 20
    return int(min(80, max(30, round(float(item.score or 0) * 4))))


def _answer_content(items: list[PracticeBasketItem]) -> str:
    lines: list[str] = []
    for index, item in enumerate(items, start=1):
        answer = _clean_text(item.answer) or "（未填写答案）"
        lines.append(f"{index}. {answer}")
        explanation = _clean_text(item.explanation)
        if explanation:
            lines.append(f"   解析：{explanation}")
    return "\n".join(lines)


def create_print_from_basket(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    items = _basket_items(db, user)
    if not items:
        raise TeachingError("练习篮为空，请先加入题目", 400)

    subject_name = _clean_text(
        payload.get("subject_name") or items[0].subject_name or "数学",
        max_len=80,
    )
    today = local_now().date()
    questions = []
    for index, item in enumerate(items, start=1):
        questions.append(
            {
                "number": str(index),
                "question_type": _print_type(item.question_type),
                "prompt": item.prompt,
                "score": float(item.score or 0),
                "answer_space_mm": _answer_space_mm(item),
                "options": _print_options(item),
            }
        )

    show_answer_card = bool(payload.get("show_answer_card", False))
    title = _clean_text(payload.get("title"), max_len=160) or (
        f"巩固练习 · {today.isoformat()}"
    )
    print_payload = {
        "title": title,
        "doc_type": "practice",
        "subject_name": subject_name,
        "class_name": _clean_text(payload.get("class_name"), max_len=80),
        "exam_date": payload.get("exam_date") or today,
        "duration_minutes": payload.get("duration_minutes"),
        "orientation": payload.get("orientation") or "portrait",
        "margin_mm": int(payload.get("margin_mm") or 15),
        "header_text": _clean_text(payload.get("header_text"), max_len=240),
        "footer_text": _clean_text(payload.get("footer_text"), max_len=240),
        "show_answer_card": show_answer_card,
        "answer_card_content": _clean_text(payload.get("answer_card_content"))
        or ("请按题号在对应区域作答。" if show_answer_card else ""),
        "show_answer_page": bool(payload.get("show_answer_page", True)),
        "answer_content": _answer_content(items),
        "questions": questions,
    }
    document = teaching_service.create_print_document(
        db,
        user=user,
        payload=print_payload,
    )

    bank_ids = [item.bank_item_id for item in items if item.bank_item_id]
    if bank_ids:
        bank_items = db.scalars(
            select(QuestionBankItem).where(
                QuestionBankItem.owner_id == user.id,
                QuestionBankItem.id.in_(bank_ids),
            )
        ).all()
        used_at = utcnow()
        for bank in bank_items:
            bank.usage_count = int(bank.usage_count or 0) + 1
            bank.last_used_at = used_at
        db.commit()

    return document
