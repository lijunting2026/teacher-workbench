"""S9 教学评价服务：试卷题目配置、批改记录、自动判分与规则重算。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.time import local_now, utcnow
from app.models import (
    AssessmentPaper,
    AssessmentQuestion,
    Assignment,
    AssignmentSubmission,
    Exam,
    ExamScore,
    GradingItem,
    GradingRecord,
    SchoolClass,
    Student,
    User,
)
from app.services.errors import TeachingError
from app.services.grading_engine import (
    BLANK_RULES,
    MULTI_RULES,
    GradeQuestion,
    GradeResult,
    GradingError,
    grade_question,
    normalize_answer,
    normalize_blank_parts,
    normalize_choice,
    normalize_judge,
    normalize_question_type,
    parse_sub_scores,
)

PAPER_TYPES = {"exam", "homework", "practice"}
SUBMISSION_STATUSES = {"unsubmitted", "submitted", "graded", "excellent", "needs_correction"}
SUBMISSION_GRADED_STATUSES = {"graded", "excellent", "needs_correction"}
SOURCES = {"manual", "xlsx", "ai"}
STATUSES = {"draft", "reviewed", "confirmed"}
DIFFICULTIES = {"easy", "medium", "hard"}


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    if max_len is not None:
        return text[:max_len]
    return text


def _clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = _clean_text(value, max_len=max_len)
    return text or None


def _json_strings(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [_clean_text(item) for item in data if _clean_text(item)]


def _json_numbers(raw: str | None) -> list[float]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    result: list[float] = []
    for item in data:
        try:
            result.append(float(item))
        except (TypeError, ValueError):
            return []
    return result


def _clean_list(values: Any, *, max_items: int = 20, max_len: int = 80) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_text(value, max_len=max_len)
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result[:max_items]


def _format_number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _paper_or_404(db: Session, user: User, paper_id: str) -> AssessmentPaper:
    paper = db.get(AssessmentPaper, paper_id)
    if paper is None or paper.owner_id != user.id:
        raise TeachingError("试卷不存在", 404)
    return paper


def _question_or_404(
    db: Session,
    user: User,
    paper_id: str,
    question_id: str,
) -> AssessmentQuestion:
    question = db.get(AssessmentQuestion, question_id)
    if (
        question is None
        or question.owner_id != user.id
        or question.paper_id != paper_id
    ):
        raise TeachingError("题目不存在", 404)
    return question


def _record_or_404(db: Session, user: User, record_id: str) -> GradingRecord:
    record = db.get(GradingRecord, record_id)
    if record is None or record.owner_id != user.id:
        raise TeachingError("批改记录不存在", 404)
    return record


def _paper_questions(db: Session, paper_id: str) -> list[AssessmentQuestion]:
    return list(
        db.scalars(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.paper_id == paper_id)
            .order_by(AssessmentQuestion.sequence, AssessmentQuestion.created_at, AssessmentQuestion.id)
        ).all()
    )


def _resolve_links(
    db: Session,
    user: User,
    *,
    exam_id: str | None,
    assignment_id: str | None,
    class_id: str | None,
) -> tuple[str | None, str | None, str | None]:
    linked_exam: Exam | None = None
    linked_assignment: Assignment | None = None

    if exam_id:
        linked_exam = db.get(Exam, exam_id)
        if linked_exam is None or linked_exam.owner_id != user.id:
            raise TeachingError("关联的考试不存在", 404)
        if linked_exam.class_id:
            if class_id and class_id != linked_exam.class_id:
                raise TeachingError("班级与关联考试不一致", 400)
            class_id = linked_exam.class_id

    if assignment_id:
        linked_assignment = db.get(Assignment, assignment_id)
        if linked_assignment is None or linked_assignment.owner_id != user.id:
            raise TeachingError("关联的作业不存在", 404)
        if linked_assignment.class_id:
            if class_id and class_id != linked_assignment.class_id:
                raise TeachingError("班级与关联作业不一致", 400)
            class_id = linked_assignment.class_id

    if linked_exam and linked_assignment and linked_exam.class_id and linked_assignment.class_id:
        if linked_exam.class_id != linked_assignment.class_id:
            raise TeachingError("关联的考试和作业不属于同一班级", 400)

    if class_id:
        school_class = db.get(SchoolClass, class_id)
        if school_class is None:
            raise TeachingError("班级不存在", 404)

    return exam_id, assignment_id, class_id


def _question_config(
    payload: dict[str, Any],
    existing: AssessmentQuestion | None = None,
) -> dict[str, Any]:
    def pick(key: str, default: Any) -> Any:
        if key in payload:
            return payload[key]
        if existing is not None:
            return getattr(existing, key)
        return default

    raw_type = pick("question_type", "solution")
    try:
        question_type = normalize_question_type(raw_type)
    except GradingError as exc:
        raise TeachingError(str(exc), 400) from exc

    prompt = _clean_text(pick("prompt", ""))
    raw_options = payload.get("options") if "options" in payload else (
        _json_strings(existing.options_json) if existing is not None else []
    )
    options = _clean_list(raw_options, max_items=10, max_len=200)
    raw_answer = _clean_text(pick("answer", ""))
    sub_scores_text = _clean_text(pick("sub_scores", ""), max_len=120)
    multi_rule = _clean_text(pick("multi_rule", "half")) or "half"
    blank_rule = _clean_text(pick("blank_rule", "each")) or "each"
    blank_count = int(pick("blank_count", 1) or 1)
    partial_score_raw = pick("partial_score", None)
    partial_score = float(partial_score_raw) if partial_score_raw is not None else None
    raw_knowledge_points = (
        payload.get("knowledge_points")
        if "knowledge_points" in payload
        else (_json_strings(existing.knowledge_points_json) if existing is not None else [])
    )
    knowledge_points = _clean_list(raw_knowledge_points, max_items=20, max_len=80)
    difficulty = _clean_text(pick("difficulty", "medium")) or "medium"
    explanation = _clean_text(pick("explanation", ""))

    if multi_rule not in MULTI_RULES:
        raise TeachingError("多选题评分规则不正确", 400)
    if blank_rule not in BLANK_RULES:
        raise TeachingError("填空题评分规则不正确", 400)
    if difficulty not in DIFFICULTIES:
        raise TeachingError("题目难度不正确", 400)
    if blank_count < 1 or blank_count > 50:
        raise TeachingError("填空题空数需在 1—50 之间", 400)

    try:
        parsed_parts = parse_sub_scores(sub_scores_text)
    except GradingError as exc:
        raise TeachingError(str(exc), 400) from exc

    provided_score = round(float(pick("score", 0) or 0) + 1e-9, 2)
    if parsed_parts:
        if abs(sum(parsed_parts) - provided_score) > 0.005 and provided_score > 0:
            raise TeachingError("分项分值合计与题目分值不一致", 400)
        score = round(sum(parsed_parts) + 1e-9, 2)
    else:
        score = provided_score
    if score <= 0:
        raise TeachingError("题目分值必须大于 0", 400)
    if score > 1000:
        raise TeachingError("题目分值不能超过 1000", 400)

    if parsed_parts:
        if question_type not in {"blank", "solution"}:
            raise TeachingError("只有填空题和解答题支持分项分值", 400)
        sub_scores_text = "+".join(_format_number(part) for part in parsed_parts)
    else:
        sub_scores_text = ""

    answer = raw_answer
    effective_blank_count = 1
    if question_type in {"choice", "multi", "judge", "blank"}:
        if question_type == "choice":
            answer = normalize_choice(raw_answer, multiple=False)
        elif question_type == "multi":
            answer = normalize_choice(raw_answer, multiple=True)
        elif question_type == "judge":
            answer = normalize_judge(raw_answer)
            if answer not in {"对", "错"}:
                raise TeachingError("判断题参考答案需填写“对/错/√/×”", 400)
        else:
            answer = raw_answer.strip()
            expected_parts = normalize_blank_parts(answer)
            if not expected_parts:
                raise TeachingError("填空题必须设置参考答案", 400)
            effective_blank_count = len(expected_parts)
            if blank_count > 1 and blank_count != effective_blank_count:
                raise TeachingError("填空题空数与参考答案不一致", 400)
            if parsed_parts and len(parsed_parts) != effective_blank_count:
                raise TeachingError("分空分值数量与填空数量不一致", 400)
        if not normalize_answer(question_type, answer):
            raise TeachingError("客观题必须设置参考答案", 400)
    elif question_type == "solution" and parsed_parts and len(parsed_parts) > 30:
        raise TeachingError("分问数量不能超过 30", 400)

    if question_type == "multi":
        if multi_rule == "fixed":
            if partial_score is None:
                raise TeachingError("固定部分分规则必须设置部分分", 400)
            if partial_score <= 0 or partial_score >= score:
                raise TeachingError("部分分必须大于 0 且小于题目满分", 400)
            partial_score = round(partial_score + 1e-9, 2)
        else:
            partial_score = None
    else:
        multi_rule = "half"
        partial_score = None

    if question_type != "blank":
        blank_rule = "each"
        effective_blank_count = 1

    return {
        "question_type": question_type,
        "prompt": prompt,
        "options": options,
        "answer": answer,
        "score": score,
        "sub_scores": sub_scores_text,
        "multi_rule": multi_rule,
        "blank_rule": blank_rule,
        "blank_count": effective_blank_count,
        "partial_score": partial_score,
        "knowledge_points": knowledge_points,
        "difficulty": difficulty,
        "explanation": explanation,
    }


def _question_dict(question: AssessmentQuestion) -> dict[str, Any]:
    return {
        "id": question.id,
        "paper_id": question.paper_id,
        "sequence": question.sequence,
        "question_no": question.question_no,
        "question_type": question.question_type,
        "prompt": question.prompt,
        "options": _json_strings(question.options_json),
        "answer": question.answer,
        "score": question.score,
        "sub_scores": question.sub_scores,
        "multi_rule": question.multi_rule,
        "blank_rule": question.blank_rule,
        "blank_count": question.blank_count,
        "partial_score": question.partial_score,
        "knowledge_points": _json_strings(question.knowledge_points_json),
        "difficulty": question.difficulty,
        "explanation": question.explanation,
        "created_at": question.created_at,
        "updated_at": question.updated_at,
    }


def _paper_dict(
    db: Session,
    paper: AssessmentPaper,
    *,
    question_count: int | None = None,
) -> dict[str, Any]:
    exam = db.get(Exam, paper.exam_id) if paper.exam_id else None
    school_class = db.get(SchoolClass, paper.class_id) if paper.class_id else None
    count = (
        question_count
        if question_count is not None
        else int(
            db.scalar(
                select(func.count(AssessmentQuestion.id)).where(
                    AssessmentQuestion.paper_id == paper.id
                )
            )
            or 0
        )
    )
    return {
        "id": paper.id,
        "exam_id": paper.exam_id,
        "exam_name": exam.name
        if exam is not None and exam.owner_id == paper.owner_id
        else None,
        "assignment_id": paper.assignment_id,
        "class_id": paper.class_id,
        "class_name": school_class.name if school_class is not None else None,
        "title": paper.title,
        "paper_type": paper.paper_type,
        "subject_name": paper.subject_name,
        "paper_date": paper.paper_date,
        "full_score": paper.full_score,
        "pass_score": paper.pass_score,
        "wrong_threshold": paper.wrong_threshold,
        "description": paper.description,
        "question_count": count,
        "created_at": paper.created_at,
        "updated_at": paper.updated_at,
    }


def _paper_detail(db: Session, paper: AssessmentPaper) -> dict[str, Any]:
    questions = _paper_questions(db, paper.id)
    data = _paper_dict(db, paper, question_count=len(questions))
    data["questions"] = [_question_dict(item) for item in questions]
    return data


def _sync_paper_totals(db: Session, paper: AssessmentPaper) -> list[AssessmentQuestion]:
    questions = _paper_questions(db, paper.id)
    total = round(sum(item.score for item in questions), 2)
    previous_full = paper.full_score
    paper.full_score = total
    if total <= 0:
        paper.pass_score = 0.0
    elif previous_full <= 0 and paper.pass_score <= 0:
        paper.pass_score = round(total * 0.6, 1)
    elif paper.pass_score > total:
        paper.pass_score = round(total * 0.6, 1)
    return questions


def list_papers(
    db: Session,
    *,
    user: User,
    class_id: str | None = None,
    paper_type: str | None = None,
) -> list[dict[str, Any]]:
    query = select(AssessmentPaper).where(AssessmentPaper.owner_id == user.id)
    if class_id:
        query = query.where(AssessmentPaper.class_id == class_id)
    if paper_type:
        if paper_type not in PAPER_TYPES:
            raise TeachingError("试卷类型不正确", 400)
        query = query.where(AssessmentPaper.paper_type == paper_type)
    papers = db.scalars(
        query.order_by(AssessmentPaper.paper_date.desc(), AssessmentPaper.updated_at.desc())
    ).all()
    return [_paper_dict(db, item) for item in papers]


def create_paper(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise TeachingError("请填写试卷标题", 400)
    paper_type = payload.get("paper_type") or "exam"
    if paper_type not in PAPER_TYPES:
        raise TeachingError("试卷类型不正确", 400)
    wrong_threshold = float(payload.get("wrong_threshold", 0.6))
    if wrong_threshold < 0 or wrong_threshold > 1:
        raise TeachingError("主观题错题阈值需在 0 到 1 之间", 400)

    exam_id, assignment_id, class_id = _resolve_links(
        db,
        user,
        exam_id=payload.get("exam_id"),
        assignment_id=payload.get("assignment_id"),
        class_id=payload.get("class_id"),
    )

    raw_questions = payload.get("questions") or []
    configs: list[dict[str, Any]] = []
    used_sequences: set[int] = set()
    for index, item in enumerate(raw_questions, start=1):
        config = _question_config(item)
        sequence = int(item.get("sequence") or index)
        while sequence in used_sequences:
            sequence += 1
        used_sequences.add(sequence)
        configs.append(
            {
                **config,
                "sequence": sequence,
                "question_no": _clean_text(item.get("question_no") or str(sequence), max_len=40),
            }
        )

    total_score = round(sum(config["score"] for config in configs), 2)
    raw_pass_score = payload.get("pass_score")
    if raw_pass_score is None:
        pass_score = round(total_score * 0.6, 1) if total_score > 0 else 0.0
    else:
        pass_score = round(float(raw_pass_score) + 1e-9, 2)
    if pass_score < 0 or pass_score > total_score:
        raise TeachingError("及格分必须在 0 与试卷满分之间", 400)

    paper = AssessmentPaper(
        owner_id=user.id,
        exam_id=exam_id,
        assignment_id=assignment_id,
        class_id=class_id,
        title=title,
        paper_type=paper_type,
        subject_name=_clean_text(payload.get("subject_name") or "数学", max_len=80),
        paper_date=payload.get("paper_date") or local_now().date(),
        full_score=total_score,
        pass_score=pass_score,
        wrong_threshold=wrong_threshold,
        description=_clean_text(payload.get("description")),
    )
    db.add(paper)
    db.flush()
    for config in configs:
        db.add(
            AssessmentQuestion(
                owner_id=user.id,
                paper_id=paper.id,
                sequence=config["sequence"],
                question_no=config["question_no"],
                question_type=config["question_type"],
                prompt=config["prompt"],
                options_json=json.dumps(config["options"], ensure_ascii=False),
                answer=config["answer"],
                score=config["score"],
                sub_scores=config["sub_scores"],
                multi_rule=config["multi_rule"],
                blank_rule=config["blank_rule"],
                blank_count=config["blank_count"],
                partial_score=config["partial_score"],
                knowledge_points_json=json.dumps(
                    config["knowledge_points"],
                    ensure_ascii=False,
                ),
                difficulty=config["difficulty"],
                explanation=config["explanation"],
            )
        )
    db.commit()
    db.refresh(paper)
    return _paper_detail(db, paper)


def get_paper_detail(
    db: Session,
    *,
    user: User,
    paper_id: str,
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    return _paper_detail(db, paper)


def update_paper(
    db: Session,
    *,
    user: User,
    paper_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    threshold_changed = False

    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise TeachingError("试卷标题不能为空", 400)
        paper.title = title
    if "paper_type" in payload and payload["paper_type"] is not None:
        if payload["paper_type"] not in PAPER_TYPES:
            raise TeachingError("试卷类型不正确", 400)
        paper.paper_type = payload["paper_type"]
    if "subject_name" in payload and payload["subject_name"] is not None:
        paper.subject_name = _clean_text(payload["subject_name"], max_len=80) or "数学"
    if "paper_date" in payload and payload["paper_date"] is not None:
        paper.paper_date = payload["paper_date"]
    if "description" in payload and payload["description"] is not None:
        paper.description = _clean_text(payload["description"])
    if "wrong_threshold" in payload and payload["wrong_threshold"] is not None:
        threshold = float(payload["wrong_threshold"])
        if threshold < 0 or threshold > 1:
            raise TeachingError("主观题错题阈值需在 0 到 1 之间", 400)
        threshold_changed = abs(threshold - paper.wrong_threshold) > 1e-9
        paper.wrong_threshold = threshold

    exam_id = payload.get("exam_id", paper.exam_id)
    assignment_id = payload.get("assignment_id", paper.assignment_id)
    class_id = payload.get("class_id", paper.class_id)
    if {"exam_id", "assignment_id", "class_id"} & payload.keys():
        exam_id, assignment_id, class_id = _resolve_links(
            db,
            user,
            exam_id=exam_id,
            assignment_id=assignment_id,
            class_id=class_id,
        )
        paper.exam_id = exam_id
        paper.assignment_id = assignment_id
        paper.class_id = class_id

    if "pass_score" in payload and payload["pass_score"] is not None:
        pass_score = round(float(payload["pass_score"]) + 1e-9, 2)
        if pass_score < 0 or pass_score > paper.full_score:
            raise TeachingError("及格分必须在 0 与试卷满分之间", 400)
        paper.pass_score = pass_score

    paper.updated_at = utcnow()
    db.commit()
    if threshold_changed:
        try:
            _recalculate_paper(db, paper)
        except GradingError as exc:
            raise TeachingError(str(exc), 400) from exc
    db.refresh(paper)
    return _paper_detail(db, paper)


def add_question(
    db: Session,
    *,
    user: User,
    paper_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    config = _question_config(payload)
    existing = _paper_questions(db, paper.id)
    sequence = int(payload.get("sequence") or (max((item.sequence for item in existing), default=0) + 1))
    question = AssessmentQuestion(
        owner_id=user.id,
        paper_id=paper.id,
        sequence=sequence,
        question_no=_clean_text(payload.get("question_no") or str(sequence), max_len=40),
        question_type=config["question_type"],
        prompt=config["prompt"],
        options_json=json.dumps(config["options"], ensure_ascii=False),
        answer=config["answer"],
        score=config["score"],
        sub_scores=config["sub_scores"],
        multi_rule=config["multi_rule"],
        blank_rule=config["blank_rule"],
        blank_count=config["blank_count"],
        partial_score=config["partial_score"],
        knowledge_points_json=json.dumps(config["knowledge_points"], ensure_ascii=False),
        difficulty=config["difficulty"],
        explanation=config["explanation"],
    )
    db.add(question)
    db.flush()
    _sync_paper_totals(db, paper)
    paper.updated_at = utcnow()
    db.commit()
    db.refresh(question)
    return _question_dict(question)


def update_question(
    db: Session,
    *,
    user: User,
    paper_id: str,
    question_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    question = _question_or_404(db, user, paper_id, question_id)
    config = _question_config(payload, existing=question)

    for field in (
        "question_type",
        "prompt",
        "answer",
        "score",
        "sub_scores",
        "multi_rule",
        "blank_rule",
        "blank_count",
        "partial_score",
        "difficulty",
        "explanation",
    ):
        setattr(question, field, config[field])
    question.options_json = json.dumps(config["options"], ensure_ascii=False)
    question.knowledge_points_json = json.dumps(config["knowledge_points"], ensure_ascii=False)
    if "sequence" in payload and payload["sequence"] is not None:
        question.sequence = int(payload["sequence"])
    if "question_no" in payload and payload["question_no"] is not None:
        question.question_no = _clean_text(payload["question_no"], max_len=40) or str(question.sequence)
    question.updated_at = utcnow()

    _sync_paper_totals(db, paper)
    paper.updated_at = utcnow()
    db.commit()
    try:
        _recalculate_paper(db, paper, question_id=question.id)
    except GradingError as exc:
        raise TeachingError(str(exc), 400) from exc
    db.refresh(question)
    return _question_dict(question)


def _grade_question_from_model(
    question: AssessmentQuestion,
    wrong_threshold: float,
) -> GradeQuestion:
    return GradeQuestion(
        question_type=question.question_type,
        score=question.score,
        answer=question.answer,
        sub_scores=question.sub_scores,
        multi_rule=question.multi_rule,
        blank_rule=question.blank_rule,
        blank_count=question.blank_count,
        partial_score=question.partial_score,
        wrong_threshold=wrong_threshold,
    )


def _item_dict(item: GradingItem, question: AssessmentQuestion | None) -> dict[str, Any]:
    score_rate = round(item.score / item.full_score, 4) if item.full_score > 0 else 0.0
    return {
        "id": item.id,
        "question_id": item.question_id,
        "question_no": question.question_no if question is not None else "",
        "question_type": question.question_type if question is not None else "",
        "sequence": question.sequence if question is not None else 0,
        "student_answer": item.student_answer,
        "normalized_answer": item.normalized_answer,
        "awarded_parts": _json_numbers(item.awarded_parts_json),
        "score": item.score,
        "full_score": item.full_score,
        "score_rate": score_rate,
        "is_full_mark": item.is_full_mark,
        "is_wrong": item.is_wrong,
        "is_blank": item.is_blank,
        "needs_grading": item.needs_grading,
        "detail": item.detail,
        "graded_at": item.graded_at,
    }


def _record_items(db: Session, record_id: str) -> list[GradingItem]:
    return list(
        db.scalars(
            select(GradingItem)
            .where(GradingItem.record_id == record_id)
            .order_by(GradingItem.created_at, GradingItem.id)
        ).all()
    )


def _record_dict(
    db: Session,
    record: GradingRecord,
    *,
    paper: AssessmentPaper | None = None,
    items: list[GradingItem] | None = None,
    questions: list[AssessmentQuestion] | None = None,
) -> dict[str, Any]:
    resolved_paper = paper or db.get(AssessmentPaper, record.paper_id)
    resolved_questions = questions if questions is not None else _paper_questions(db, record.paper_id)
    question_map = {item.id: item for item in resolved_questions}
    resolved_items = items if items is not None else _record_items(db, record.id)
    resolved_items.sort(
        key=lambda item: (
            question_map[item.question_id].sequence if item.question_id in question_map else 0,
            item.created_at,
            item.id,
        )
    )
    return {
        "id": record.id,
        "paper_id": record.paper_id,
        "class_id": record.class_id,
        "student_id": record.student_id,
        "student_no": record.student_no,
        "student_name": record.student_name,
        "source": record.source,
        "status": record.status,
        "total_score": record.total_score,
        "full_score": resolved_paper.full_score if resolved_paper is not None else 0.0,
        "graded_question_count": sum(1 for item in resolved_items if not item.needs_grading),
        "question_count": len(resolved_questions),
        "needs_grading_count": sum(1 for item in resolved_items if item.needs_grading),
        "wrong_count": sum(1 for item in resolved_items if item.is_wrong),
        "note": record.note,
        "graded_at": record.graded_at,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
        "items": [
            _item_dict(item, question_map.get(item.question_id)) for item in resolved_items
        ],
    }


def _resolve_student(
    db: Session,
    user: User,
    paper: AssessmentPaper,
    *,
    student_id: str | None,
    student_no: str,
    student_name: str,
    allow_anonymous: bool = False,
) -> tuple[str | None, str, str, str | None]:
    class_id = paper.class_id
    if student_id:
        student = db.get(Student, student_id)
        if student is None or student.owner_id != user.id or student.deleted_at is not None:
            raise TeachingError("学生不存在", 404)
        if paper.class_id and student.class_id != paper.class_id:
            raise TeachingError("学生不属于该试卷班级", 400)
        return (
            student.id,
            student_no or student.student_no,
            student_name or student.name,
            student.class_id or class_id,
        )
    if not student_name and not allow_anonymous:
        raise TeachingError("请填写学生姓名或选择学生", 400)
    return None, student_no, student_name, class_id


def _grade_items(
    paper: AssessmentPaper,
    questions: list[AssessmentQuestion],
    raw_items: list[dict[str, Any]],
) -> list[tuple[AssessmentQuestion, str, GradeResult, list[float]]]:
    question_map = {item.id: item for item in questions}
    if not raw_items:
        raise TeachingError("请至少录入一道题的批改结果", 400)
    seen_questions: set[str] = set()
    graded_rows: list[tuple[AssessmentQuestion, str, GradeResult, list[float]]] = []
    for raw_item in raw_items:
        question_id = _clean_text(raw_item.get("question_id"))
        if question_id in seen_questions:
            raise TeachingError("同一道题不能重复录入", 400)
        seen_questions.add(question_id)
        question = question_map.get(question_id)
        if question is None:
            raise TeachingError("题目不属于当前试卷", 400)
        student_answer = _clean_text(raw_item.get("student_answer"))
        raw_awards = raw_item.get("awarded_parts") or []
        awarded_parts = [float(value) for value in raw_awards] if raw_awards else []
        try:
            result = grade_question(
                _grade_question_from_model(question, paper.wrong_threshold),
                student_answer,
                awarded_parts=awarded_parts or None,
            )
        except GradingError as exc:
            raise TeachingError(f"第 {question.question_no} 题：{exc}", 400) from exc
        actual_awards = (
            awarded_parts
            if question.question_type == "solution" and awarded_parts
            else []
        )
        graded_rows.append((question, student_answer, result, actual_awards))
    return graded_rows


def _replace_record_items(
    db: Session,
    user: User,
    record: GradingRecord,
    graded_rows: list[tuple[AssessmentQuestion, str, GradeResult, list[float]]],
) -> None:
    db.execute(delete(GradingItem).where(GradingItem.record_id == record.id))
    for question, student_answer, result, awarded_parts in graded_rows:
        now = utcnow()
        db.add(
            GradingItem(
                owner_id=user.id,
                record_id=record.id,
                question_id=question.id,
                student_answer=student_answer,
                normalized_answer=result.normalized_answer,
                awarded_parts_json=json.dumps(awarded_parts, ensure_ascii=False),
                score=result.score,
                full_score=result.full_score,
                is_full_mark=result.is_full_mark,
                is_wrong=result.is_wrong,
                is_blank=result.is_blank,
                needs_grading=result.needs_grading,
                detail=result.detail,
                graded_at=None if result.needs_grading else now,
            )
        )
    record.total_score = round(sum(row[2].score for row in graded_rows) + 1e-9, 2)
    record.graded_at = (
        utcnow() if any(not row[2].needs_grading for row in graded_rows) else None
    )


def create_grading_record(
    db: Session,
    *,
    user: User,
    paper_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    questions = _paper_questions(db, paper.id)
    if not questions:
        raise TeachingError("试卷还没有题目，无法录入批改", 400)

    source = payload.get("source") or "manual"
    if source not in SOURCES:
        raise TeachingError("批改来源不正确", 400)
    status = payload.get("status")
    if status is not None and status not in STATUSES:
        raise TeachingError("批改状态不正确", 400)
    if status is None:
        status = "draft" if source == "ai" else "confirmed"

    student_id, student_no, student_name, class_id = _resolve_student(
        db,
        user,
        paper,
        student_id=_clean_optional(payload.get("student_id")),
        student_no=_clean_text(payload.get("student_no"), max_len=40),
        student_name=_clean_text(payload.get("student_name"), max_len=80),
        allow_anonymous=status == "draft",
    )

    graded_rows = _grade_items(paper, questions, payload.get("items") or [])

    record = GradingRecord(
        owner_id=user.id,
        paper_id=paper.id,
        class_id=class_id,
        student_id=student_id,
        student_no=student_no,
        student_name=student_name,
        source=source,
        status=status,
        total_score=0.0,
        note=_clean_text(payload.get("note")),
        graded_at=None,
    )
    db.add(record)
    db.flush()
    _replace_record_items(db, user, record, graded_rows)
    db.commit()
    db.refresh(record)
    return _record_dict(db, record, paper=paper, questions=questions)


def list_grading_records(
    db: Session,
    *,
    user: User,
    paper_id: str,
    class_id: str | None = None,
    student_id: str | None = None,
) -> list[dict[str, Any]]:
    paper = _paper_or_404(db, user, paper_id)
    questions = _paper_questions(db, paper.id)
    query = select(GradingRecord).where(
        GradingRecord.owner_id == user.id,
        GradingRecord.paper_id == paper.id,
    )
    if class_id:
        query = query.where(GradingRecord.class_id == class_id)
    if student_id:
        query = query.where(GradingRecord.student_id == student_id)
    records = db.scalars(
        query.order_by(GradingRecord.student_no, GradingRecord.student_name, GradingRecord.created_at)
    ).all()
    return [
        _record_dict(db, record, paper=paper, questions=questions)
        for record in records
    ]


def get_grading_record(
    db: Session,
    *,
    user: User,
    record_id: str,
) -> dict[str, Any]:
    record = _record_or_404(db, user, record_id)
    return _record_dict(db, record)


def _apply_result(item: GradingItem, result: GradeResult) -> bool:
    changed = (
        abs(item.score - result.score) > 0.005
        or item.is_wrong != result.is_wrong
        or item.is_full_mark != result.is_full_mark
        or item.is_blank != result.is_blank
        or item.needs_grading != result.needs_grading
    )
    item.normalized_answer = result.normalized_answer
    item.score = result.score
    item.full_score = result.full_score
    item.is_full_mark = result.is_full_mark
    item.is_wrong = result.is_wrong
    item.is_blank = result.is_blank
    item.needs_grading = result.needs_grading
    item.detail = result.detail
    if result.needs_grading:
        item.graded_at = None
    elif item.graded_at is None:
        item.graded_at = utcnow()
    return changed


def _recalculate_paper(
    db: Session,
    paper: AssessmentPaper,
    *,
    question_id: str | None = None,
) -> dict[str, Any]:
    questions = _paper_questions(db, paper.id)
    question_map = {item.id: item for item in questions}
    query = (
        select(GradingItem)
        .join(GradingRecord, GradingRecord.id == GradingItem.record_id)
        .where(
            GradingItem.owner_id == paper.owner_id,
            GradingRecord.paper_id == paper.id,
        )
    )
    if question_id:
        query = query.where(GradingItem.question_id == question_id)
    items = list(db.scalars(query).all())
    changed_count = 0
    affected_record_ids: set[str] = set()
    for item in items:
        question = question_map.get(item.question_id)
        if question is None:
            continue
        awarded_parts = _json_numbers(item.awarded_parts_json)
        if question.question_type != "solution":
            item.awarded_parts_json = "[]"
            awarded_parts = []
        try:
            result = grade_question(
                _grade_question_from_model(question, paper.wrong_threshold),
                item.student_answer,
                awarded_parts=awarded_parts or None,
            )
        except GradingError:
            if question.question_type != "solution" or not awarded_parts:
                raise
            item.awarded_parts_json = "[]"
            result = grade_question(
                _grade_question_from_model(question, paper.wrong_threshold),
                item.student_answer,
                awarded_parts=None,
            )
        if _apply_result(item, result):
            changed_count += 1
        item.updated_at = utcnow()
        affected_record_ids.add(item.record_id)

    for record_id in affected_record_ids:
        record = db.get(GradingRecord, record_id)
        if record is None:
            continue
        record_items = _record_items(db, record.id)
        record.total_score = round(sum(item.score for item in record_items), 2)
        record.updated_at = utcnow()
    db.commit()
    return {
        "paper_id": paper.id,
        "recalculated_count": len(items),
        "changed_count": changed_count,
        "message": f"已重算 {len(items)} 条逐题记录，其中 {changed_count} 条发生变化",
    }


def recalculate_paper(
    db: Session,
    *,
    user: User,
    paper_id: str,
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    try:
        return _recalculate_paper(db, paper)
    except GradingError as exc:
        raise TeachingError(str(exc), 400) from exc


def _find_record_for_student(
    db: Session,
    paper_id: str,
    *,
    student_id: str | None,
    student_no: str,
    student_name: str,
    exclude_id: str | None = None,
) -> GradingRecord | None:
    query = select(GradingRecord).where(GradingRecord.paper_id == paper_id)
    if exclude_id:
        query = query.where(GradingRecord.id != exclude_id)
    if student_id:
        record = db.scalars(query.where(GradingRecord.student_id == student_id)).first()
        if record is not None:
            return record
    if student_no:
        record = db.scalars(query.where(GradingRecord.student_no == student_no)).first()
        if record is not None:
            return record
    if student_name:
        return db.scalars(query.where(GradingRecord.student_name == student_name)).first()
    return None


def _record_summary(record: GradingRecord, items: list[GradingItem]) -> dict[str, Any]:
    return {
        "record_id": record.id,
        "student_id": record.student_id,
        "student_no": record.student_no,
        "student_name": record.student_name,
        "source": record.source,
        "status": record.status,
        "total_score": record.total_score,
        "wrong_count": sum(1 for item in items if item.is_wrong),
        "needs_grading_count": sum(1 for item in items if item.needs_grading),
        "updated_at": record.updated_at,
    }


def upsert_grading_record(
    db: Session,
    *,
    user: User,
    paper_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """批改台保存：同一学生已有记录时就地更新，不产生重复记录。"""

    paper = _paper_or_404(db, user, paper_id)
    questions = _paper_questions(db, paper.id)
    if not questions:
        raise TeachingError("试卷还没有题目，无法录入批改", 400)

    source = payload.get("source") or "manual"
    if source not in SOURCES:
        raise TeachingError("批改来源不正确", 400)
    requested_status = payload.get("status")
    if requested_status is not None and requested_status not in STATUSES:
        raise TeachingError("批改状态不正确", 400)

    graded_rows = _grade_items(paper, questions, payload.get("items") or [])
    has_ungraded = any(row[2].needs_grading for row in graded_rows)
    if requested_status is None:
        status = "draft" if source == "ai" or has_ungraded else "confirmed"
    else:
        if requested_status in {"reviewed", "confirmed"} and has_ungraded:
            raise TeachingError("还有解答题未人工评分，无法标记为已复核或已确认", 400)
        status = requested_status

    student_id, student_no, student_name, class_id = _resolve_student(
        db,
        user,
        paper,
        student_id=_clean_optional(payload.get("student_id")),
        student_no=_clean_text(payload.get("student_no"), max_len=40),
        student_name=_clean_text(payload.get("student_name"), max_len=80),
        allow_anonymous=status == "draft",
    )

    existing = _find_record_for_student(
        db,
        paper.id,
        student_id=student_id,
        student_no=student_no,
        student_name=student_name,
    )
    if existing is not None:
        existing.class_id = class_id or existing.class_id
        existing.student_id = student_id or existing.student_id
        existing.student_no = student_no or existing.student_no
        existing.student_name = student_name or existing.student_name
        existing.source = source
        existing.status = status
        if "note" in payload:
            existing.note = _clean_text(payload.get("note"))
        existing.updated_at = utcnow()
        _replace_record_items(db, user, existing, graded_rows)
        db.commit()
        db.refresh(existing)
        return _record_dict(db, existing, paper=paper, questions=questions)

    record = GradingRecord(
        owner_id=user.id,
        paper_id=paper.id,
        class_id=class_id,
        student_id=student_id,
        student_no=student_no,
        student_name=student_name,
        source=source,
        status=status,
        total_score=0.0,
        note=_clean_text(payload.get("note")),
    )
    db.add(record)
    db.flush()
    _replace_record_items(db, user, record, graded_rows)
    db.commit()
    db.refresh(record)
    return _record_dict(db, record, paper=paper, questions=questions)


def update_grading_record(
    db: Session,
    *,
    user: User,
    record_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """人工复核：改答案/分问得分、认领学生、切换复核状态。"""

    record = _record_or_404(db, user, record_id)
    paper = _paper_or_404(db, user, record.paper_id)
    questions = _paper_questions(db, paper.id)

    preliminary_status = (
        payload["status"]
        if "status" in payload and payload["status"] is not None
        else record.status
    )
    allow_anonymous = preliminary_status == "draft"

    new_student_id = record.student_id
    new_student_no = (
        _clean_text(payload.get("student_no"), max_len=40)
        if "student_no" in payload
        else record.student_no
    )
    new_student_name = (
        _clean_text(payload.get("student_name"), max_len=80)
        if "student_name" in payload
        else record.student_name
    )
    new_class_id = record.class_id

    if "student_id" in payload:
        raw_student_id = _clean_optional(payload.get("student_id"))
        if raw_student_id:
            resolved_id, resolved_no, resolved_name, resolved_class = _resolve_student(
                db,
                user,
                paper,
                student_id=raw_student_id,
                student_no=new_student_no if "student_no" in payload else "",
                student_name=new_student_name if "student_name" in payload else "",
            )
            duplicate = _find_record_for_student(
                db,
                paper.id,
                student_id=resolved_id,
                student_no=resolved_no,
                student_name="",
                exclude_id=record.id,
            )
            if duplicate is not None:
                raise TeachingError("该学生已有批改记录，请直接编辑原记录", 400)
            new_student_id = resolved_id
            new_student_no = resolved_no
            new_student_name = resolved_name
            if resolved_class:
                new_class_id = resolved_class
        else:
            new_student_id = None
            if not new_student_name and not allow_anonymous:
                raise TeachingError("学生姓名不能为空", 400)
    elif "student_name" in payload and not new_student_name and not allow_anonymous:
        raise TeachingError("学生姓名不能为空", 400)

    graded_rows: list[tuple[AssessmentQuestion, str, GradeResult, list[float]]] | None = None
    if "items" in payload and payload["items"] is not None:
        graded_rows = _grade_items(paper, questions, payload["items"])
        has_ungraded = any(row[2].needs_grading for row in graded_rows)
    else:
        has_ungraded = bool(
            db.scalar(
                select(func.count(GradingItem.id)).where(
                    GradingItem.record_id == record.id,
                    GradingItem.needs_grading.is_(True),
                )
            )
            or 0
        )

    target_status = (
        payload["status"]
        if "status" in payload and payload["status"] is not None
        else record.status
    )
    if target_status not in STATUSES:
        raise TeachingError("批改状态不正确", 400)
    if target_status in {"reviewed", "confirmed"} and not new_student_name:
        raise TeachingError("确认前请先填写或选择学生", 400)
    if target_status in {"reviewed", "confirmed"}:
        if graded_rows is None and not _record_items(db, record.id):
            raise TeachingError("请先录入至少一道题的批改结果", 400)
        if has_ungraded:
            raise TeachingError("还有解答题未人工评分，无法标记为已复核或已确认", 400)
    elif "status" not in payload and graded_rows is not None and has_ungraded:
        if record.status in {"reviewed", "confirmed"}:
            target_status = "draft"

    record.student_id = new_student_id
    record.student_no = new_student_no
    record.student_name = new_student_name
    record.class_id = new_class_id
    if graded_rows is not None:
        _replace_record_items(db, user, record, graded_rows)
    record.status = target_status
    if "note" in payload and payload["note"] is not None:
        record.note = _clean_text(payload["note"])
    record.updated_at = utcnow()
    db.commit()
    db.refresh(record)
    return _record_dict(db, record, paper=paper, questions=questions)


def confirm_grading_records(
    db: Session,
    *,
    user: User,
    paper_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    records = list(
        db.scalars(
            select(GradingRecord)
            .where(
                GradingRecord.owner_id == user.id,
                GradingRecord.paper_id == paper.id,
            )
            .order_by(GradingRecord.student_no, GradingRecord.student_name, GradingRecord.id)
        ).all()
    )
    record_map = {record.id: record for record in records}
    raw_ids = payload.get("record_ids") or []
    requested = [_clean_text(item) for item in raw_ids if _clean_text(item)]
    if requested:
        missing = [record_id for record_id in requested if record_id not in record_map]
        if missing:
            raise TeachingError("部分批改记录不存在或不属于当前试卷", 404)
        targets = [record_map[record_id] for record_id in requested]
    else:
        targets = [record for record in records if record.status in {"draft", "reviewed"}]

    confirmed_count = 0
    skipped: list[dict[str, Any]] = []
    for record in targets:
        if record.status == "confirmed":
            skipped.append(
                {
                    "record_id": record.id,
                    "student_name": record.student_name,
                    "reason": "已是确认状态",
                }
            )
            continue
        items = _record_items(db, record.id)
        if not items:
            skipped.append(
                {
                    "record_id": record.id,
                    "student_name": record.student_name,
                    "reason": "尚未录入批改",
                }
            )
            continue
        ungraded_count = sum(1 for item in items if item.needs_grading)
        if ungraded_count > 0:
            skipped.append(
                {
                    "record_id": record.id,
                    "student_name": record.student_name,
                    "reason": f"还有 {ungraded_count} 道题待人工评分",
                }
            )
            continue
        record.status = "confirmed"
        record.updated_at = utcnow()
        confirmed_count += 1
    db.commit()
    return {
        "paper_id": paper.id,
        "confirmed_count": confirmed_count,
        "skipped_count": len(skipped),
        "skipped": skipped,
        "message": f"已确认 {confirmed_count} 份批改，跳过 {len(skipped)} 份",
    }


def get_grading_workbench(
    db: Session,
    *,
    user: User,
    paper_id: str,
) -> dict[str, Any]:
    paper = _paper_or_404(db, user, paper_id)
    questions = _paper_questions(db, paper.id)
    records = list(
        db.scalars(
            select(GradingRecord)
            .where(
                GradingRecord.owner_id == user.id,
                GradingRecord.paper_id == paper.id,
            )
            .order_by(GradingRecord.created_at, GradingRecord.id)
        ).all()
    )
    items_by_record: dict[str, list[GradingItem]] = {}
    if records:
        all_items = db.scalars(
            select(GradingItem).where(
                GradingItem.record_id.in_([record.id for record in records])
            )
        ).all()
        for item in all_items:
            items_by_record.setdefault(item.record_id, []).append(item)

    roster: list[Student] = []
    if paper.class_id:
        roster = list(
            db.scalars(
                select(Student)
                .where(
                    Student.owner_id == user.id,
                    Student.class_id == paper.class_id,
                    Student.deleted_at.is_(None),
                )
                .order_by(Student.student_no, Student.name, Student.id)
            ).all()
        )

    roster_by_id = {student.id: student for student in roster}
    by_no = {student.student_no: student for student in roster if student.student_no}
    name_counts: dict[str, int] = {}
    for student in roster:
        name_counts[student.name] = name_counts.get(student.name, 0) + 1
    by_unique_name = {
        student.name: student
        for student in roster
        if name_counts.get(student.name) == 1
    }

    status_priority = {"confirmed": 3, "reviewed": 2, "draft": 1}

    def _priority(record: GradingRecord) -> tuple[int, str]:
        updated = record.updated_at.isoformat() if record.updated_at else ""
        return (status_priority.get(record.status, 0), updated)

    best_by_student: dict[str, GradingRecord] = {}
    duplicate_records: list[GradingRecord] = []
    unmatched_records: list[GradingRecord] = []
    for record in records:
        target: Student | None = None
        if record.student_id and record.student_id in roster_by_id:
            target = roster_by_id[record.student_id]
        elif record.student_no and record.student_no in by_no:
            target = by_no[record.student_no]
        elif record.student_name and record.student_name in by_unique_name:
            target = by_unique_name[record.student_name]
        if target is None:
            unmatched_records.append(record)
            continue
        current = best_by_student.get(target.id)
        if current is None:
            best_by_student[target.id] = record
        elif _priority(record) > _priority(current):
            duplicate_records.append(current)
            best_by_student[target.id] = record
        else:
            duplicate_records.append(record)

    student_rows: list[dict[str, Any]] = []
    for student in roster:
        record = best_by_student.get(student.id)
        if record is None:
            student_rows.append(
                {
                    "student_id": student.id,
                    "student_no": student.student_no,
                    "student_name": student.name,
                    "record_id": None,
                    "status": "ungraded",
                    "source": None,
                    "total_score": None,
                    "wrong_count": 0,
                    "needs_grading_count": 0,
                    "updated_at": None,
                }
            )
            continue
        items = items_by_record.get(record.id, [])
        student_rows.append(
            {
                "student_id": student.id,
                "student_no": student.student_no,
                "student_name": student.name,
                "record_id": record.id,
                "status": record.status,
                "source": record.source,
                "total_score": record.total_score,
                "wrong_count": sum(1 for item in items if item.is_wrong),
                "needs_grading_count": sum(1 for item in items if item.needs_grading),
                "updated_at": record.updated_at,
            }
        )

    def _pending_reason(record: GradingRecord) -> str:
        if not paper.class_id:
            return "试卷未关联班级，无法核对名册"
        if not record.student_id and not record.student_name:
            return "学生未识别"
        if record.student_id and record.student_id not in roster_by_id:
            return "学生不在本班名册"
        return "名册中未找到对应学生"

    duplicate_ids = {record.id for record in duplicate_records}
    pending_rows: list[dict[str, Any]] = []
    for record in [*unmatched_records, *duplicate_records]:
        summary_row = _record_summary(record, items_by_record.get(record.id, []))
        summary_row["reason"] = (
            "该学生存在重复批改记录" if record.id in duplicate_ids else _pending_reason(record)
        )
        pending_rows.append(summary_row)

    status_counts = {"draft": 0, "reviewed": 0, "confirmed": 0}
    for row in student_rows:
        if row["status"] in status_counts:
            status_counts[row["status"]] += 1
    graded_count = sum(1 for row in student_rows if row["record_id"])
    summary = {
        "total_students": len(roster),
        "graded": graded_count,
        "ungraded": len(roster) - graded_count,
        **status_counts,
        "pending_count": len(pending_rows),
        "needs_review_count": (
            status_counts["draft"]
            + status_counts["reviewed"]
            + len(pending_rows)
        ),
        "all_confirmed": (
            len(roster) > 0
            and graded_count == len(roster)
            and status_counts["confirmed"] == len(roster)
            and not pending_rows
        ),
        "ready_for_import": any(record.status == "confirmed" for record in records),
    }
    return {
        "paper": _paper_dict(db, paper, question_count=len(questions)),
        "questions": [_question_dict(question) for question in questions],
        "students": student_rows,
        "pending_records": pending_rows,
        "summary": summary,
    }


def _find_exam_score_row(
    rows: list[ExamScore],
    *,
    student_id: str | None,
    student_no: str,
    student_name: str,
) -> ExamScore | None:
    if student_id:
        for row in rows:
            if row.student_id == student_id:
                return row
    if student_no:
        for row in rows:
            if row.student_no == student_no:
                return row
    if student_name:
        matches = [
            row
            for row in rows
            if row.student_name == student_name and not row.student_id
        ]
        if len(matches) == 1:
            return matches[0]
    return None


def import_to_exam(
    db: Session,
    *,
    user: User,
    paper_id: str,
    exam_id: str | None = None,
) -> dict[str, Any]:
    """把已确认的批改记录一键导入考试成绩；未确认记录不进入正式成绩。"""

    paper = _paper_or_404(db, user, paper_id)
    if paper.exam_id and exam_id and exam_id != paper.exam_id:
        raise TeachingError("选择的考试与试卷已关联的考试不一致", 400)
    target_exam_id = exam_id or paper.exam_id
    if not target_exam_id:
        raise TeachingError("试卷未关联考试，请先选择或创建考试", 400)
    exam = db.get(Exam, target_exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("考试不存在", 404)
    if paper.class_id and exam.class_id and paper.class_id != exam.class_id:
        raise TeachingError("试卷与考试不属于同一班级", 400)
    if abs(float(exam.full_score) - float(paper.full_score)) > 0.005:
        raise TeachingError("试卷满分与考试满分不一致，请先调整后再导入", 400)

    records = list(
        db.scalars(
            select(GradingRecord)
            .where(
                GradingRecord.owner_id == user.id,
                GradingRecord.paper_id == paper.id,
            )
            .order_by(GradingRecord.student_no, GradingRecord.student_name, GradingRecord.id)
        ).all()
    )
    confirmed = [record for record in records if record.status == "confirmed"]
    if not confirmed:
        raise TeachingError("还没有已确认的批改记录，无法导入成绩", 400)
    if any(not _clean_text(record.student_name) for record in confirmed):
        raise TeachingError("已确认的批改记录中有学生姓名为空，请先在批改台补齐", 400)

    existing_rows = list(
        db.scalars(
            select(ExamScore).where(
                ExamScore.owner_id == user.id,
                ExamScore.exam_id == exam.id,
            )
        ).all()
    )
    created_count = 0
    updated_count = 0
    represented: set[str] = set()
    for record in confirmed:
        row = _find_exam_score_row(
            existing_rows,
            student_id=record.student_id,
            student_no=record.student_no,
            student_name=record.student_name,
        )
        if row is None:
            row = ExamScore(
                owner_id=user.id,
                exam_id=exam.id,
                student_id=record.student_id,
                student_no=record.student_no,
                student_name=record.student_name,
                score=record.total_score,
                status="recorded",
                source="grading",
            )
            db.add(row)
            existing_rows.append(row)
            created_count += 1
        else:
            row.student_id = record.student_id or row.student_id
            row.student_no = record.student_no or row.student_no
            row.student_name = record.student_name or row.student_name
            row.score = record.total_score
            row.status = "recorded"
            row.source = "grading"
            row.updated_at = utcnow()
            updated_count += 1
        if record.student_id:
            represented.add(record.student_id)
        elif row.student_id:
            represented.add(row.student_id)

    if exam.class_id:
        roster = list(
            db.scalars(
                select(Student)
                .where(
                    Student.owner_id == user.id,
                    Student.class_id == exam.class_id,
                    Student.deleted_at.is_(None),
                )
                .order_by(Student.student_no, Student.name, Student.id)
            ).all()
        )
        for student in roster:
            if student.id in represented:
                continue
            row = next((item for item in existing_rows if item.student_id == student.id), None)
            if row is None and student.student_no:
                row = next(
                    (
                        item
                        for item in existing_rows
                        if item.student_no == student.student_no
                    ),
                    None,
                )
            if row is not None:
                if row.student_id is None:
                    row.student_id = student.id
                if row.score is None:
                    row.status = "missing"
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
                    source="grading",
                )
            )
            created_count += 1

    db.flush()
    all_rows = list(
        db.scalars(select(ExamScore).where(ExamScore.exam_id == exam.id)).all()
    )
    recorded_count = sum(1 for row in all_rows if row.score is not None)
    missing_count = sum(1 for row in all_rows if row.score is None)
    skipped = [record for record in records if record.status != "confirmed"]
    db.commit()
    return {
        "paper_id": paper.id,
        "exam_id": exam.id,
        "exam_name": exam.name,
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": len(skipped),
        "skipped_records": [
            {
                "record_id": record.id,
                "student_name": record.student_name,
                "status": record.status,
            }
            for record in skipped
        ],
        "recorded_count": recorded_count,
        "missing_count": missing_count,
        "message": (
            f"成绩导入完成：新增 {created_count} 条，更新 {updated_count} 条，"
            f"跳过未确认 {len(skipped)} 条；当前已录入 {recorded_count} 人，"
            f"未录入/缺考 {missing_count} 人。"
        ),
    }


def _assignment_submission_dict(submission: AssignmentSubmission) -> dict[str, Any]:
    return {
        "id": submission.id,
        "assignment_id": submission.assignment_id,
        "student_id": submission.student_id,
        "student_no": submission.student_no,
        "student_name": submission.student_name,
        "status": submission.status,
        "score": submission.score,
        "grading_record_id": submission.grading_record_id,
        "note": submission.note,
        "created_at": submission.created_at,
        "updated_at": submission.updated_at,
    }


def _find_submission(
    submissions: list[AssignmentSubmission],
    *,
    student_id: str | None,
    student_no: str,
    student_name: str,
) -> AssignmentSubmission | None:
    if student_id:
        for submission in submissions:
            if submission.student_id == student_id:
                return submission
    if student_no:
        for submission in submissions:
            if submission.student_no == student_no:
                return submission
    if student_name:
        matches = [
            submission
            for submission in submissions
            if submission.student_name == student_name and not submission.student_id
        ]
        if len(matches) == 1:
            return matches[0]
    return None


def _assignment_roster(
    db: Session,
    user: User,
    class_id: str | None,
) -> list[Student]:
    if not class_id:
        return []
    return list(
        db.scalars(
            select(Student)
            .where(
                Student.owner_id == user.id,
                Student.class_id == class_id,
                Student.deleted_at.is_(None),
            )
            .order_by(Student.student_no, Student.name, Student.id)
        ).all()
    )


def _sync_assignment_counts(
    db: Session,
    user: User,
    assignment: Assignment,
) -> tuple[int, int, int]:
    all_submissions = list(
        db.scalars(
            select(AssignmentSubmission).where(
                AssignmentSubmission.owner_id == user.id,
                AssignmentSubmission.assignment_id == assignment.id,
            )
        ).all()
    )
    total_students = len(_assignment_roster(db, user, assignment.class_id))
    submitted_count = sum(
        1 for submission in all_submissions if submission.status != "unsubmitted"
    )
    graded_count = sum(
        1
        for submission in all_submissions
        if submission.status in SUBMISSION_GRADED_STATUSES
    )
    if total_students > 0:
        submitted_count = min(submitted_count, total_students)
    graded_count = min(graded_count, submitted_count)
    assignment.submitted_count = submitted_count
    assignment.graded_count = graded_count
    assignment.updated_at = utcnow()
    return submitted_count, graded_count, total_students


def import_to_assignment(
    db: Session,
    *,
    user: User,
    paper_id: str,
    assignment_id: str | None = None,
) -> dict[str, Any]:
    """把已确认的批改记录一键导入作业登记，并生成未交名单。"""

    paper = _paper_or_404(db, user, paper_id)
    if paper.assignment_id and assignment_id and assignment_id != paper.assignment_id:
        raise TeachingError("选择的作业与试卷已关联的作业不一致", 400)
    target_assignment_id = assignment_id or paper.assignment_id
    if not target_assignment_id:
        raise TeachingError("试卷未关联作业，请先选择或创建作业", 400)
    assignment = db.get(Assignment, target_assignment_id)
    if assignment is None or assignment.owner_id != user.id:
        raise TeachingError("作业不存在", 404)
    if paper.class_id and assignment.class_id and paper.class_id != assignment.class_id:
        raise TeachingError("试卷与作业不属于同一班级", 400)

    records = list(
        db.scalars(
            select(GradingRecord)
            .where(
                GradingRecord.owner_id == user.id,
                GradingRecord.paper_id == paper.id,
            )
            .order_by(GradingRecord.student_no, GradingRecord.student_name, GradingRecord.id)
        ).all()
    )
    confirmed = [record for record in records if record.status == "confirmed"]
    if not confirmed:
        raise TeachingError("还没有已确认的批改记录，无法导入作业", 400)
    if any(not _clean_text(record.student_name) for record in confirmed):
        raise TeachingError("已确认的批改记录中有学生姓名为空，请先在批改台补齐", 400)

    existing_submissions = list(
        db.scalars(
            select(AssignmentSubmission).where(
                AssignmentSubmission.owner_id == user.id,
                AssignmentSubmission.assignment_id == assignment.id,
            )
        ).all()
    )
    created_count = 0
    updated_count = 0
    represented: set[str] = set()
    for record in confirmed:
        submission = _find_submission(
            existing_submissions,
            student_id=record.student_id,
            student_no=record.student_no,
            student_name=record.student_name,
        )
        if submission is None:
            submission = AssignmentSubmission(
                owner_id=user.id,
                assignment_id=assignment.id,
                student_id=record.student_id,
                student_no=record.student_no,
                student_name=record.student_name,
                status="graded",
                score=record.total_score,
                grading_record_id=record.id,
            )
            db.add(submission)
            existing_submissions.append(submission)
            created_count += 1
        else:
            submission.student_id = record.student_id or submission.student_id
            submission.student_no = record.student_no or submission.student_no
            submission.student_name = record.student_name or submission.student_name
            submission.status = "graded"
            submission.score = record.total_score
            submission.grading_record_id = record.id
            submission.updated_at = utcnow()
            updated_count += 1
        if submission.student_id:
            represented.add(submission.student_id)

    roster = _assignment_roster(db, user, assignment.class_id)
    for student in roster:
        if student.id in represented:
            continue
        submission = next(
            (
                item
                for item in existing_submissions
                if item.student_id == student.id
            ),
            None,
        )
        if submission is None and student.student_no:
            submission = next(
                (
                    item
                    for item in existing_submissions
                    if item.student_no == student.student_no
                ),
                None,
            )
        if submission is not None:
            if submission.student_id is None:
                submission.student_id = student.id
            continue
        db.add(
            AssignmentSubmission(
                owner_id=user.id,
                assignment_id=assignment.id,
                student_id=student.id,
                student_no=student.student_no,
                student_name=student.name,
                status="unsubmitted",
                score=None,
            )
        )
        created_count += 1

    db.flush()
    submitted_count, graded_count, _ = _sync_assignment_counts(
        db,
        user,
        assignment,
    )
    if assignment.status in {"assigned", "collecting"} and submitted_count > 0:
        assignment.status = "grading"
    all_submissions = list(
        db.scalars(
            select(AssignmentSubmission)
            .where(
                AssignmentSubmission.owner_id == user.id,
                AssignmentSubmission.assignment_id == assignment.id,
            )
            .order_by(AssignmentSubmission.student_no, AssignmentSubmission.student_name, AssignmentSubmission.id)
        ).all()
    )
    unsubmitted = [
        {
            "student_id": submission.student_id,
            "student_no": submission.student_no,
            "student_name": submission.student_name,
        }
        for submission in all_submissions
        if submission.status == "unsubmitted"
    ]
    skipped = [record for record in records if record.status != "confirmed"]
    db.commit()
    return {
        "paper_id": paper.id,
        "assignment_id": assignment.id,
        "assignment_title": assignment.title,
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": len(skipped),
        "skipped_records": [
            {
                "record_id": record.id,
                "student_name": record.student_name,
                "status": record.status,
            }
            for record in skipped
        ],
        "submitted_count": submitted_count,
        "graded_count": graded_count,
        "unsubmitted_count": len(unsubmitted),
        "unsubmitted_students": unsubmitted,
        "message": (
            f"作业导入完成：新增 {created_count} 条，更新 {updated_count} 条，"
            f"跳过未确认 {len(skipped)} 条；已提交 {submitted_count} 人，"
            f"已批改 {graded_count} 人，未交 {len(unsubmitted)} 人。"
        ),
    }


def list_assignment_submissions(
    db: Session,
    *,
    user: User,
    assignment_id: str,
) -> dict[str, Any]:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or assignment.owner_id != user.id:
        raise TeachingError("作业不存在", 404)
    submissions = list(
        db.scalars(
            select(AssignmentSubmission)
            .where(
                AssignmentSubmission.owner_id == user.id,
                AssignmentSubmission.assignment_id == assignment.id,
            )
            .order_by(AssignmentSubmission.student_no, AssignmentSubmission.student_name, AssignmentSubmission.id)
        ).all()
    )
    total_students = len(_assignment_roster(db, user, assignment.class_id)) or len(submissions)
    summary = {
        "total_students": total_students,
        "submitted_count": sum(
            1 for submission in submissions if submission.status != "unsubmitted"
        ),
        "graded_count": sum(
            1
            for submission in submissions
            if submission.status in SUBMISSION_GRADED_STATUSES
        ),
        "unsubmitted_count": sum(
            1 for submission in submissions if submission.status == "unsubmitted"
        ),
        "excellent_count": sum(
            1 for submission in submissions if submission.status == "excellent"
        ),
        "needs_correction_count": sum(
            1
            for submission in submissions
            if submission.status == "needs_correction"
        ),
    }
    return {
        "assignment_id": assignment.id,
        "assignment_title": assignment.title,
        "summary": summary,
        "items": [_assignment_submission_dict(item) for item in submissions],
    }


def update_assignment_submission(
    db: Session,
    *,
    user: User,
    assignment_id: str,
    submission_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or assignment.owner_id != user.id:
        raise TeachingError("作业不存在", 404)
    submission = db.get(AssignmentSubmission, submission_id)
    if (
        submission is None
        or submission.owner_id != user.id
        or submission.assignment_id != assignment.id
    ):
        raise TeachingError("作业提交记录不存在", 404)
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in SUBMISSION_STATUSES:
            raise TeachingError("作业提交状态不正确", 400)
        submission.status = payload["status"]
    if "score" in payload:
        raw_score = payload["score"]
        submission.score = (
            None if raw_score is None else round(float(raw_score) + 1e-9, 2)
        )
    if submission.status == "unsubmitted":
        submission.score = None
    if "note" in payload and payload["note"] is not None:
        submission.note = _clean_text(payload["note"])
    submission.updated_at = utcnow()
    db.flush()
    _sync_assignment_counts(db, user, assignment)
    db.commit()
    db.refresh(submission)
    return _assignment_submission_dict(submission)
