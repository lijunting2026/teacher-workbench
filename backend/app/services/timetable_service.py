"""课表业务逻辑：学期、导入合并、周视图、今日联动与早测晚修认领。"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ids import new_id
from app.models import (
    SchoolClass,
    Semester,
    TeachingAdjustment,
    TimetableImportBatch,
    TimetableSlot,
    TimetableVersion,
    User,
)
from app.services.errors import TimetableError
from app.services.timetable_parser import (
    EVENING_STUDY_TIME,
    MORNING_TEST_TIME,
    ClassInfo,
    GradeParseResult,
    ParseIssue,
    ParsedSlot,
    TeacherBlock,
    TeacherParseResult,
    parse_grade_workbook,
    parse_teacher_workbook,
)
from app.services.xlsx_reader import XlsxReadError, read_xlsx

SHANGHAI = timezone(timedelta(hours=8))
MORNING_TEST_WEEKDAYS = (1, 2, 3, 4, 5)
EVENING_STUDY_WEEKDAYS = (1, 2, 3, 4, 5, 7)
SPECIAL_PERIOD_TYPES = ("morning_test", "evening_study")


def local_today() -> date:
    return datetime.now(SHANGHAI).date()


def local_datetime(value: datetime | None = None) -> datetime:
    if value is None:
        return datetime.now(SHANGHAI)
    aware = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return aware.astimezone(SHANGHAI)


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _semester_dict(semester: Semester) -> dict[str, Any]:
    return {
        "id": semester.id,
        "name": semester.name,
        "start_date": semester.start_date,
        "end_date": semester.end_date,
        "is_active": semester.is_active,
    }


def _class_dict(school_class: SchoolClass) -> dict[str, Any]:
    return {
        "id": school_class.id,
        "name": school_class.name,
        "grade_name": school_class.grade_name,
        "class_no": school_class.class_no,
    }


def period_key(period_type: str, period_no: int | None) -> str:
    if period_type == "morning_test":
        return "morning_test"
    if period_type == "evening_study":
        return "evening_study"
    return f"r{period_no or 0}"


def _period_sort_key(period_type: str, period_no: int | None) -> tuple[int, int]:
    if period_type == "morning_test":
        return (0, 0)
    if period_type == "evening_study":
        return (2, 0)
    return (1, period_no or 0)


def _slot_dict(
    slot: TimetableSlot,
    school_class: SchoolClass,
    *,
    is_mine: bool,
) -> dict[str, Any]:
    return {
        "id": slot.id,
        "class_id": slot.class_id,
        "class_name": school_class.name,
        "grade_name": school_class.grade_name,
        "weekday": slot.weekday,
        "period_type": slot.period_type,
        "period_no": slot.period_no,
        "period_key": period_key(slot.period_type, slot.period_no),
        "display_order": slot.display_order,
        "start_time": slot.start_time,
        "end_time": slot.end_time,
        "subject_name": slot.subject_name,
        "teacher_name": slot.teacher_name,
        "room": slot.room,
        "week_pattern": slot.week_pattern,
        "note": slot.note,
        "is_mine": is_mine,
        "is_adjusted": False,
        "adjustment_id": None,
        "adjustment_type": None,
        "adjustment_label": None,
    }


def _issue_dict(issue: ParseIssue) -> dict[str, Any]:
    return asdict(issue)


def _parsed_slot_dict(slot: ParsedSlot) -> dict[str, Any]:
    return asdict(slot)


def _default_semester_info(today: date) -> tuple[str, date, date]:
    if today.month >= 8:
        return (
            f"{today.year}年秋季学期",
            date(today.year, 9, 1),
            date(today.year + 1, 1, 31),
        )
    return (
        f"{today.year}年春季学期",
        date(today.year, 2, 15),
        date(today.year, 7, 15),
    )


def ensure_default_semester(db: Session) -> Semester:
    active = db.scalars(
        select(Semester)
        .where(Semester.is_active.is_(True))
        .order_by(Semester.start_date.desc())
    ).first()
    if active is not None:
        return active
    existing = db.scalars(select(Semester).order_by(Semester.start_date.desc())).first()
    if existing is not None:
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing
    name, start_date, end_date = _default_semester_info(local_today())
    semester = Semester(
        name=name,
        start_date=start_date,
        end_date=end_date,
        is_active=True,
    )
    db.add(semester)
    db.commit()
    db.refresh(semester)
    return semester


def select_semester(db: Session, semester_id: str | None) -> Semester:
    if semester_id:
        semester = db.get(Semester, semester_id)
        if semester is None:
            raise TimetableError("学期不存在", 404)
        return semester
    return ensure_default_semester(db)


def create_semester(
    db: Session,
    *,
    name: str,
    start_date: date,
    end_date: date,
    is_active: bool,
) -> Semester:
    if start_date > end_date:
        raise TimetableError("学期开始日期不能晚于结束日期", 400)
    if is_active:
        for current in db.scalars(select(Semester).where(Semester.is_active.is_(True))):
            current.is_active = False
    semester = Semester(
        name=name.strip(),
        start_date=start_date,
        end_date=end_date,
        is_active=is_active,
    )
    db.add(semester)
    db.commit()
    db.refresh(semester)
    return semester


def update_semester(
    db: Session,
    semester_id: str,
    *,
    name: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> Semester:
    semester = db.get(Semester, semester_id)
    if semester is None:
        raise TimetableError("学期不存在", 404)
    next_start = start_date or semester.start_date
    next_end = end_date or semester.end_date
    if next_start > next_end:
        raise TimetableError("学期开始日期不能晚于结束日期", 400)
    if name is not None:
        cleaned = name.strip()
        if not cleaned:
            raise TimetableError("学期名称不能为空", 400)
        semester.name = cleaned
    semester.start_date = next_start
    semester.end_date = next_end
    db.commit()
    db.refresh(semester)
    return semester


def get_active_version(db: Session, semester: Semester) -> TimetableVersion | None:
    return db.scalars(
        select(TimetableVersion)
        .where(
            TimetableVersion.semester_id == semester.id,
            TimetableVersion.status == "active",
        )
        .order_by(TimetableVersion.created_at.desc())
    ).first()


def get_or_create_active_version(db: Session, semester: Semester) -> TimetableVersion:
    version = get_active_version(db, semester)
    if version is not None:
        return version
    version = TimetableVersion(
        semester_id=semester.id,
        name="标准课表",
        effective_from=semester.start_date,
        status="active",
    )
    db.add(version)
    db.flush()
    return version


def _get_or_create_class(
    db: Session,
    cache: dict[str, SchoolClass],
    *,
    name: str,
    grade_name: str,
    class_no: int | None,
) -> SchoolClass:
    if name in cache:
        return cache[name]
    school_class = db.scalars(select(SchoolClass).where(SchoolClass.name == name)).first()
    if school_class is None:
        school_class = SchoolClass(
            name=name,
            grade_name=grade_name,
            class_no=class_no,
        )
        db.add(school_class)
        db.flush()
    else:
        if school_class.grade_name != grade_name:
            school_class.grade_name = grade_name
        if class_no is not None and school_class.class_no != class_no:
            school_class.class_no = class_no
    cache[name] = school_class
    return school_class


def _class_info_from_slot(slot: ParsedSlot) -> ClassInfo:
    return ClassInfo(name=slot.class_name, grade_name=slot.grade_name, class_no=slot.class_no)


def _content_slot_query(
    version_id: str,
    class_id: str,
    slot: ParsedSlot,
) -> Any:
    query = select(TimetableSlot).where(
        TimetableSlot.version_id == version_id,
        TimetableSlot.class_id == class_id,
        TimetableSlot.weekday == slot.weekday,
        TimetableSlot.period_type == slot.period_type,
        TimetableSlot.subject_name == slot.subject_name,
        TimetableSlot.week_pattern == slot.week_pattern,
        TimetableSlot.start_time == slot.start_time,
        TimetableSlot.end_time == slot.end_time,
    )
    if slot.period_no is None:
        query = query.where(TimetableSlot.period_no.is_(None))
    else:
        query = query.where(TimetableSlot.period_no == slot.period_no)
    return query


def _position_slot_query(
    version_id: str,
    class_id: str,
    slot: ParsedSlot,
) -> Any:
    query = select(TimetableSlot).where(
        TimetableSlot.version_id == version_id,
        TimetableSlot.class_id == class_id,
        TimetableSlot.weekday == slot.weekday,
        TimetableSlot.period_type == slot.period_type,
        TimetableSlot.display_order == slot.display_order,
    )
    if slot.period_no is None:
        query = query.where(TimetableSlot.period_no.is_(None))
    else:
        query = query.where(TimetableSlot.period_no == slot.period_no)
    return query


def _special_slot_query(
    version_id: str,
    class_id: str,
    slot: ParsedSlot,
) -> Any:
    return select(TimetableSlot).where(
        TimetableSlot.version_id == version_id,
        TimetableSlot.class_id == class_id,
        TimetableSlot.weekday == slot.weekday,
        TimetableSlot.period_type == slot.period_type,
        TimetableSlot.period_no.is_(None),
    )


def _ensure_special_placeholders(
    db: Session,
    *,
    semester: Semester,
    version: TimetableVersion,
    school_class: SchoolClass,
) -> int:
    existing = db.scalars(
        select(TimetableSlot).where(
            TimetableSlot.version_id == version.id,
            TimetableSlot.class_id == school_class.id,
            TimetableSlot.period_type.in_(SPECIAL_PERIOD_TYPES),
            TimetableSlot.period_no.is_(None),
        )
    ).all()
    existing_keys = {(slot.period_type, slot.weekday) for slot in existing}
    added = 0
    for period_type, weekdays, subject, start_time, end_time in (
        (
            "morning_test",
            MORNING_TEST_WEEKDAYS,
            "早测",
            MORNING_TEST_TIME[0],
            MORNING_TEST_TIME[1],
        ),
        (
            "evening_study",
            EVENING_STUDY_WEEKDAYS,
            "晚修",
            EVENING_STUDY_TIME[0],
            EVENING_STUDY_TIME[1],
        ),
    ):
        for weekday in weekdays:
            if (period_type, weekday) in existing_keys:
                continue
            db.add(
                TimetableSlot(
                    version_id=version.id,
                    semester_id=semester.id,
                    class_id=school_class.id,
                    weekday=weekday,
                    period_no=None,
                    period_type=period_type,
                    display_order=0,
                    start_time=start_time,
                    end_time=end_time,
                    subject_name=subject,
                    teacher_name=None,
                    owner_user_id=None,
                    room=None,
                    week_pattern="all",
                )
            )
            added += 1
    if added:
        db.flush()
    return added


def _read_workbook_content(content: bytes) -> Any:
    try:
        return read_xlsx(content)
    except XlsxReadError as exc:
        raise TimetableError(str(exc), 400) from exc


def _select_teacher_block(
    result: TeacherParseResult,
    teacher_block: int | None,
    teacher_name: str | None,
) -> TeacherBlock | None:
    if teacher_block is not None:
        if 0 <= teacher_block < len(result.blocks):
            return result.blocks[teacher_block]
        raise TimetableError("未找到所选教师课表块", 400)
    if teacher_name:
        matches = [block for block in result.blocks if block.name == teacher_name.strip()]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise TimetableError("教师姓名重复，请选择具体课表块", 400)
    return None


def _summary_for_slots(slots: list[ParsedSlot], issues: list[ParseIssue], class_count: int) -> dict[str, int]:
    return {
        "slot_count": len(slots),
        "regular_count": sum(1 for slot in slots if slot.period_type == "regular"),
        "morning_test_count": sum(1 for slot in slots if slot.period_type == "morning_test"),
        "evening_study_count": sum(1 for slot in slots if slot.period_type == "evening_study"),
        "class_count": class_count,
        "issue_count": len(issues),
        "error_count": sum(1 for issue in issues if issue.severity == "error"),
        "warning_count": sum(1 for issue in issues if issue.severity == "warning"),
    }


def preview_import(
    db: Session,
    *,
    kind: str,
    filename: str,
    content: bytes,
    teacher_block: int | None = None,
    teacher_name: str | None = None,
) -> dict[str, Any]:
    if kind not in {"grade", "teacher"}:
        raise TimetableError("导入类型必须是 grade 或 teacher", 400)
    safe_filename = Path(filename or "课表.xlsx").name
    workbook = _read_workbook_content(content)
    file_hash = hashlib.sha256(content).hexdigest()
    if kind == "grade":
        result: GradeParseResult = parse_grade_workbook(workbook)
        classes = [
            {
                "name": item.name,
                "grade_name": item.grade_name,
                "class_no": item.class_no,
                "slot_count": item.slot_count,
            }
            for item in result.classes
        ]
        return {
            "kind": kind,
            "filename": safe_filename,
            "file_hash": file_hash,
            "teachers": [],
            "selected_teacher": None,
            "selected_teacher_block": None,
            "classes": classes,
            "slots": [_parsed_slot_dict(slot) for slot in result.slots],
            "issues": [_issue_dict(issue) for issue in result.issues],
            "summary": _summary_for_slots(result.slots, result.issues, len(result.classes)),
        }

    teacher_result = parse_teacher_workbook(workbook)
    teachers = [
        {
            "index": block.index,
            "name": block.name,
            "slot_count": len(block.slots),
            "issue_count": len(block.issues),
        }
        for block in teacher_result.blocks
    ]
    selected = _select_teacher_block(teacher_result, teacher_block, teacher_name)
    if selected is None:
        return {
            "kind": kind,
            "filename": safe_filename,
            "file_hash": file_hash,
            "teachers": teachers,
            "selected_teacher": None,
            "selected_teacher_block": None,
            "classes": [],
            "slots": [],
            "issues": [],
            "summary": _summary_for_slots([], [], 0),
        }
    class_counts: dict[str, int] = {}
    class_lookup: dict[str, tuple[str, int]] = {}
    for slot in selected.slots:
        class_counts[slot.class_name] = class_counts.get(slot.class_name, 0) + 1
        class_lookup[slot.class_name] = (slot.grade_name, slot.class_no)
    classes = [
        {
            "name": name,
            "grade_name": class_lookup[name][0],
            "class_no": class_lookup[name][1],
            "slot_count": count,
        }
        for name, count in sorted(class_counts.items())
    ]
    return {
        "kind": kind,
        "filename": safe_filename,
        "file_hash": file_hash,
        "teachers": teachers,
        "selected_teacher": selected.name,
        "selected_teacher_block": selected.index,
        "classes": classes,
        "slots": [_parsed_slot_dict(slot) for slot in selected.slots],
        "issues": [_issue_dict(issue) for issue in selected.issues],
        "summary": _summary_for_slots(selected.slots, selected.issues, len(classes)),
    }


def commit_import(
    db: Session,
    *,
    user: User,
    kind: str,
    filename: str,
    content: bytes,
    semester_id: str | None = None,
    teacher_block: int | None = None,
    teacher_name: str | None = None,
) -> dict[str, Any]:
    if kind not in {"grade", "teacher"}:
        raise TimetableError("导入类型必须是 grade 或 teacher", 400)
    safe_filename = Path(filename or "课表.xlsx").name
    workbook = _read_workbook_content(content)
    file_hash = hashlib.sha256(content).hexdigest()
    issues: list[ParseIssue] = []
    slots: list[ParsedSlot] = []
    selected_teacher: TeacherBlock | None = None
    grade_classes: list[ClassInfo] = []

    if kind == "grade":
        grade_result = parse_grade_workbook(workbook)
        slots = grade_result.slots
        issues = list(grade_result.issues)
        grade_classes = [
            ClassInfo(item.name, item.grade_name, item.class_no)
            for item in grade_result.classes
        ]
    else:
        teacher_result = parse_teacher_workbook(workbook)
        selected_teacher = _select_teacher_block(teacher_result, teacher_block, teacher_name)
        if selected_teacher is None:
            raise TimetableError("请选择要导入的教师姓名", 400)
        slots = list(selected_teacher.slots)
        issues = list(selected_teacher.issues)

    if not slots:
        detail = f"：{issues[0].reason}" if issues else ""
        raise TimetableError(f"未解析到可导入的课程{detail}", 400)

    semester = select_semester(db, semester_id)
    version = get_or_create_active_version(db, semester)
    batch_id = new_id()
    stored_path: str | None = None
    try:
        imports_dir = get_settings().data_dir / "imports"
        imports_dir.mkdir(parents=True, exist_ok=True)
        stored_file = imports_dir / f"{batch_id}.xlsx"
        stored_file.write_bytes(content)
        stored_path = str(stored_file)
    except OSError as exc:
        issues.append(
            ParseIssue(
                sheet="",
                cell="",
                reason=f"原文件保存失败：{exc}",
                severity="warning",
            )
        )

    batch = TimetableImportBatch(
        id=batch_id,
        kind=kind,
        semester_id=semester.id,
        version_id=version.id,
        filename=safe_filename,
        file_hash=file_hash,
        stored_path=stored_path,
        teacher_name=selected_teacher.name if selected_teacher else None,
        created_by=user.id,
    )
    db.add(batch)
    db.flush()

    class_cache: dict[str, SchoolClass] = {}
    involved_classes: dict[str, SchoolClass] = {}
    created_count = 0
    updated_count = 0
    skipped_count = 0

    for info in grade_classes:
        school_class = _get_or_create_class(
            db,
            class_cache,
            name=info.name,
            grade_name=info.grade_name,
            class_no=info.class_no,
        )
        involved_classes[school_class.id] = school_class

    for slot in slots:
        class_info = _class_info_from_slot(slot)
        school_class = _get_or_create_class(
            db,
            class_cache,
            name=class_info.name,
            grade_name=class_info.grade_name,
            class_no=class_info.class_no,
        )
        involved_classes[school_class.id] = school_class

        if kind == "grade":
            existing = db.scalars(
                _content_slot_query(version.id, school_class.id, slot)
            ).first()
            if existing is not None:
                changed = False
                if existing.display_order != slot.display_order:
                    existing.display_order = slot.display_order
                    changed = True
                if slot.room is not None and existing.room != slot.room:
                    existing.room = slot.room
                    changed = True
                existing.source_batch_id = batch_id
                if changed:
                    updated_count += 1
                else:
                    skipped_count += 1
                continue
            existing = db.scalars(
                _position_slot_query(version.id, school_class.id, slot)
            ).first()
            if existing is not None:
                subject_changed = existing.subject_name != slot.subject_name
                existing.subject_name = slot.subject_name
                existing.start_time = slot.start_time
                existing.end_time = slot.end_time
                existing.week_pattern = slot.week_pattern
                existing.display_order = slot.display_order
                if slot.room is not None:
                    existing.room = slot.room
                if subject_changed:
                    existing.teacher_name = None
                    existing.owner_user_id = None
                existing.source_batch_id = batch_id
                updated_count += 1
                db.flush()
                continue
            db.add(
                TimetableSlot(
                    version_id=version.id,
                    semester_id=semester.id,
                    class_id=school_class.id,
                    weekday=slot.weekday,
                    period_no=slot.period_no,
                    period_type=slot.period_type,
                    display_order=slot.display_order,
                    start_time=slot.start_time,
                    end_time=slot.end_time,
                    subject_name=slot.subject_name,
                    teacher_name=None,
                    owner_user_id=None,
                    room=slot.room,
                    week_pattern=slot.week_pattern,
                    source_batch_id=batch_id,
                )
            )
            db.flush()
            created_count += 1
            continue

        selected_name = selected_teacher.name if selected_teacher else ""
        existing = db.scalars(
            _content_slot_query(version.id, school_class.id, slot)
        ).first()
        if existing is None and slot.period_type in SPECIAL_PERIOD_TYPES:
            existing = db.scalars(
                _special_slot_query(version.id, school_class.id, slot)
            ).first()
        if existing is not None:
            if existing.owner_user_id == user.id and existing.teacher_name == selected_name:
                skipped_count += 1
            elif existing.teacher_name is None and existing.owner_user_id is None:
                existing.teacher_name = selected_name
                existing.owner_user_id = user.id
                if slot.room is not None and existing.room != slot.room:
                    existing.room = slot.room
                existing.source_batch_id = batch_id
                updated_count += 1
            elif existing.teacher_name == selected_name and existing.owner_user_id is None:
                existing.owner_user_id = user.id
                existing.source_batch_id = batch_id
                updated_count += 1
            else:
                issues.append(
                    ParseIssue(
                        sheet=slot.source_sheet,
                        cell=slot.source_cell,
                        reason=f"课程格已有教师 {existing.teacher_name or '其他账号'}，未覆盖",
                        raw_text=slot.raw_text,
                        severity="error",
                    )
                )
            db.flush()
            continue
        db.add(
            TimetableSlot(
                version_id=version.id,
                semester_id=semester.id,
                class_id=school_class.id,
                weekday=slot.weekday,
                period_no=slot.period_no,
                period_type=slot.period_type,
                display_order=slot.display_order,
                start_time=slot.start_time,
                end_time=slot.end_time,
                subject_name=slot.subject_name,
                teacher_name=selected_name,
                owner_user_id=user.id,
                room=slot.room,
                week_pattern=slot.week_pattern,
                source_batch_id=batch_id,
            )
        )
        db.flush()
        created_count += 1

    placeholders_added = 0
    for school_class in involved_classes.values():
        placeholders_added += _ensure_special_placeholders(
            db,
            semester=semester,
            version=version,
            school_class=school_class,
        )

    failed_count = sum(1 for issue in issues if issue.severity == "error")
    warning_count = sum(1 for issue in issues if issue.severity == "warning")
    total_count = created_count + updated_count + skipped_count + failed_count
    success_count = created_count + updated_count
    message = (
        f"导入完成：新增 {created_count} 条，更新 {updated_count} 条，"
        f"跳过 {skipped_count} 条，失败 {failed_count} 条"
    )
    report = {
        "batch_id": batch_id,
        "kind": kind,
        "filename": safe_filename,
        "message": message,
        "semester": _semester_dict(semester),
        "total_count": total_count,
        "success_count": success_count,
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "failed_count": failed_count,
        "warning_count": warning_count,
        "placeholders_added": placeholders_added,
        "issues": [_issue_dict(issue) for issue in issues],
    }
    batch.total_count = total_count
    batch.created_count = created_count
    batch.updated_count = updated_count
    batch.skipped_count = skipped_count
    batch.failed_count = failed_count
    batch.warning_count = warning_count
    batch.placeholders_added = placeholders_added
    batch.report_json = json.dumps(report, ensure_ascii=False, default=str)
    db.commit()
    db.refresh(batch)
    report["created_at"] = batch.created_at
    return report


def get_my_teacher_name(db: Session, user: User) -> str:
    name = db.scalars(
        select(TimetableSlot.teacher_name)
        .where(
            TimetableSlot.owner_user_id == user.id,
            TimetableSlot.teacher_name.is_not(None),
        )
        .order_by(TimetableSlot.updated_at.desc())
    ).first()
    if name:
        return name
    return user.display_name or user.username


def build_meta(
    db: Session,
    *,
    user: User,
    semester_id: str | None = None,
) -> dict[str, Any]:
    active_semester = select_semester(db, semester_id)
    semesters = db.scalars(select(Semester).order_by(Semester.start_date.desc())).all()
    classes = db.scalars(
        select(SchoolClass).order_by(
            SchoolClass.grade_name,
            SchoolClass.class_no,
            SchoolClass.name,
        )
    ).all()
    grades = sorted({school_class.grade_name for school_class in classes})
    version = get_active_version(db, active_semester)
    has_data = False
    if version is not None:
        has_data = (
            db.scalar(
                select(func.count(TimetableSlot.id)).where(
                    TimetableSlot.version_id == version.id
                )
            )
            or 0
        ) > 0
    return {
        "semesters": [_semester_dict(item) for item in semesters],
        "active_semester": _semester_dict(active_semester),
        "classes": [_class_dict(item) for item in classes],
        "grades": grades,
        "my_teacher_name": get_my_teacher_name(db, user),
        "has_data": has_data,
    }


def _periods_for_version(db: Session, version: TimetableVersion | None) -> list[dict[str, Any]]:
    max_period = 9
    if version is not None:
        value = db.scalar(
            select(func.max(TimetableSlot.period_no)).where(
                TimetableSlot.version_id == version.id,
                TimetableSlot.period_type == "regular",
            )
        )
        if value:
            max_period = int(value)
    periods: list[dict[str, Any]] = [
        {
            "key": "morning_test",
            "label": "早测",
            "period_type": "morning_test",
            "period_no": None,
            "start_time": MORNING_TEST_TIME[0],
            "end_time": MORNING_TEST_TIME[1],
        }
    ]
    for period_no in range(1, max_period + 1):
        periods.append(
            {
                "key": f"r{period_no}",
                "label": f"第{period_no}节",
                "period_type": "regular",
                "period_no": period_no,
                "start_time": None,
                "end_time": None,
            }
        )
    periods.append(
        {
            "key": "evening_study",
            "label": "晚修",
            "period_type": "evening_study",
            "period_no": None,
            "start_time": EVENING_STUDY_TIME[0],
            "end_time": EVENING_STUDY_TIME[1],
        }
    )
    return periods


def _matches_week_pattern(slot: TimetableSlot, week_number: int) -> bool:
    if slot.week_pattern == "odd":
        return week_number % 2 == 1
    if slot.week_pattern == "even":
        return week_number % 2 == 0
    return True


def build_week_view(
    db: Session,
    *,
    user: User,
    scope: str,
    target_id: str | None = None,
    target: str | None = None,
    week_start: date | None = None,
    semester_id: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    if scope not in {"personal", "class", "grade"}:
        raise TimetableError("课表视角必须是 personal、class 或 grade", 400)
    semester = select_semester(db, semester_id)
    version = get_active_version(db, semester)
    today = local_datetime(now_utc).date()
    week_start_date = monday_of(week_start or today)
    week_end_date = week_start_date + timedelta(days=6)
    semester_monday = monday_of(semester.start_date)
    week_number = ((week_start_date - semester_monday).days // 7) + 1
    in_semester = week_end_date >= semester.start_date and week_start_date <= semester.end_date
    is_current_week = week_start_date == monday_of(today)
    today_weekday = today.isoweekday() if is_current_week else None

    all_classes = {
        school_class.id: school_class
        for school_class in db.scalars(select(SchoolClass)).all()
    }
    target_classes: list[SchoolClass] = []
    target_name = "我的课表"
    target_id_result: str | None = None
    if scope == "class":
        if not target_id:
            raise TimetableError("请选择班级", 400)
        school_class = all_classes.get(target_id)
        if school_class is None:
            raise TimetableError("班级不存在", 404)
        target_classes = [school_class]
        target_name = school_class.name
        target_id_result = school_class.id
    elif scope == "grade":
        if not target:
            raise TimetableError("请选择年级", 400)
        target_classes = sorted(
            [item for item in all_classes.values() if item.grade_name == target],
            key=lambda item: (item.class_no or 0, item.name),
        )
        target_name = f"{target}课表"

    slots: list[TimetableSlot] = []
    if version is not None:
        query = select(TimetableSlot).where(TimetableSlot.version_id == version.id)
        if scope == "personal":
            query = query.where(TimetableSlot.owner_user_id == user.id)
        elif scope == "class":
            query = query.where(TimetableSlot.class_id == target_classes[0].id)
        else:
            class_ids = [item.id for item in target_classes]
            if class_ids:
                query = query.where(TimetableSlot.class_id.in_(class_ids))
            else:
                query = query.where(TimetableSlot.id == "")
        slots = [slot for slot in db.scalars(query).all() if _matches_week_pattern(slot, week_number)]

    slots.sort(
        key=lambda slot: (
            slot.weekday,
            _period_sort_key(slot.period_type, slot.period_no),
            slot.period_no or 0,
            slot.display_order,
            slot.subject_name,
        )
    )
    serialized_slots: list[dict[str, Any]] = []
    for slot in slots:
        school_class = all_classes.get(slot.class_id)
        if school_class is None:
            continue
        serialized_slots.append(
            _slot_dict(slot, school_class, is_mine=slot.owner_user_id == user.id)
        )

    my_slots = [slot for slot in slots if slot.owner_user_id == user.id]
    my_regular_count = sum(1 for slot in my_slots if slot.period_type == "regular")
    my_morning_count = sum(1 for slot in my_slots if slot.period_type == "morning_test")
    my_evening_count = sum(1 for slot in my_slots if slot.period_type == "evening_study")
    if scope == "class":
        class_count = 1
    elif scope == "grade":
        class_count = len(target_classes)
    else:
        class_count = len({slot.class_id for slot in my_slots})

    return {
        "scope": scope,
        "target_id": target_id_result,
        "target_name": target_name,
        "semester": _semester_dict(semester),
        "week_start": week_start_date,
        "week_end": week_end_date,
        "week_number": week_number,
        "in_semester": in_semester,
        "is_current_week": is_current_week,
        "today_weekday": today_weekday,
        "periods": _periods_for_version(db, version),
        "classes": [_class_dict(item) for item in target_classes],
        "slots": serialized_slots,
        "summary": {
            "my_regular_count": my_regular_count,
            "my_morning_test_count": my_morning_count,
            "my_evening_study_count": my_evening_count,
            "total_slots": len(serialized_slots),
            "class_count": class_count,
        },
    }


def _find_slot(db: Session, slot_id: str) -> TimetableSlot:
    slot = db.get(TimetableSlot, slot_id)
    if slot is None:
        raise TimetableError("课表记录不存在", 404)
    return slot


def _slot_action_response(
    db: Session,
    slot: TimetableSlot,
    user: User,
) -> dict[str, Any]:
    school_class = db.get(SchoolClass, slot.class_id)
    if school_class is None:
        raise TimetableError("班级不存在", 404)
    return _slot_dict(slot, school_class, is_mine=slot.owner_user_id == user.id)


def claim_slot(db: Session, *, user: User, slot_id: str) -> dict[str, Any]:
    slot = _find_slot(db, slot_id)
    if slot.period_type not in SPECIAL_PERIOD_TYPES or slot.period_no is not None:
        raise TimetableError("只有早测或晚修时段可以认领", 400)
    if slot.owner_user_id == user.id:
        return _slot_action_response(db, slot, user)
    if slot.owner_user_id is not None or slot.teacher_name is not None:
        raise TimetableError("该时段已由其他教师认领", 409)
    conflict = db.scalars(
        select(TimetableSlot).where(
            TimetableSlot.version_id == slot.version_id,
            TimetableSlot.class_id == slot.class_id,
            TimetableSlot.period_type == slot.period_type,
            TimetableSlot.owner_user_id == user.id,
            TimetableSlot.id != slot.id,
        )
    ).first()
    if conflict is not None:
        label = "早测" if slot.period_type == "morning_test" else "晚修"
        raise TimetableError(f"你已在该班认领其他{label}，每班每周只能安排 1 次{label}", 409)
    slot.owner_user_id = user.id
    slot.teacher_name = get_my_teacher_name(db, user)
    db.commit()
    db.refresh(slot)
    return _slot_action_response(db, slot, user)


def release_slot(db: Session, *, user: User, slot_id: str) -> dict[str, Any]:
    slot = _find_slot(db, slot_id)
    if slot.period_type not in SPECIAL_PERIOD_TYPES or slot.period_no is not None:
        raise TimetableError("只有早测或晚修时段可以取消认领", 400)
    if slot.owner_user_id != user.id:
        raise TimetableError("这个时段不是你的任务", 409)
    slot.owner_user_id = None
    slot.teacher_name = None
    db.commit()
    db.refresh(slot)
    return _slot_action_response(db, slot, user)


ADJUSTMENT_LABELS = {
    "swap": "调课",
    "substitute": "代课",
    "cancel": "停课",
    "extra": "临时增加",
}


def _adjustment_period_type(start_time: str, end_time: str) -> str:
    if start_time == MORNING_TEST_TIME[0] and end_time == MORNING_TEST_TIME[1]:
        return "morning_test"
    if start_time == EVENING_STUDY_TIME[0] and end_time == EVENING_STUDY_TIME[1]:
        return "evening_study"
    return "regular"


def _adjusted_slot_dict(
    item: TeachingAdjustment,
    all_classes: dict[str, SchoolClass],
    *,
    teacher_name: str,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    school_class = all_classes.get(item.class_id or "")
    period_type = (
        base["period_type"]
        if base is not None
        else _adjustment_period_type(item.start_time, item.end_time)
    )
    period_no = base["period_no"] if base is not None else None
    display_order = base["display_order"] if base is not None else 99
    label = ADJUSTMENT_LABELS.get(item.change_type, item.change_type)
    class_name = item.class_name or (school_class.name if school_class else "临时班级")
    note_parts = [f"{label} · 已人工确认"]
    if item.reason:
        note_parts.append(item.reason)
    return {
        "id": item.base_slot_id or f"adjustment:{item.id}",
        "class_id": item.class_id or (base["class_id"] if base is not None else ""),
        "class_name": class_name,
        "grade_name": school_class.grade_name if school_class else (base["grade_name"] if base else ""),
        "weekday": item.change_date.isoweekday(),
        "period_type": period_type,
        "period_no": period_no,
        "period_key": period_key(period_type, period_no),
        "display_order": display_order,
        "start_time": item.start_time or (base["start_time"] if base is not None else ""),
        "end_time": item.end_time or (base["end_time"] if base is not None else ""),
        "subject_name": item.subject_name or (base["subject_name"] if base is not None else ""),
        "teacher_name": teacher_name,
        "room": item.room or (base["room"] if base is not None else None),
        "week_pattern": "all",
        "note": " · ".join(note_parts),
        "is_mine": True,
        "is_adjusted": True,
        "adjustment_id": item.id,
        "adjustment_type": item.change_type,
        "adjustment_label": label,
    }


def build_today_briefing(
    db: Session,
    *,
    user: User,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now_local = local_datetime(now_utc)
    today = now_local.date()
    weekday = today.isoweekday()
    semester = ensure_default_semester(db)
    version = get_active_version(db, semester)
    week_number = ((monday_of(today) - monday_of(semester.start_date)).days // 7) + 1
    all_classes = {
        school_class.id: school_class
        for school_class in db.scalars(select(SchoolClass)).all()
    }
    serialized: list[dict[str, Any]] = []
    if version is not None:
        all_slots = db.scalars(
            select(TimetableSlot).where(
                TimetableSlot.version_id == version.id,
                TimetableSlot.owner_user_id == user.id,
                TimetableSlot.weekday == weekday,
            )
        ).all()
        today_slots = [
            slot for slot in all_slots if _matches_week_pattern(slot, week_number)
        ]
        for slot in today_slots:
            school_class = all_classes.get(slot.class_id)
            if school_class is None:
                continue
            serialized.append(_slot_dict(slot, school_class, is_mine=True))

    adjustments = list(
        db.scalars(
            select(TeachingAdjustment)
            .where(
                TeachingAdjustment.owner_id == user.id,
                TeachingAdjustment.change_date == today,
                TeachingAdjustment.confirmed_at.is_not(None),
            )
            .order_by(TeachingAdjustment.created_at.asc())
        ).all()
    )
    teacher_name = get_my_teacher_name(db, user)
    for item in adjustments:
        if item.change_type == "cancel":
            if item.base_slot_id:
                serialized = [
                    slot for slot in serialized if slot["id"] != item.base_slot_id
                ]
            continue
        base = next(
            (slot for slot in serialized if slot["id"] == item.base_slot_id),
            None,
        )
        if item.change_type == "extra" or base is None:
            serialized.append(
                _adjusted_slot_dict(
                    item,
                    all_classes,
                    teacher_name=teacher_name,
                    base=base,
                )
            )
            continue
        replacement = _adjusted_slot_dict(
            item,
            all_classes,
            teacher_name=teacher_name,
            base=base,
        )
        serialized = [replacement if slot["id"] == base["id"] else slot for slot in serialized]

    serialized.sort(
        key=lambda slot: (
            slot["start_time"],
            _period_sort_key(slot["period_type"], slot["period_no"]),
            slot["display_order"],
        )
    )
    now_hm = now_local.strftime("%H:%M")
    current_slot = next(
        (
            item
            for item in serialized
            if item["start_time"] <= now_hm < item["end_time"]
        ),
        None,
    )
    next_slot = next((item for item in serialized if item["start_time"] > now_hm), None)
    if not serialized:
        message = "今天没有课表安排" if version is not None or adjustments else "尚未导入课表"
    elif current_slot is not None:
        message = f"正在上 {current_slot['class_name']} {current_slot['subject_name']}"
    elif next_slot is not None:
        message = f"下一节 {next_slot['start_time']} {next_slot['class_name']} {next_slot['subject_name']}"
    else:
        message = f"今天还有 {len(serialized)} 节安排，已全部结束"
    return {
        "date": today,
        "weekday": weekday,
        "message": message,
        "semester": _semester_dict(semester),
        "current_slot": current_slot,
        "next_slot": next_slot,
        "today_slots": serialized,
    }
