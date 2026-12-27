"""S9-5 关注与目标生服务：规则配置、关注名单计算与目标生管理。"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Exam,
    ExamScore,
    SchoolClass,
    Student,
    StudentAttentionRule,
    StudentTarget,
    User,
)
from app.services.attention_engine import (
    DEFAULT_ATTENTION_RULES,
    FLAG_LABELS,
    FLAG_ORDER,
    evaluate_attention,
)
from app.services.comparison_engine import EXCELLENT_RATIO, LOW_SCORE_RATIO, percent
from app.services.errors import TeachingError

RULE_FIELDS = tuple(DEFAULT_ATTENTION_RULES.keys())
TARGET_STATUSES = {"active", "paused", "achieved", "archived"}


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _clean_list(values: Any, *, max_len: int = 80) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_text(value, max_len=max_len)
        if text and text.lower() not in seen:
            seen.add(text.lower())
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


def _target_or_404(db: Session, user: User, target_id: str) -> StudentTarget:
    target = db.get(StudentTarget, target_id)
    if target is None or target.owner_id != user.id:
        raise TeachingError("目标生记录不存在", 404)
    return target


def _rules_dict(rule: StudentAttentionRule | None) -> dict[str, Any]:
    if rule is None:
        return {**DEFAULT_ATTENTION_RULES, "updated_at": None}
    return {
        "pass_band_percent": float(rule.pass_band_percent),
        "excellent_band_percent": float(rule.excellent_band_percent),
        "progress_rank_delta": int(rule.progress_rank_delta),
        "regress_rank_delta": int(rule.regress_rank_delta),
        "consecutive_regress_exams": int(rule.consecutive_regress_exams),
        "consecutive_regress_total": int(rule.consecutive_regress_total),
        "multi_fail_window": int(rule.multi_fail_window),
        "multi_fail_count": int(rule.multi_fail_count),
        "multi_subject_fail_count": int(rule.multi_subject_fail_count),
        "subject_bias_percent": float(rule.subject_bias_percent),
        "updated_at": rule.updated_at,
    }


def _rules_record(db: Session, user: User) -> StudentAttentionRule | None:
    return db.scalars(
        select(StudentAttentionRule).where(StudentAttentionRule.owner_id == user.id)
    ).first()


def get_attention_rules(db: Session, user: User) -> dict[str, Any]:
    return _rules_dict(_rules_record(db, user))


def update_attention_rules(
    db: Session,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    record = _rules_record(db, user)
    if record is None:
        record = StudentAttentionRule(
            owner_id=user.id,
            **{field: DEFAULT_ATTENTION_RULES[field] for field in RULE_FIELDS},
        )
        db.add(record)
    for field in RULE_FIELDS:
        if field in payload and payload[field] is not None:
            value = payload[field]
            if field in {"pass_band_percent", "excellent_band_percent", "subject_bias_percent"}:
                value = float(value)
            else:
                value = int(value)
            setattr(record, field, value)
    if int(record.multi_fail_count) > int(record.multi_fail_window):
        raise TeachingError("多次不及格次数不能大于观察考试次数", 400)
    db.commit()
    db.refresh(record)
    return _rules_dict(record)


def _validate_target_exam(
    db: Session,
    user: User,
    student: Student,
    exam_id: str | None,
) -> Exam | None:
    if not exam_id:
        return None
    exam = db.get(Exam, exam_id)
    if exam is None or exam.owner_id != user.id:
        raise TeachingError("目标考试不存在", 404)
    if exam.class_id and student.class_id and exam.class_id != student.class_id:
        raise TeachingError("目标考试与学生所在班级不一致", 400)
    return exam


def _derive_target_values(
    target_score: float | None,
    target_score_rate: float | None,
    exam: Exam | None,
    *,
    score_provided: bool,
    rate_provided: bool,
) -> tuple[float | None, float | None]:
    if exam is None or exam.full_score <= 0:
        return target_score, target_score_rate
    if target_score is not None and target_score > exam.full_score + 1e-6:
        raise TeachingError(f"目标分数不能超过考试满分 {exam.full_score:g}", 400)
    if score_provided and not rate_provided and target_score is not None:
        target_score_rate = round(float(target_score) / float(exam.full_score) * 100, 1)
    elif rate_provided and not score_provided and target_score_rate is not None:
        target_score = round(float(exam.full_score) * float(target_score_rate) / 100, 1)
    return target_score, target_score_rate


def _target_dict(
    db: Session,
    target: StudentTarget,
    *,
    student: Student | None = None,
    exam: Exam | None = None,
    exam_map: dict[str, Exam] | None = None,
) -> dict[str, Any]:
    if student is None:
        student = db.get(Student, target.student_id)
    target_exam: Exam | None = exam
    if target_exam is None and target.target_exam_id:
        if exam_map and target.target_exam_id in exam_map:
            target_exam = exam_map[target.target_exam_id]
        else:
            target_exam = db.get(Exam, target.target_exam_id)
    return {
        "id": target.id,
        "student_id": target.student_id,
        "student_no": student.student_no if student is not None else "",
        "student_name": student.name if student is not None else "",
        "class_id": target.class_id,
        "class_name": _class_name(db, target.class_id),
        "subject_name": target.subject_name,
        "category": target.category,
        "target_exam_id": target.target_exam_id,
        "target_exam_name": target_exam.name if target_exam is not None else None,
        "target_score": target.target_score,
        "target_score_rate": target.target_score_rate,
        "focus_subjects": _json_strings(target.focus_subjects_json),
        "focus_points": target.focus_points,
        "follow_up_cycle": target.follow_up_cycle,
        "next_follow_up_on": target.next_follow_up_on,
        "owner_name": target.owner_name,
        "status": target.status,
        "note": target.note,
        "created_at": target.created_at,
        "updated_at": target.updated_at,
    }


def list_targets(
    db: Session,
    *,
    user: User,
    class_id: str | None = None,
    subject_name: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    stmt = (
        select(StudentTarget, Student)
        .join(Student, Student.id == StudentTarget.student_id)
        .where(
            StudentTarget.owner_id == user.id,
            Student.deleted_at.is_(None),
        )
    )
    if class_id:
        stmt = stmt.where(StudentTarget.class_id == class_id)
    if subject_name is not None:
        stmt = stmt.where(StudentTarget.subject_name == _clean_text(subject_name, max_len=80))
    if status:
        stmt = stmt.where(StudentTarget.status == status)
    rows = db.execute(
        stmt.order_by(StudentTarget.updated_at.desc(), StudentTarget.id.desc())
    ).all()
    return [
        _target_dict(db, target, student=student)
        for target, student in rows
    ]


def create_target(db: Session, *, user: User, payload: dict[str, Any]) -> dict[str, Any]:
    student = _student_or_404(db, user, _clean_text(payload.get("student_id")))
    if payload.get("class_id") and payload["class_id"] != student.class_id:
        raise TeachingError("学生与班级不匹配", 400)
    target_exam = _validate_target_exam(db, user, student, payload.get("target_exam_id"))
    subject_name = _clean_text(payload.get("subject_name"), max_len=80)
    if not subject_name and target_exam is not None:
        subject_name = target_exam.subject_name
    duplicate = db.scalars(
        select(StudentTarget).where(
            StudentTarget.owner_id == user.id,
            StudentTarget.student_id == student.id,
            StudentTarget.subject_name == subject_name,
        )
    ).first()
    if duplicate is not None:
        raise TeachingError("该学生已设置此学科目标，请直接编辑", 409)
    target_score, target_score_rate = _derive_target_values(
        payload.get("target_score"),
        payload.get("target_score_rate"),
        target_exam,
        score_provided=payload.get("target_score") is not None,
        rate_provided=payload.get("target_score_rate") is not None,
    )
    status = _clean_text(payload.get("status")) or "active"
    if status not in TARGET_STATUSES:
        raise TeachingError("目标状态不正确", 400)
    target = StudentTarget(
        owner_id=user.id,
        student_id=student.id,
        class_id=student.class_id,
        subject_name=subject_name,
        category=_clean_text(payload.get("category"), max_len=40) or "重点培优",
        target_exam_id=target_exam.id if target_exam is not None else None,
        target_score=target_score,
        target_score_rate=target_score_rate,
        focus_subjects_json=json.dumps(
            _clean_list(payload.get("focus_subjects")),
            ensure_ascii=False,
        ),
        focus_points=_clean_text(payload.get("focus_points")),
        follow_up_cycle=_clean_text(payload.get("follow_up_cycle"), max_len=40)
        or "两周一跟进",
        next_follow_up_on=payload.get("next_follow_up_on"),
        owner_name=_clean_text(payload.get("owner_name"), max_len=80)
        or _clean_text(user.display_name, max_len=80),
        status=status,
        note=_clean_text(payload.get("note")),
    )
    db.add(target)
    db.commit()
    db.refresh(target)
    return _target_dict(db, target, student=student, exam=target_exam)


def update_target(
    db: Session,
    *,
    user: User,
    target_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    target = _target_or_404(db, user, target_id)
    student = db.get(Student, target.student_id)
    if student is None or student.deleted_at is not None:
        raise TeachingError("学生不存在", 404)

    target_exam: Exam | None
    if "target_exam_id" in payload:
        target_exam = _validate_target_exam(db, user, student, payload.get("target_exam_id"))
        target.target_exam_id = target_exam.id if target_exam is not None else None
    else:
        target_exam = db.get(Exam, target.target_exam_id) if target.target_exam_id else None

    score_provided = "target_score" in payload
    rate_provided = "target_score_rate" in payload
    target_score = payload.get("target_score") if score_provided else target.target_score
    target_score_rate = (
        payload.get("target_score_rate") if rate_provided else target.target_score_rate
    )
    target_score, target_score_rate = _derive_target_values(
        target_score,
        target_score_rate,
        target_exam,
        score_provided=score_provided,
        rate_provided=rate_provided,
    )
    target.target_score = target_score
    target.target_score_rate = target_score_rate

    if "category" in payload:
        target.category = _clean_text(payload.get("category"), max_len=40) or target.category
    if "focus_subjects" in payload:
        target.focus_subjects_json = json.dumps(
            _clean_list(payload.get("focus_subjects")),
            ensure_ascii=False,
        )
    if "focus_points" in payload:
        target.focus_points = _clean_text(payload.get("focus_points"))
    if "follow_up_cycle" in payload:
        target.follow_up_cycle = (
            _clean_text(payload.get("follow_up_cycle"), max_len=40)
            or target.follow_up_cycle
        )
    if "next_follow_up_on" in payload:
        target.next_follow_up_on = payload.get("next_follow_up_on")
    if "owner_name" in payload:
        target.owner_name = _clean_text(payload.get("owner_name"), max_len=80)
    if "status" in payload and payload.get("status") is not None:
        status = _clean_text(payload.get("status"))
        if status not in TARGET_STATUSES:
            raise TeachingError("目标状态不正确", 400)
        target.status = status
    if "note" in payload:
        target.note = _clean_text(payload.get("note"))

    db.commit()
    db.refresh(target)
    return _target_dict(db, target, student=student, exam=target_exam)


def delete_target(db: Session, *, user: User, target_id: str) -> None:
    target = _target_or_404(db, user, target_id)
    db.delete(target)
    db.commit()


def _rank_map(rows: list[ExamScore]) -> dict[str, int]:
    recorded = [
        row for row in rows if row.status != "missing" and row.score is not None
    ]
    recorded.sort(
        key=lambda row: (
            -float(row.score),
            row.student_no or "~",
            row.student_name,
            row.id,
        )
    )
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
        for key in _score_keys(row):
            result[key] = rank
    return result


def _score_keys(row: ExamScore) -> list[str]:
    keys: list[str] = []
    if row.student_id:
        keys.append(f"id:{row.student_id}")
    if row.student_no:
        keys.append(f"no:{row.student_no}")
    if row.student_name:
        keys.append(f"name:{row.student_name}")
    return keys


def _student_keys(student: Student | None, row: ExamScore | None = None) -> list[str]:
    keys: list[str] = []
    if student is not None:
        keys.append(f"id:{student.id}")
        if student.student_no:
            keys.append(f"no:{student.student_no}")
        if student.name:
            keys.append(f"name:{student.name}")
    if row is not None:
        for key in _score_keys(row):
            if key not in keys:
                keys.append(key)
    return keys


def _lookup(mapping: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _score_lookup(rows: list[ExamScore]) -> dict[str, ExamScore]:
    mapping: dict[str, ExamScore] = {}
    for row in rows:
        if row.student_id:
            mapping[f"id:{row.student_id}"] = row
        if row.student_no:
            mapping.setdefault(f"no:{row.student_no}", row)
        if row.student_name:
            mapping.setdefault(f"name:{row.student_name}", row)
    return mapping


def _load_scores_by_exam(
    db: Session,
    user: User,
    exam_ids: list[str],
) -> dict[str, list[ExamScore]]:
    result: dict[str, list[ExamScore]] = {exam_id: [] for exam_id in exam_ids}
    if not exam_ids:
        return result
    rows = db.scalars(
        select(ExamScore)
        .where(
            ExamScore.owner_id == user.id,
            ExamScore.exam_id.in_(exam_ids),
        )
        .order_by(
            ExamScore.student_no,
            ExamScore.student_name,
            ExamScore.id,
        )
    ).all()
    for row in rows:
        result.setdefault(row.exam_id, []).append(row)
    return result


def _is_recorded(row: ExamScore | None) -> bool:
    return row is not None and row.status != "missing" and row.score is not None


def _exam_history_sequence(
    db: Session,
    user: User,
    exam: Exam,
) -> list[Exam]:
    if not exam.class_id:
        return [exam]
    exams = list(
        db.scalars(
            select(Exam)
            .where(
                Exam.owner_id == user.id,
                Exam.class_id == exam.class_id,
                Exam.subject_name == exam.subject_name,
                Exam.exam_date <= exam.exam_date,
            )
            .order_by(Exam.exam_date.asc(), Exam.created_at.asc(), Exam.id.asc())
        ).all()
    )
    if not any(item.id == exam.id for item in exams):
        exams.append(exam)
        exams.sort(key=lambda item: (item.exam_date, item.created_at, item.id))
    for index, item in enumerate(exams):
        if item.id == exam.id:
            return exams[: index + 1]
    return [exam]


def _class_exam_options(db: Session, user: User, exam: Exam) -> list[Exam]:
    if not exam.class_id:
        return [exam]
    exams = list(
        db.scalars(
            select(Exam)
            .where(
                Exam.owner_id == user.id,
                Exam.class_id == exam.class_id,
            )
            .order_by(Exam.exam_date.desc(), Exam.created_at.desc(), Exam.id.desc())
        ).all()
    )
    if not any(item.id == exam.id for item in exams):
        exams.insert(0, exam)
    return exams[:40]


def _same_exam_group(db: Session, user: User, exam: Exam) -> list[Exam]:
    if not exam.class_id:
        return [exam]
    exams = list(
        db.scalars(
            select(Exam)
            .where(
                Exam.owner_id == user.id,
                Exam.class_id == exam.class_id,
                Exam.name == exam.name,
                Exam.exam_date == exam.exam_date,
            )
            .order_by(Exam.created_at.asc(), Exam.id.asc())
        ).all()
    )
    chosen: dict[str, Exam] = {}
    for item in exams:
        if item.subject_name == exam.subject_name:
            if item.id == exam.id:
                chosen[item.subject_name] = item
            continue
        chosen.setdefault(item.subject_name, item)
    if exam.subject_name in chosen and chosen[exam.subject_name].id == exam.id:
        return list(chosen.values())
    # 当前考试可能因排序在重复记录之后，确保当前学科始终使用当前考试
    chosen[exam.subject_name] = exam
    return list(chosen.values())


def _student_targets_for_exam(
    db: Session,
    user: User,
    exam: Exam,
) -> dict[str, StudentTarget]:
    stmt = (
        select(StudentTarget, Student)
        .join(Student, Student.id == StudentTarget.student_id)
        .where(
            StudentTarget.owner_id == user.id,
            StudentTarget.subject_name.in_([exam.subject_name, ""]),
            Student.deleted_at.is_(None),
        )
    )
    if exam.class_id:
        stmt = stmt.where(Student.class_id == exam.class_id)
    rows = db.execute(stmt).all()
    exact: dict[str, StudentTarget] = {}
    general: dict[str, StudentTarget] = {}
    for target, _student in rows:
        if target.subject_name == exam.subject_name:
            exact[target.student_id] = target
        else:
            general[target.student_id] = target
    for student_id, target in general.items():
        exact.setdefault(student_id, target)
    return exact


def build_attention_view(
    db: Session,
    *,
    user: User,
    exam_id: str,
) -> dict[str, Any]:
    exam = _exam_or_404(db, user, exam_id)
    rules = _rules_dict(_rules_record(db, user))
    history_exams = _exam_history_sequence(db, user, exam)
    option_exams = _class_exam_options(db, user, exam)
    group_exams = _same_exam_group(db, user, exam)
    exam_map = {item.id: item for item in option_exams}
    for item in history_exams + group_exams:
        exam_map.setdefault(item.id, item)

    all_exam_ids = list(
        {
            item.id
            for item in history_exams + group_exams
        }
    )
    scores_by_exam = _load_scores_by_exam(db, user, all_exam_ids)
    rank_by_exam = {
        exam_id: _rank_map(rows)
        for exam_id, rows in scores_by_exam.items()
    }
    score_map_by_exam = {
        exam_id: _score_lookup(rows)
        for exam_id, rows in scores_by_exam.items()
    }
    current_rows = scores_by_exam.get(exam.id, [])
    current_rank_map = rank_by_exam.get(exam.id, {})
    current_score_map = score_map_by_exam.get(exam.id, {})
    target_map = _student_targets_for_exam(db, user, exam)

    candidates: list[tuple[Student | None, ExamScore | None]] = []
    matched_row_ids: set[int] = set()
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
            row = _lookup(current_score_map, _student_keys(student))
            if row is not None:
                matched_row_ids.add(id(row))
            candidates.append((student, row))
    for row in current_rows:
        if id(row) in matched_row_ids:
            continue
        student = db.get(Student, row.student_id) if row.student_id else None
        if student is not None and student.owner_id != user.id:
            student = None
        if student is not None and student.deleted_at is not None:
            student = None
        candidates.append((student, row))

    group_score_maps = [
        (item, score_map_by_exam.get(item.id, {}))
        for item in group_exams
    ]

    students: list[dict[str, Any]] = []
    for student, current_row in candidates:
        keys = _student_keys(student, current_row)
        recorded = current_row is not None and _is_recorded(current_row)
        score = float(current_row.score) if recorded and current_row is not None else None
        score_rate = percent(score, exam.full_score) if score is not None else None
        rank = _lookup(current_rank_map, keys) if recorded else None

        history: list[dict[str, Any]] = []
        for history_exam in history_exams:
            history_row = _lookup(score_map_by_exam.get(history_exam.id, {}), keys)
            history_recorded = _is_recorded(history_row)
            history.append(
                {
                    "exam_id": history_exam.id,
                    "exam_name": history_exam.name,
                    "exam_date": history_exam.exam_date,
                    "score": float(history_row.score)
                    if history_recorded and history_row is not None
                    else None,
                    "full_score": float(history_exam.full_score),
                    "pass_score": float(history_exam.pass_score),
                    "rank": _lookup(rank_by_exam.get(history_exam.id, {}), keys)
                    if history_recorded
                    else None,
                }
            )

        subject_records: list[dict[str, Any]] = []
        for group_exam, score_map in group_score_maps:
            group_row = _lookup(score_map, keys)
            if not _is_recorded(group_row) or group_row is None:
                continue
            subject_records.append(
                {
                    "subject_name": group_exam.subject_name,
                    "score": float(group_row.score),
                    "full_score": float(group_exam.full_score),
                    "pass_score": float(group_exam.pass_score),
                    "score_rate": percent(group_row.score, group_exam.full_score),
                }
            )

        current_dict = {
            "subject_name": exam.subject_name,
            "score": score,
            "full_score": float(exam.full_score),
            "pass_score": float(exam.pass_score),
            "rank": rank,
        }
        evaluation = evaluate_attention(
            current_dict,
            history,
            subject_records,
            rules,
        )

        student_id = student.id if student is not None else (current_row.student_id if current_row else None)
        target = target_map.get(student_id) if student_id else None
        target_payload = (
            _target_dict(
                db,
                target,
                student=student,
                exam_map=exam_map,
            )
            if target is not None
            else None
        )
        students.append(
            {
                "student_id": student_id,
                "student_no": student.student_no
                if student is not None
                else (current_row.student_no if current_row else ""),
                "student_name": student.name
                if student is not None
                else (current_row.student_name if current_row else ""),
                "status": "recorded" if recorded else "missing",
                "score": score,
                "score_rate": score_rate,
                "rank": rank,
                "class_size": sum(1 for row in current_rows if _is_recorded(row)),
                "score_rate_change": evaluation["score_rate_change"],
                "rank_change": evaluation["rank_change"],
                "flags": evaluation["flags"],
                "needs_attention": evaluation["needs_attention"],
                "target": target_payload,
            }
        )

    def _sort_key(item: dict[str, Any]) -> tuple[Any, ...]:
        has_progress = any(flag["code"] == "progress" for flag in item["flags"])
        return (
            0 if item["target"] is not None else 1,
            0 if item["needs_attention"] else 1,
            1 if has_progress else 0,
            item["rank"] is None,
            item["rank"] or 0,
            item["student_no"] or "~",
            item["student_name"],
            item["student_id"] or "",
        )

    students.sort(key=_sort_key)

    tag_counts = []
    for code in FLAG_ORDER:
        count = sum(
            1
            for item in students
            if any(flag["code"] == code for flag in item["flags"])
        )
        tag_counts.append(
            {
                "code": code,
                "label": FLAG_LABELS[code][0],
                "count": count,
            }
        )

    recorded_count = sum(1 for item in students if item["status"] == "recorded")
    return {
        "exam": {
            "id": exam.id,
            "name": exam.name,
            "subject_name": exam.subject_name,
            "exam_date": exam.exam_date,
            "class_id": exam.class_id,
            "class_name": _class_name(db, exam.class_id),
            "full_score": float(exam.full_score),
            "pass_score": float(exam.pass_score),
            "excellent_line": round(float(exam.full_score) * EXCELLENT_RATIO, 2),
            "low_score_line": round(float(exam.full_score) * LOW_SCORE_RATIO, 2),
            "recorded_count": recorded_count,
            "missing_count": len(students) - recorded_count,
        },
        "rules": rules,
        "summary": {
            "student_count": len(students),
            "attention_count": sum(1 for item in students if item["needs_attention"]),
            "target_count": sum(1 for item in students if item["target"] is not None),
            "active_target_count": sum(
                1
                for item in students
                if item["target"] is not None and item["target"]["status"] == "active"
            ),
            "progress_count": sum(
                1
                for item in students
                if any(flag["code"] == "progress" for flag in item["flags"])
            ),
            "tag_counts": tag_counts,
        },
        "students": students,
        "class_exams": [
            {
                "id": item.id,
                "name": item.name,
                "subject_name": item.subject_name,
                "exam_date": item.exam_date,
                "full_score": float(item.full_score),
                "pass_score": float(item.pass_score),
                "is_current": item.id == exam.id,
            }
            for item in option_exams
        ],
        "notes": [
            "自动标记只作为教师关注提示，不代表学生评价；目标生完全由教师手动设置。",
            "未录入/缺考不按 0 分处理，不参与及格、退步等多科判断；0 分按有效成绩统计。",
            "多科不及格与偏科按同班、同考试名称与日期的各科成绩判断；不足 3 科不判断偏科。",
        ],
    }
