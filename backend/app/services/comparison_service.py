"""S9-4 汇总对比服务：考试汇总、平行班对比、历次趋势与学生画像。"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssessmentPaper,
    AssessmentQuestion,
    Assignment,
    AssignmentSubmission,
    Exam,
    ExamScore,
    GradingItem,
    GradingRecord,
    LearningReport,
    SchoolClass,
    Student,
    User,
)
from app.services.comparison_engine import (
    assign_ranks,
    build_sample_warning,
    compute_score_stats,
    percent,
)
from app.services.errors import TeachingError

FORMAL_RECORD_STATUSES = ("reviewed", "confirmed")


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _class_name(db: Session, class_id: str | None) -> str | None:
    if not class_id:
        return None
    school_class = db.get(SchoolClass, class_id)
    return school_class.name if school_class is not None else None


def _exam_or_404(db: Session, user: User, exam_id: str | None) -> Exam:
    if not exam_id:
        raise TeachingError("请选择考试", 400)
    exam = db.get(Exam, exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("考试记录不存在", 404)
    return exam


def _student_or_404(db: Session, user: User, student_id: str) -> Student:
    student = db.get(Student, student_id)
    if student is None or student.owner_id != user.id or student.deleted_at is not None:
        raise TeachingError("学生不存在", 404)
    return student


def _exam_scores(db: Session, exam_id: str) -> list[ExamScore]:
    rows = list(
        db.scalars(
            select(ExamScore)
            .where(ExamScore.exam_id == exam_id)
            .order_by(ExamScore.student_no, ExamScore.student_name, ExamScore.id)
        ).all()
    )
    return sorted(rows, key=lambda item: (item.student_no or "~", item.student_name, item.id))


def _score_values(rows: list[ExamScore]) -> list[float | None]:
    return [
        None if row.status == "missing" else row.score
        for row in rows
    ]


def _paper_for_exam(db: Session, user: User, exam: Exam) -> AssessmentPaper | None:
    papers = list(
        db.scalars(
            select(AssessmentPaper).where(
                AssessmentPaper.owner_id == user.id,
                AssessmentPaper.exam_id == exam.id,
            )
        ).all()
    )
    if not papers:
        return None
    papers.sort(
        key=lambda item: (
            0 if exam.class_id and item.class_id == exam.class_id else 1,
            -item.paper_date.toordinal(),
            -item.created_at.timestamp(),
            item.id,
        )
    )
    return papers[0]


def _json_strings(raw: str | None) -> list[str]:
    import json

    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [_clean_text(item) for item in data if _clean_text(item)]


def _item_scores_for_paper(
    db: Session,
    user: User,
    paper: AssessmentPaper,
) -> list[dict[str, Any]]:
    questions = list(
        db.scalars(
            select(AssessmentQuestion)
            .where(
                AssessmentQuestion.owner_id == user.id,
                AssessmentQuestion.paper_id == paper.id,
            )
            .order_by(AssessmentQuestion.sequence, AssessmentQuestion.id)
        ).all()
    )
    rows = db.execute(
        select(GradingItem, GradingRecord)
        .join(GradingRecord, GradingRecord.id == GradingItem.record_id)
        .where(
            GradingItem.owner_id == user.id,
            GradingRecord.owner_id == user.id,
            GradingRecord.paper_id == paper.id,
            GradingRecord.status.in_(FORMAL_RECORD_STATUSES),
            GradingItem.needs_grading.is_(False),
        )
    ).all()
    grouped: dict[str, list[GradingItem]] = defaultdict(list)
    for item, _record in rows:
        grouped[item.question_id].append(item)

    result: list[dict[str, Any]] = []
    for question in questions:
        items = grouped.get(question.id, [])
        attempts = len(items)
        if attempts:
            score_sum = sum(float(item.score) for item in items)
            full_sum = sum(float(item.full_score) for item in items)
            if full_sum <= 0:
                full_sum = float(question.score) * attempts
            wrong_count = sum(1 for item in items if item.is_wrong)
            average_score = round(score_sum / attempts, 2)
            score_rate = percent(score_sum, full_sum)
            wrong_rate = percent(wrong_count, attempts)
        else:
            continue
        result.append(
            {
                "question_id": question.id,
                "question_no": question.question_no or str(question.sequence),
                "question_type": question.question_type,
                "prompt": question.prompt,
                "full_score": float(question.score),
                "attempts": attempts,
                "average_score": average_score,
                "score_rate": score_rate,
                "wrong_rate": wrong_rate,
            }
        )
    return result


def _summary_for_exam(
    db: Session,
    user: User,
    exam: Exam,
    *,
    include_items: bool = True,
) -> dict[str, Any]:
    rows = _exam_scores(db, exam.id)
    stats = compute_score_stats(
        _score_values(rows),
        full_score=float(exam.full_score),
        pass_score=float(exam.pass_score),
    )
    paper = _paper_for_exam(db, user, exam)
    item_scores = _item_scores_for_paper(db, user, paper) if paper and include_items else []
    return {
        "exam_id": exam.id,
        "exam_name": exam.name,
        "subject_name": exam.subject_name,
        "exam_date": exam.exam_date,
        "class_id": exam.class_id,
        "class_name": _class_name(db, exam.class_id),
        "full_score": float(exam.full_score),
        "pass_score": float(exam.pass_score),
        **stats,
        "item_scores": item_scores,
        "has_paper": paper is not None,
        "paper_id": paper.id if paper is not None else None,
        "paper_title": paper.title if paper is not None else None,
    }


def _comparison_group(db: Session, user: User, exam: Exam) -> dict[str, Any]:
    exams = list(
        db.scalars(
            select(Exam).where(
                Exam.owner_id == user.id,
                Exam.name == exam.name,
                Exam.subject_name == exam.subject_name,
                Exam.exam_date == exam.exam_date,
            )
        ).all()
    )
    if not any(item.id == exam.id for item in exams):
        exams.append(exam)
    rows: list[dict[str, Any]] = []
    for item in exams:
        summary = _summary_for_exam(db, user, item, include_items=False)
        rows.append(
            {
                "exam_id": item.id,
                "class_id": item.class_id,
                "class_name": summary["class_name"] or "未命名班级",
                "is_current": item.id == exam.id,
                "score_total": summary["score_total"],
                "recorded_count": summary["recorded_count"],
                "missing_count": summary["missing_count"],
                "average": summary["average"],
                "average_score_rate": summary["average_score_rate"],
                "pass_rate": summary["pass_rate"],
                "excellent_rate": summary["excellent_rate"],
                "low_rate": summary["low_rate"],
                "std_dev": summary["std_dev"],
                "sample_warning": build_sample_warning(
                    summary["recorded_count"],
                    summary["missing_count"],
                ),
            }
        )
    ranked = assign_ranks(rows, value_key="average")
    warnings: list[str] = []
    if len(ranked) <= 1:
        warnings.append("暂无同次考试的其他班级，可创建同名同日期考试后进行对比")
    else:
        if any(item["recorded_count"] < 10 for item in ranked):
            warnings.append("部分班级样本较少，请谨慎解读班级差异")
        if any(item["missing_count"] > item["recorded_count"] for item in ranked):
            warnings.append("部分班级未录入/缺考人数较多")
    return {
        "exam_name": exam.name,
        "exam_date": exam.exam_date,
        "subject_name": exam.subject_name,
        "full_score": float(exam.full_score),
        "pass_score": float(exam.pass_score),
        "class_count": len(ranked),
        "sample_warning": "；".join(warnings),
        "rows": ranked,
    }


def _previous_exam(db: Session, user: User, exam: Exam) -> Exam | None:
    if not exam.class_id:
        return None
    return db.scalars(
        select(Exam)
        .where(
            Exam.owner_id == user.id,
            Exam.class_id == exam.class_id,
            Exam.subject_name == exam.subject_name,
            Exam.exam_date < exam.exam_date,
        )
        .order_by(Exam.exam_date.desc(), Exam.created_at.desc())
    ).first()


def _rank_map(rows: list[ExamScore]) -> dict[str, int]:
    recorded = [
        row
        for row in rows
        if row.status != "missing" and row.score is not None
    ]
    recorded.sort(key=lambda row: (-float(row.score), row.student_no or "~", row.student_name, row.id))
    result: dict[str, int] = {}
    last_score: float | None = None
    last_rank = 0
    for position, row in enumerate(recorded, start=1):
        numeric = float(row.score)
        if last_score is not None and abs(numeric - last_score) < 0.005:
            rank = last_rank
        else:
            rank = position
            last_score = numeric
            last_rank = position
        if row.student_id:
            result[f"id:{row.student_id}"] = rank
        if row.student_no:
            result[f"no:{row.student_no}"] = rank
        if row.student_name:
            result[f"name:{row.student_name}"] = rank
    return result


def _student_lookup_key(row: ExamScore) -> list[str]:
    keys: list[str] = []
    if row.student_id:
        keys.append(f"id:{row.student_id}")
    if row.student_no:
        keys.append(f"no:{row.student_no}")
    if row.student_name:
        keys.append(f"name:{row.student_name}")
    return keys


def _students_overview(db: Session, user: User, exam: Exam) -> list[dict[str, Any]]:
    rows = _exam_scores(db, exam.id)
    ranks = _rank_map(rows)
    previous_exam = _previous_exam(db, user, exam)
    previous_rows = _exam_scores(db, previous_exam.id) if previous_exam is not None else []
    previous_ranks = _rank_map(previous_rows)
    previous_by_key: dict[str, ExamScore] = {}
    for row in previous_rows:
        for key in _student_lookup_key(row):
            previous_by_key[key] = row

    items: list[dict[str, Any]] = []
    for row in rows:
        current_rank = next((ranks[key] for key in _student_lookup_key(row) if key in ranks), None)
        previous = next(
            (previous_by_key[key] for key in _student_lookup_key(row) if key in previous_by_key),
            None,
        )
        previous_rank = None
        if previous is not None:
            previous_rank = next(
                (previous_ranks[key] for key in _student_lookup_key(previous) if key in previous_ranks),
                None,
            )
        score = None if row.status == "missing" else row.score
        score_rate = percent(score, exam.full_score) if score is not None else None
        previous_score_rate = None
        if previous is not None and previous.status != "missing" and previous.score is not None:
            previous_score_rate = percent(previous.score, previous_exam.full_score)
        score_rate_change = None
        if score_rate is not None and previous_score_rate is not None:
            score_rate_change = round(score_rate - previous_score_rate, 1)
        rank_change = None
        if current_rank is not None and previous_rank is not None:
            rank_change = previous_rank - current_rank
        items.append(
            {
                "student_id": row.student_id,
                "student_no": row.student_no,
                "student_name": row.student_name,
                "score": score,
                "score_rate": score_rate,
                "status": "missing" if row.status == "missing" or row.score is None else "recorded",
                "source": row.source,
                "rank": current_rank,
                "previous_exam_id": previous_exam.id if previous_exam is not None else None,
                "previous_exam_name": previous_exam.name if previous_exam is not None else None,
                "previous_score_rate": previous_score_rate,
                "score_rate_change": score_rate_change,
                "previous_rank": previous_rank,
                "rank_change": rank_change,
            }
        )
    items.sort(
        key=lambda item: (
            item["rank"] is None,
            item["rank"] or 0,
            item["student_no"] or "~",
            item["student_name"],
        )
    )
    return items


def _trend_for_exam(
    db: Session,
    user: User,
    exam: Exam,
    *,
    limit: int = 12,
) -> dict[str, Any]:
    query = select(Exam).where(
        Exam.owner_id == user.id,
        Exam.subject_name == exam.subject_name,
    )
    if exam.class_id:
        query = query.where(Exam.class_id == exam.class_id)
    else:
        query = query.where(Exam.id == exam.id)
    exams = list(
        db.scalars(
            query.order_by(Exam.exam_date.asc(), Exam.created_at.asc(), Exam.id.asc())
        ).all()
    )
    if limit > 0:
        exams = exams[-limit:]
    points: list[dict[str, Any]] = []
    for item in exams:
        summary = _summary_for_exam(db, user, item, include_items=False)
        group = _comparison_group(db, user, item)
        current_row = next(
            (row for row in group["rows"] if row["exam_id"] == item.id),
            None,
        )
        points.append(
            {
                "exam_id": item.id,
                "exam_name": item.name,
                "exam_date": item.exam_date,
                "full_score": float(item.full_score),
                "recorded_count": summary["recorded_count"],
                "missing_count": summary["missing_count"],
                "average": summary["average"],
                "average_score_rate": summary["average_score_rate"],
                "pass_rate": summary["pass_rate"],
                "excellent_rate": summary["excellent_rate"],
                "low_rate": summary["low_rate"],
                "std_dev": summary["std_dev"],
                "class_rank": current_row["rank"] if current_row else None,
                "class_count": group["class_count"],
            }
        )
    return {
        "class_id": exam.class_id,
        "class_name": _class_name(db, exam.class_id),
        "subject_name": exam.subject_name,
        "points": points,
    }


def build_exam_overview(
    db: Session,
    *,
    user: User,
    exam_id: str,
    trend_limit: int = 12,
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    return {
        "summary": _summary_for_exam(db, user, exam),
        "classes": _comparison_group(db, user, exam),
        "trends": _trend_for_exam(db, user, exam, limit=trend_limit),
        "students": _students_overview(db, user, exam),
    }


def _formal_items_for_student(
    db: Session,
    user: User,
    student: Student,
    *,
    paper_id: str | None = None,
    subject_name: str | None = None,
    wrong_only: bool = False,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    stmt = (
        select(GradingItem, GradingRecord, AssessmentPaper, AssessmentQuestion, Exam)
        .join(GradingRecord, GradingRecord.id == GradingItem.record_id)
        .join(AssessmentPaper, AssessmentPaper.id == GradingRecord.paper_id)
        .join(AssessmentQuestion, AssessmentQuestion.id == GradingItem.question_id)
        .outerjoin(Exam, Exam.id == AssessmentPaper.exam_id)
        .where(
            GradingItem.owner_id == user.id,
            GradingRecord.owner_id == user.id,
            AssessmentPaper.owner_id == user.id,
            GradingRecord.status.in_(FORMAL_RECORD_STATUSES),
            GradingItem.needs_grading.is_(False),
            (
                (GradingRecord.student_id == student.id)
                | (
                    GradingRecord.student_id.is_(None)
                    & (GradingRecord.student_no == student.student_no)
                    & (GradingRecord.student_name == student.name)
                )
            ),
        )
    )
    if paper_id:
        stmt = stmt.where(GradingRecord.paper_id == paper_id)
    if subject_name:
        stmt = stmt.where(AssessmentPaper.subject_name == subject_name)
    if wrong_only:
        stmt = stmt.where(GradingItem.is_wrong.is_(True))
    rows = db.execute(
        stmt.order_by(
            AssessmentPaper.paper_date.desc(),
            AssessmentPaper.id,
            AssessmentQuestion.sequence,
            GradingItem.id,
        )
    ).all()
    result: list[dict[str, Any]] = []
    for item, _record, paper, question, linked_exam in rows:
        result.append(
            {
                "question_id": question.id,
                "paper_id": paper.id,
                "paper_title": paper.title,
                "paper_date": paper.paper_date,
                "paper_type": paper.paper_type,
                "exam_id": paper.exam_id,
                "exam_name": linked_exam.name if linked_exam is not None else None,
                "question_no": question.question_no or str(question.sequence),
                "question_type": question.question_type,
                "prompt": question.prompt,
                "full_score": float(item.full_score),
                "score": float(item.score),
                "score_rate": percent(item.score, item.full_score),
                "is_wrong": bool(item.is_wrong),
                "is_blank": bool(item.is_blank),
                "knowledge_points": _json_strings(question.knowledge_points_json),
            }
        )
        if limit is not None and len(result) >= limit:
            break
    return result


def _student_exam_history(
    db: Session,
    user: User,
    student: Student,
    *,
    subject_name: str | None,
) -> list[dict[str, Any]]:
    stmt = (
        select(ExamScore, Exam)
        .join(Exam, Exam.id == ExamScore.exam_id)
        .where(
            ExamScore.owner_id == user.id,
            Exam.owner_id == user.id,
            (
                (ExamScore.student_id == student.id)
                | (
                    ExamScore.student_id.is_(None)
                    & (ExamScore.student_no == student.student_no)
                    & (ExamScore.student_name == student.name)
                )
            ),
        )
    )
    if subject_name:
        stmt = stmt.where(Exam.subject_name == subject_name)
    rows = db.execute(
        stmt.order_by(Exam.exam_date.asc(), Exam.created_at.asc(), Exam.id.asc())
    ).all()
    points: list[dict[str, Any]] = []
    previous_rate: float | None = None
    previous_rank: int | None = None
    for score_row, exam in rows:
        all_scores = _exam_scores(db, exam.id)
        recorded = [row for row in all_scores if row.status != "missing" and row.score is not None]
        class_average = (
            round(sum(float(row.score) for row in recorded) / len(recorded), 1)
            if recorded
            else None
        )
        ranks = _rank_map(all_scores)
        rank = next(
            (ranks[key] for key in _student_lookup_key(score_row) if key in ranks),
            None,
        )
        score = None if score_row.status == "missing" else score_row.score
        score_rate = percent(score, exam.full_score) if score is not None else None
        rate_change = None
        if score_rate is not None and previous_rate is not None:
            rate_change = round(score_rate - previous_rate, 1)
        rank_change = None
        if rank is not None and previous_rank is not None:
            rank_change = previous_rank - rank
        points.append(
            {
                "exam_id": exam.id,
                "exam_name": exam.name,
                "exam_date": exam.exam_date,
                "full_score": float(exam.full_score),
                "score": score,
                "score_rate": score_rate,
                "class_average": class_average,
                "class_rank": rank,
                "class_size": len(recorded),
                "status": "missing" if score is None else "recorded",
                "score_rate_change": rate_change,
                "rank_change": rank_change,
            }
        )
        if score_rate is not None:
            previous_rate = score_rate
        if rank is not None:
            previous_rank = rank
    return points


def _student_homework(
    db: Session,
    user: User,
    student: Student,
    *,
    subject_name: str | None,
    limit: int | None = 20,
) -> list[dict[str, Any]]:
    stmt = (
        select(AssignmentSubmission, Assignment)
        .join(Assignment, Assignment.id == AssignmentSubmission.assignment_id)
        .where(
            AssignmentSubmission.owner_id == user.id,
            Assignment.owner_id == user.id,
            (
                (AssignmentSubmission.student_id == student.id)
                | (
                    AssignmentSubmission.student_id.is_(None)
                    & (AssignmentSubmission.student_no == student.student_no)
                    & (AssignmentSubmission.student_name == student.name)
                )
            ),
        )
    )
    if subject_name:
        stmt = stmt.where(Assignment.subject_name == subject_name)
    rows = db.execute(
        stmt.order_by(Assignment.assigned_on.desc(), Assignment.created_at.desc(), Assignment.id.desc())
    ).all()
    result = [
        {
            "assignment_id": assignment.id,
            "assignment_title": assignment.title,
            "subject_name": assignment.subject_name,
            "assigned_on": assignment.assigned_on,
            "due_on": assignment.due_on,
            "status": submission.status,
            "score": submission.score,
            "note": submission.note,
        }
        for submission, assignment in (rows[:limit] if limit is not None else rows)
    ]
    return result


def build_student_profile(
    db: Session,
    *,
    user: User,
    student_id: str,
    subject_name: str | None = None,
) -> dict[str, Any]:
    student = _student_or_404(db, user, student_id)
    subject_name = _clean_text(subject_name, max_len=80) or None
    history = _student_exam_history(db, user, student, subject_name=subject_name)
    latest_exam = history[-1] if history else None
    latest_items: list[dict[str, Any]] = []
    if latest_exam is not None:
        exam = db.get(Exam, latest_exam["exam_id"])
        if exam is not None:
            paper = _paper_for_exam(db, user, exam)
            if paper is not None:
                latest_items = _formal_items_for_student(
                    db,
                    user,
                    student,
                    paper_id=paper.id,
                    subject_name=subject_name,
                )
    wrong_all = _formal_items_for_student(
        db,
        user,
        student,
        subject_name=subject_name,
        wrong_only=True,
    )
    wrong_questions = wrong_all[:30]
    homework_all = _student_homework(db, user, student, subject_name=subject_name, limit=None)
    homework = homework_all[:20]

    reports = list(
        db.scalars(
            select(LearningReport)
            .where(
                LearningReport.owner_id == user.id,
                LearningReport.student_id == student.id,
            )
            .order_by(LearningReport.updated_at.desc())
        ).all()
    )
    report: LearningReport | None = None
    if subject_name:
        for candidate in reports:
            if not candidate.exam_id:
                continue
            report_exam = db.get(Exam, candidate.exam_id)
            if report_exam is not None and report_exam.subject_name == subject_name:
                report = candidate
                break
    elif reports:
        report = reports[0]
    learning_report = (
        {
            "id": report.id,
            "exam_id": report.exam_id,
            "title": report.title,
            "content": report.content,
            "updated_at": report.updated_at,
        }
        if report is not None
        else None
    )

    scored_history = [point for point in history if point["score_rate"] is not None]
    average_score_rate = None
    if scored_history:
        average_score_rate = round(
            sum(float(point["score_rate"]) for point in scored_history) / len(scored_history),
            1,
        )
    trend_delta = None
    trend_label = "暂无趋势"
    if len(scored_history) >= 2:
        trend_delta = round(
            float(scored_history[-1]["score_rate"]) - float(scored_history[-2]["score_rate"]),
            1,
        )
        if trend_delta >= 1.0:
            trend_label = "进步"
        elif trend_delta <= -1.0:
            trend_label = "退步"
        else:
            trend_label = "持平"
    unsubmitted_count = sum(1 for item in homework_all if item["status"] == "unsubmitted")
    summary = {
        "subject_name": subject_name or "",
        "exam_count": len(history),
        "latest_score_rate": latest_exam["score_rate"] if latest_exam is not None else None,
        "average_score_rate": average_score_rate,
        "latest_class_rank": latest_exam["class_rank"] if latest_exam is not None else None,
        "latest_class_size": latest_exam["class_size"] if latest_exam is not None else 0,
        "homework_count": len(homework_all),
        "unsubmitted_count": unsubmitted_count,
        "wrong_count": len(wrong_all),
        "trend_label": trend_label,
        "trend_delta": trend_delta,
    }
    return {
        "student_id": student.id,
        "student_no": student.student_no,
        "student_name": student.name,
        "class_id": student.class_id,
        "class_name": _class_name(db, student.class_id),
        "exam_history": history,
        "latest_items": latest_items,
        "wrong_questions": wrong_questions,
        "homework": homework,
        "learning_report": learning_report,
        "summary": summary,
    }
