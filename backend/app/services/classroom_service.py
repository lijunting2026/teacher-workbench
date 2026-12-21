"""班级工作台业务逻辑：名册、座位表、时间轴、班级周报与家校沟通。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import hashlib
import json
import math
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.core.time import local_now, utcnow
from app.models import (
    Assignment,
    ClassWeeklyReport,
    ClassroomLayout,
    Exam,
    FamilyContactRecord,
    SchoolClass,
    SeatAssignment,
    SeatChangeLog,
    Student,
    StudentTimelineRecord,
    TimetableSlot,
    User,
)
from app.services import timetable_service
from app.services.errors import ClassError
from app.services.roster_parser import (
    ParsedRosterRow,
    RosterParseError,
    normalize_gender,
    normalize_student_no,
    parse_roster_workbook,
    roster_template_bytes,
)
from app.services.timetable_parser import normalize_class_name
from app.services.xlsx_reader import XlsxReadError, read_xlsx

TIMELINE_TYPES = (
    "score",
    "behavior",
    "communication",
    "activity",
    "assignment",
    "exam",
    "general",
)
CONTACT_CHANNELS = {
    "phone": "电话",
    "wechat": "微信",
    "interview": "面谈",
    "home_visit": "家访",
    "other": "其他",
}
CONTACT_STATUSES = {"draft", "recorded"}
WEEKDAY_NAMES = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _today() -> date:
    return local_now().date()


def _class_or_404(db: Session, class_id: str) -> SchoolClass:
    school_class = db.get(SchoolClass, class_id)
    if school_class is None:
        raise ClassError("班级不存在", 404)
    return school_class


def _natural_sort_key(value: str) -> tuple[Any, ...]:
    parts = re.split(r"(\d+)", value or "")
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.lower())
        for part in parts
        if part != ""
    )


def _extra_dict(student: Student) -> dict[str, str]:
    try:
        data = json.loads(student.extra_json or "{}")
    except (TypeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(key): str(value) for key, value in data.items()}


def _student_dict(student: Student, *, seat_label: str | None = None) -> dict[str, Any]:
    return {
        "id": student.id,
        "class_id": student.class_id,
        "student_no": student.student_no,
        "name": student.name,
        "gender": student.gender,
        "note": student.note or "",
        "extra": _extra_dict(student),
        "status": student.status,
        "deleted_at": student.deleted_at,
        "created_at": student.created_at,
        "updated_at": student.updated_at,
        "seat_label": seat_label,
    }


def _active_students(db: Session, user_id: str, class_id: str) -> list[Student]:
    students = db.scalars(
        select(Student).where(
            Student.owner_id == user_id,
            Student.class_id == class_id,
            Student.deleted_at.is_(None),
        )
    ).all()
    return sorted(
        students,
        key=lambda item: (
            _natural_sort_key(item.student_no),
            _natural_sort_key(item.name),
            item.id,
        ),
    )


def _deleted_students(db: Session, user_id: str, class_id: str) -> list[Student]:
    students = db.scalars(
        select(Student)
        .where(
            Student.owner_id == user_id,
            Student.class_id == class_id,
            Student.deleted_at.is_not(None),
        )
        .order_by(Student.deleted_at.desc())
    ).all()
    return list(students)


def _student_counts_by_class(
    db: Session,
    user_id: str,
    *,
    deleted: bool,
) -> dict[str, int]:
    query = (
        select(Student.class_id, func.count(Student.id))
        .where(Student.owner_id == user_id)
        .group_by(Student.class_id)
    )
    if deleted:
        query = query.where(Student.deleted_at.is_not(None))
    else:
        query = query.where(Student.deleted_at.is_(None))
    return {class_id: count for class_id, count in db.execute(query).all()}


def build_overview(db: Session, *, user: User) -> dict[str, Any]:
    classes = db.scalars(
        select(SchoolClass).order_by(
            SchoolClass.grade_name,
            SchoolClass.class_no,
            SchoolClass.name,
        )
    ).all()
    active_counts = _student_counts_by_class(db, user.id, deleted=False)
    recycle_counts = _student_counts_by_class(db, user.id, deleted=True)
    layout_class_ids = set(
        db.scalars(
            select(ClassroomLayout.class_id).where(ClassroomLayout.owner_id == user.id)
        ).all()
    )
    result = [
        {
            "id": item.id,
            "name": item.name,
            "grade_name": item.grade_name,
            "class_no": item.class_no,
            "student_count": active_counts.get(item.id, 0),
            "recycle_count": recycle_counts.get(item.id, 0),
            "has_layout": item.id in layout_class_ids,
        }
        for item in classes
    ]
    return {"classes": result, "total_classes": len(result)}


def create_class(
    db: Session,
    *,
    name: str,
    grade_name: str | None = None,
    class_no: int | None = None,
) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", "", name or "")
    if not cleaned:
        raise ClassError("班级名称不能为空", 400)
    parsed = normalize_class_name(cleaned)
    resolved_grade = (grade_name or "").strip() or (parsed.grade_name if parsed else "")
    resolved_no = class_no if class_no is not None else (parsed.class_no if parsed else None)
    if not resolved_grade:
        raise ClassError("请填写年级，或使用“高二4班”这样的班级名称", 400)
    if resolved_no is None:
        raise ClassError("无法识别班号，请填写班级名称或班号", 400)
    final_name = f"{resolved_grade}{resolved_no}班"
    existing = db.scalars(select(SchoolClass).where(SchoolClass.name == final_name)).first()
    if existing is not None:
        raise ClassError("该班级已存在", 409)
    school_class = SchoolClass(
        grade_name=resolved_grade,
        name=final_name,
        class_no=resolved_no,
    )
    db.add(school_class)
    db.commit()
    db.refresh(school_class)
    return {
        "id": school_class.id,
        "name": school_class.name,
        "grade_name": school_class.grade_name,
        "class_no": school_class.class_no,
        "student_count": 0,
        "recycle_count": 0,
        "has_layout": False,
    }


# ---------------------------------------------------------------------------
# 名册导入与回收站
# ---------------------------------------------------------------------------


def _parse_roster_content(
    content: bytes,
    *,
    sheet_name: str | None,
    header_row: int | None,
    mapping: dict[str, Any] | None,
):
    try:
        workbook = read_xlsx(content)
    except XlsxReadError as exc:
        raise ClassError(str(exc), 400) from exc
    try:
        return parse_roster_workbook(
            workbook,
            sheet_name=sheet_name,
            header_row=header_row,
            mapping=mapping,
        )
    except RosterParseError as exc:
        raise ClassError(str(exc), 400) from exc


def _roster_key(student_no: str, name: str) -> str:
    if student_no:
        return f"no:{student_no}"
    return f"name:{name}" if name else ""


def _evaluate_roster_rows(
    db: Session,
    user: User,
    class_id: str,
    parsed_rows: list[ParsedRosterRow],
) -> list[dict[str, Any]]:
    active = _active_students(db, user.id, class_id)
    deleted = _deleted_students(db, user.id, class_id)
    active_by_no = {item.student_no: item for item in active if item.student_no}
    active_by_name: dict[str, Student] = {}
    for item in active:
        active_by_name.setdefault(item.name, item)
    deleted_by_no = {item.student_no: item for item in deleted if item.student_no}
    deleted_by_name: dict[str, Student] = {}
    for item in deleted:
        deleted_by_name.setdefault(item.name, item)

    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for row in parsed_rows:
        name = row.name.strip()
        student_no = row.student_no.strip()
        status = "new"
        message = "可导入"
        existing_id: str | None = None
        existing_deleted = False
        if not name:
            status = "invalid"
            message = "缺少姓名，无法导入"
        else:
            key = _roster_key(student_no, name)
            existing = active_by_no.get(student_no) if student_no else active_by_name.get(name)
            recycled = (
                deleted_by_no.get(student_no)
                if student_no
                else deleted_by_name.get(name)
            )
            if key in seen:
                status = "duplicate"
                message = "文件内存在重复学生，将跳过"
                existing_id = existing.id if existing is not None else None
            elif existing is not None:
                status = "duplicate"
                message = f"名册中已有 {existing.name}，将跳过"
                existing_id = existing.id
            elif recycled is not None:
                status = "recycle"
                message = f"回收站已有 {recycled.name}，导入后将恢复"
                existing_id = recycled.id
                existing_deleted = True
            seen.add(key)
        result.append(
            {
                "row_no": row.row_no,
                "name": name,
                "student_no": student_no,
                "gender": row.gender,
                "note": row.note,
                "extra": row.extra,
                "status": status,
                "message": message,
                "existing_id": existing_id,
                "existing_deleted": existing_deleted,
            }
        )
    return result


def _roster_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    summary = {
        "total_rows": len(rows),
        "new_count": 0,
        "duplicate_count": 0,
        "recycle_count": 0,
        "invalid_count": 0,
        "importable_count": 0,
    }
    for row in rows:
        status = row["status"]
        if status == "new":
            summary["new_count"] += 1
        elif status == "duplicate":
            summary["duplicate_count"] += 1
        elif status == "recycle":
            summary["recycle_count"] += 1
        else:
            summary["invalid_count"] += 1
    summary["importable_count"] = summary["new_count"] + summary["recycle_count"]
    return summary


def preview_roster(
    db: Session,
    *,
    user: User,
    class_id: str,
    filename: str,
    content: bytes,
    sheet_name: str | None = None,
    header_row: int | None = None,
    mapping: dict[str, Any] | None = None,
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    parsed = _parse_roster_content(
        content,
        sheet_name=sheet_name,
        header_row=header_row,
        mapping=mapping,
    )
    rows = _evaluate_roster_rows(db, user, class_id, parsed.rows)
    issues = list(parsed.issues)
    if not rows:
        issues.append("工作表中没有解析到学生行，请检查表头行与字段映射")
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "filename": filename,
        "file_hash": hashlib.sha256(content).hexdigest(),
        "sheet": parsed.sheet,
        "sheets": parsed.sheets,
        "header_row": parsed.header_row,
        "columns": [
            {
                "index": column.index,
                "letter": column.letter,
                "label": column.label,
                "samples": column.samples,
            }
            for column in parsed.columns
        ],
        "mapping": parsed.mapping,
        "rows": rows,
        "summary": _roster_summary(rows),
        "issues": issues,
    }


def commit_roster(
    db: Session,
    *,
    user: User,
    class_id: str,
    filename: str,
    content: bytes,
    sheet_name: str | None = None,
    header_row: int | None = None,
    mapping: dict[str, Any] | None = None,
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    parsed = _parse_roster_content(
        content,
        sheet_name=sheet_name,
        header_row=header_row,
        mapping=mapping,
    )
    rows = _evaluate_roster_rows(db, user, class_id, parsed.rows)
    created_count = 0
    restored_count = 0
    skipped_count = 0
    failed_count = 0
    issues = list(parsed.issues)
    for row in rows:
        status = row["status"]
        if status == "invalid":
            failed_count += 1
            issues.append(f"第 {row['row_no']} 行：没有姓名，已跳过")
            continue
        if status == "duplicate":
            skipped_count += 1
            continue
        if status == "recycle":
            student = db.get(Student, row["existing_id"]) if row["existing_id"] else None
            if student is None:
                failed_count += 1
                issues.append(f"第 {row['row_no']} 行：回收站学生已不存在，未恢复")
                continue
            student.name = row["name"]
            student.student_no = row["student_no"]
            student.gender = row["gender"]
            student.note = row["note"] or None
            student.extra_json = json.dumps(row["extra"], ensure_ascii=False)
            student.deleted_at = None
            student.status = "active"
            student.updated_at = utcnow()
            restored_count += 1
            continue
        student = Student(
            owner_id=user.id,
            class_id=class_id,
            student_no=row["student_no"],
            name=row["name"],
            gender=row["gender"],
            note=row["note"] or None,
            extra_json=json.dumps(row["extra"], ensure_ascii=False),
            status="active",
        )
        db.add(student)
        created_count += 1
    db.flush()
    active = _active_students(db, user.id, class_id)
    if active:
        _sync_seating(db, user, school_class, active)
    db.commit()
    message = (
        f"名册导入完成：新增 {created_count} 人，恢复 {restored_count} 人，"
        f"跳过 {skipped_count} 人，失败 {failed_count} 人"
    )
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "filename": filename,
        "message": message,
        "total_rows": len(rows),
        "created_count": created_count,
        "restored_count": restored_count,
        "skipped_count": skipped_count,
        "failed_count": failed_count,
        "issues": issues,
    }


def roster_template() -> bytes:
    return roster_template_bytes()


def _seat_label_map(db: Session, user_id: str, class_id: str) -> dict[str, str]:
    layout = db.scalars(
        select(ClassroomLayout).where(
            ClassroomLayout.owner_id == user_id,
            ClassroomLayout.class_id == class_id,
        )
    ).first()
    if layout is None:
        return {}
    assignments = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user_id,
            SeatAssignment.class_id == class_id,
        )
    ).all()
    labels: dict[str, str] = {}
    for item in assignments:
        if 1 <= item.row_no <= layout.rows and 1 <= item.col_no <= layout.cols:
            seat_no = (item.row_no - 1) * layout.cols + item.col_no
            labels[item.student_id] = f"{seat_no:02d}"
    return labels


def list_roster(
    db: Session,
    *,
    user: User,
    class_id: str,
    search: str = "",
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    students = _active_students(db, user.id, class_id)
    if search.strip():
        needle = search.strip().lower()
        students = [
            item
            for item in students
            if needle in item.name.lower() or needle in item.student_no.lower()
        ]
    seat_labels = _seat_label_map(db, user.id, class_id)
    deleted_count = len(_deleted_students(db, user.id, class_id))
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "students": [
            _student_dict(item, seat_label=seat_labels.get(item.id)) for item in students
        ],
        "active_count": len(students),
        "male_count": sum(1 for item in students if item.gender == "男"),
        "female_count": sum(1 for item in students if item.gender == "女"),
        "recycle_count": deleted_count,
    }


def list_recycle_bin(db: Session, *, user: User, class_id: str) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    students = _deleted_students(db, user.id, class_id)
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "students": [_student_dict(item) for item in students],
        "count": len(students),
    }


def _owned_student(
    db: Session,
    user: User,
    student_id: str,
    *,
    include_deleted: bool = False,
) -> Student:
    student = db.get(Student, student_id)
    if student is None or student.owner_id != user.id:
        raise ClassError("学生不存在", 404)
    if not include_deleted and student.deleted_at is not None:
        raise ClassError("学生已在回收站中", 404)
    return student


def update_student(
    db: Session,
    *,
    user: User,
    student_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    student = _owned_student(db, user, student_id)
    if "student_no" in payload and payload["student_no"] is not None:
        candidate_no = normalize_student_no(str(payload["student_no"]))
        if candidate_no:
            conflict = db.scalars(
                select(Student).where(
                    Student.owner_id == user.id,
                    Student.class_id == student.class_id,
                    Student.deleted_at.is_(None),
                    Student.student_no == candidate_no,
                    Student.id != student.id,
                )
            ).first()
            if conflict is not None:
                raise ClassError("该学号已被班级内其他学生使用", 409)
        student.student_no = candidate_no
    if "name" in payload and payload["name"] is not None:
        name = str(payload["name"]).strip()
        if not name:
            raise ClassError("姓名不能为空", 400)
        student.name = name
    if "gender" in payload and payload["gender"] is not None:
        student.gender = normalize_gender(str(payload["gender"]))
    if "note" in payload:
        note = str(payload["note"]).strip() if payload["note"] is not None else ""
        student.note = note or None
    student.updated_at = utcnow()
    db.commit()
    db.refresh(student)
    seat_labels = _seat_label_map(db, user.id, student.class_id)
    return _student_dict(student, seat_label=seat_labels.get(student.id))


def delete_student(
    db: Session,
    *,
    user: User,
    student_id: str,
    confirm: bool,
) -> dict[str, Any]:
    if not confirm:
        raise ClassError("删除学生需要二次确认", 400)
    student = _owned_student(db, user, student_id)
    seat = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user.id,
            SeatAssignment.student_id == student.id,
        )
    ).first()
    seat_info: dict[str, Any] = {}
    if seat is not None:
        layout = db.scalars(
            select(ClassroomLayout).where(
                ClassroomLayout.owner_id == user.id,
                ClassroomLayout.class_id == student.class_id,
            )
        ).first()
        seat_info = {
            "row": seat.row_no,
            "col": seat.col_no,
            "label": (
                f"{((seat.row_no - 1) * layout.cols + seat.col_no):02d}"
                if layout is not None
                else None
            ),
        }
        db.delete(seat)
    student.deleted_at = utcnow()
    student.status = "deleted"
    student.updated_at = utcnow()
    db.add(
        SeatChangeLog(
            owner_id=user.id,
            class_id=student.class_id,
            action="student_delete",
            before_json=json.dumps(
                {"student_id": student.id, "name": student.name, "seat": seat_info},
                ensure_ascii=False,
            ),
            after_json="{}",
            note=f"移出 {student.name}，座位已释放，可在回收站恢复",
        )
    )
    layout = db.scalars(
        select(ClassroomLayout).where(
            ClassroomLayout.owner_id == user.id,
            ClassroomLayout.class_id == student.class_id,
        )
    ).first()
    if layout is not None:
        layout.updated_at = utcnow()
    db.commit()
    return {
        "ok": True,
        "student_id": student.id,
        "message": f"已将 {student.name} 移入回收站",
        "recycle_count": len(_deleted_students(db, user.id, student.class_id)),
    }


def restore_student(
    db: Session,
    *,
    user: User,
    student_id: str,
) -> dict[str, Any]:
    student = db.get(Student, student_id)
    if student is None or student.owner_id != user.id:
        raise ClassError("学生不存在", 404)
    if student.deleted_at is None:
        raise ClassError("该学生当前不在回收站", 400)
    student.deleted_at = None
    student.status = "active"
    student.updated_at = utcnow()
    db.flush()
    school_class = _class_or_404(db, student.class_id)
    active = _active_students(db, user.id, student.class_id)
    _sync_seating(db, user, school_class, active)
    db.add(
        SeatChangeLog(
            owner_id=user.id,
            class_id=student.class_id,
            action="student_restore",
            before_json="{}",
            after_json=json.dumps(
                {"student_id": student.id, "name": student.name},
                ensure_ascii=False,
            ),
            note=f"从回收站恢复 {student.name}，并自动安排空座",
        )
    )
    db.commit()
    seat_labels = _seat_label_map(db, user.id, student.class_id)
    return _student_dict(student, seat_label=seat_labels.get(student.id))


# ---------------------------------------------------------------------------
# 座位表
# ---------------------------------------------------------------------------


def _get_or_create_layout(
    db: Session,
    user: User,
    school_class: SchoolClass,
    student_count: int,
) -> ClassroomLayout:
    layout = db.scalars(
        select(ClassroomLayout).where(
            ClassroomLayout.owner_id == user.id,
            ClassroomLayout.class_id == school_class.id,
        )
    ).first()
    if layout is None:
        cols = 8
        rows = max(6, math.ceil(max(student_count, 1) / cols))
        layout = ClassroomLayout(
            owner_id=user.id,
            class_id=school_class.id,
            rows=min(rows, 15),
            cols=cols,
        )
        db.add(layout)
        db.flush()
        return layout
    if student_count > layout.rows * layout.cols:
        while layout.rows * layout.cols < student_count and layout.rows < 15:
            layout.rows += 1
        while layout.rows * layout.cols < student_count and layout.cols < 15:
            layout.cols += 1
        if layout.rows * layout.cols < student_count:
            raise ClassError("学生人数超过 225 人，当前座位表最多支持 15×15 个座位", 400)
        layout.updated_at = utcnow()
        db.flush()
    return layout


def _ensure_assignments(
    db: Session,
    user: User,
    layout: ClassroomLayout,
    students: list[Student],
) -> None:
    active_by_id = {item.id: item for item in students}
    assignments = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user.id,
            SeatAssignment.class_id == layout.class_id,
        )
    ).all()
    assigned_students: set[str] = set()
    occupied: set[tuple[int, int]] = set()
    for assignment in assignments:
        if (
            assignment.student_id not in active_by_id
            or not (1 <= assignment.row_no <= layout.rows)
            or not (1 <= assignment.col_no <= layout.cols)
        ):
            db.delete(assignment)
            continue
        if assignment.student_id in assigned_students:
            db.delete(assignment)
            continue
        assigned_students.add(assignment.student_id)
        occupied.add((assignment.row_no, assignment.col_no))
    db.flush()
    for student in students:
        if student.id in assigned_students:
            continue
        placed = False
        for row in range(1, layout.rows + 1):
            for col in range(1, layout.cols + 1):
                if (row, col) in occupied:
                    continue
                db.add(
                    SeatAssignment(
                        owner_id=user.id,
                        class_id=layout.class_id,
                        student_id=student.id,
                        row_no=row,
                        col_no=col,
                    )
                )
                occupied.add((row, col))
                assigned_students.add(student.id)
                placed = True
                break
            if placed:
                break
        if not placed:
            raise ClassError("座位容量不足，无法为全部学生安排座位", 400)
    db.flush()


def _sync_seating(
    db: Session,
    user: User,
    school_class: SchoolClass,
    students: list[Student],
) -> ClassroomLayout:
    layout = _get_or_create_layout(db, user, school_class, len(students))
    if students:
        _ensure_assignments(db, user, layout, students)
    return layout


def _layout_dict(layout: ClassroomLayout) -> dict[str, Any]:
    return {
        "rows": layout.rows,
        "cols": layout.cols,
        "aisle_every": layout.aisle_every,
        "podium_position": layout.podium_position,
        "show_student_no": layout.show_student_no,
        "show_seat_no": layout.show_seat_no,
        "print_orientation": layout.print_orientation,
        "print_margin_mm": layout.print_margin_mm,
    }


def build_seating(db: Session, *, user: User, class_id: str) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    students = _active_students(db, user.id, class_id)
    layout = _sync_seating(db, user, school_class, students)
    db.commit()
    db.refresh(layout)
    assignments = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user.id,
            SeatAssignment.class_id == class_id,
        )
    ).all()
    student_map = {item.id: item for item in students}
    assignment_map: dict[tuple[int, int], SeatAssignment] = {
        (item.row_no, item.col_no): item for item in assignments
    }
    cells: list[dict[str, Any]] = []
    assigned_student_ids: set[str] = set()
    for row in range(1, layout.rows + 1):
        for col in range(1, layout.cols + 1):
            seat_no = (row - 1) * layout.cols + col
            assignment = assignment_map.get((row, col))
            student = student_map.get(assignment.student_id) if assignment else None
            if student is not None:
                assigned_student_ids.add(student.id)
            cells.append(
                {
                    "row": row,
                    "col": col,
                    "seat_no": seat_no,
                    "seat_label": f"{seat_no:02d}",
                    "student": (
                        {
                            "id": student.id,
                            "name": student.name,
                            "student_no": student.student_no,
                            "gender": student.gender,
                        }
                        if student is not None
                        else None
                    ),
                }
            )
    logs = db.scalars(
        select(SeatChangeLog)
        .where(
            SeatChangeLog.owner_id == user.id,
            SeatChangeLog.class_id == class_id,
        )
        .order_by(SeatChangeLog.created_at.desc())
        .limit(12)
    ).all()
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "layout": _layout_dict(layout),
        "cells": cells,
        "student_count": len(students),
        "seat_count": layout.rows * layout.cols,
        "unseated_count": sum(1 for item in students if item.id not in assigned_student_ids),
        "updated_at": layout.updated_at,
        "logs": [
            {
                "id": item.id,
                "action": item.action,
                "note": item.note or "",
                "created_at": item.created_at,
            }
            for item in logs
        ],
    }


def update_seating_layout(
    db: Session,
    *,
    user: User,
    class_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    students = _active_students(db, user.id, class_id)
    layout = _sync_seating(db, user, school_class, students)
    next_rows = int(payload.get("rows", layout.rows))
    next_cols = int(payload.get("cols", layout.cols))
    if next_rows * next_cols < len(students):
        raise ClassError(
            f"当前有 {len(students)} 名学生，至少需要 {len(students)} 个座位，请增加行数或列数",
            400,
        )
    next_margin = int(payload.get("print_margin_mm", layout.print_margin_mm))
    if next_margin < 10:
        raise ClassError("打印页边距不能小于 10mm", 400)
    for field in (
        "rows",
        "cols",
        "aisle_every",
        "podium_position",
        "show_student_no",
        "show_seat_no",
        "print_orientation",
        "print_margin_mm",
    ):
        if field in payload and payload[field] is not None:
            setattr(layout, field, payload[field])
    layout.updated_at = utcnow()
    db.flush()
    if students:
        _ensure_assignments(db, user, layout, students)
    db.add(
        SeatChangeLog(
            owner_id=user.id,
            class_id=class_id,
            action="layout_update",
            before_json="{}",
            after_json=json.dumps(_layout_dict(layout), ensure_ascii=False),
            note=(
                f"布局调整为 {layout.rows} 排 × {layout.cols} 列，"
                f"每 {layout.aisle_every} 列设过道，讲台在"
                f"{ {'front': '上方', 'back': '下方', 'left': '左侧', 'right': '右侧'}.get(layout.podium_position, layout.podium_position) }"
            ),
        )
    )
    db.commit()
    return build_seating(db, user=user, class_id=class_id)


def move_seat(
    db: Session,
    *,
    user: User,
    class_id: str,
    source_row: int,
    source_col: int,
    target_row: int,
    target_col: int,
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    students = _active_students(db, user.id, class_id)
    layout = _sync_seating(db, user, school_class, students)
    if not (1 <= source_row <= layout.rows and 1 <= source_col <= layout.cols):
        raise ClassError("源座位超出当前座位布局", 400)
    if not (1 <= target_row <= layout.rows and 1 <= target_col <= layout.cols):
        raise ClassError("目标座位超出当前座位布局", 400)
    if (source_row, source_col) == (target_row, target_col):
        return build_seating(db, user=user, class_id=class_id)
    source = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user.id,
            SeatAssignment.class_id == class_id,
            SeatAssignment.row_no == source_row,
            SeatAssignment.col_no == source_col,
        )
    ).first()
    if source is None:
        raise ClassError("源座位没有学生，无法移动", 400)
    target = db.scalars(
        select(SeatAssignment).where(
            SeatAssignment.owner_id == user.id,
            SeatAssignment.class_id == class_id,
            SeatAssignment.row_no == target_row,
            SeatAssignment.col_no == target_col,
        )
    ).first()
    source_student = db.get(Student, source.student_id)
    target_student = db.get(Student, target.student_id) if target is not None else None
    if source_student is None:
        raise ClassError("座位对应的学生不存在", 404)
    source_id = source.student_id
    target_id = target.student_id if target is not None else None
    db.delete(source)
    if target is not None:
        db.delete(target)
    db.flush()
    db.add(
        SeatAssignment(
            owner_id=user.id,
            class_id=class_id,
            student_id=source_id,
            row_no=target_row,
            col_no=target_col,
        )
    )
    if target_id is not None:
        db.add(
            SeatAssignment(
                owner_id=user.id,
                class_id=class_id,
                student_id=target_id,
                row_no=source_row,
                col_no=source_col,
            )
        )
    source_label = f"{((source_row - 1) * layout.cols + source_col):02d}"
    target_label = f"{((target_row - 1) * layout.cols + target_col):02d}"
    if target_student is not None:
        note = f"{source_student.name} ↔ {target_student.name}（{source_label} ↔ {target_label}）"
        action = "swap"
    else:
        note = f"{source_student.name} 从 {source_label} 移到空座 {target_label}"
        action = "move"
    layout.updated_at = utcnow()
    db.add(
        SeatChangeLog(
            owner_id=user.id,
            class_id=class_id,
            action=action,
            before_json=json.dumps(
                {
                    "source": {"row": source_row, "col": source_col, "student_id": source_id},
                    "target": (
                        {"row": target_row, "col": target_col, "student_id": target_id}
                        if target_id
                        else None
                    ),
                },
                ensure_ascii=False,
            ),
            after_json=json.dumps(
                {
                    "source": {"row": target_row, "col": target_col, "student_id": source_id},
                    "target": (
                        {"row": source_row, "col": source_col, "student_id": target_id}
                        if target_id
                        else None
                    ),
                },
                ensure_ascii=False,
            ),
            note=note,
        )
    )
    db.commit()
    return build_seating(db, user=user, class_id=class_id)


# ---------------------------------------------------------------------------
# 学生时间轴
# ---------------------------------------------------------------------------


def _timeline_record_dict(record: StudentTimelineRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "student_id": record.student_id,
        "record_type": record.record_type,
        "occurred_on": record.occurred_on,
        "title": record.title,
        "content": record.content or "",
        "subject_name": record.subject_name,
        "score": record.score,
        "source": "manual",
        "editable": True,
        "created_at": record.created_at,
    }


def _contact_as_timeline_item(
    contact: FamilyContactRecord,
    student_name: str,
) -> dict[str, Any]:
    channel_label = CONTACT_CHANNELS.get(contact.channel, contact.channel)
    topic = contact.topic.strip() or "家校沟通"
    return {
        "id": f"contact:{contact.id}",
        "student_id": contact.student_id,
        "record_type": "communication",
        "occurred_on": contact.contact_date,
        "title": f"{channel_label} · {topic}",
        "content": contact.content.strip() or contact.draft.strip(),
        "subject_name": None,
        "score": None,
        "source": "family_contact",
        "editable": False,
        "created_at": contact.created_at,
    }


def build_student_timeline(
    db: Session,
    *,
    user: User,
    student_id: str,
) -> dict[str, Any]:
    student = _owned_student(db, user, student_id)
    seat_labels = _seat_label_map(db, user.id, student.class_id)
    records = db.scalars(
        select(StudentTimelineRecord)
        .where(
            StudentTimelineRecord.owner_id == user.id,
            StudentTimelineRecord.student_id == student.id,
        )
        .order_by(
            StudentTimelineRecord.occurred_on.desc(),
            StudentTimelineRecord.created_at.desc(),
        )
    ).all()
    contacts = db.scalars(
        select(FamilyContactRecord)
        .where(
            FamilyContactRecord.owner_id == user.id,
            FamilyContactRecord.student_id == student.id,
        )
        .order_by(
            FamilyContactRecord.contact_date.desc(),
            FamilyContactRecord.created_at.desc(),
        )
    ).all()
    items = [_timeline_record_dict(item) for item in records]
    items.extend(_contact_as_timeline_item(item, student.name) for item in contacts)
    items.sort(
        key=lambda item: (item["occurred_on"], item["created_at"]),
        reverse=True,
    )
    counts: dict[str, int] = {}
    for item in items:
        key = item["record_type"]
        counts[key] = counts.get(key, 0) + 1
    return {
        "student": _student_dict(student, seat_label=seat_labels.get(student.id)),
        "counts": counts,
        "items": items,
    }


def create_timeline_record(
    db: Session,
    *,
    user: User,
    student_id: str,
    record_type: str,
    occurred_on: date | None,
    title: str,
    content: str,
    subject_name: str | None,
    score: float | None,
) -> dict[str, Any]:
    student = _owned_student(db, user, student_id)
    if record_type not in TIMELINE_TYPES:
        raise ClassError("记录类型不在支持范围内", 400)
    cleaned_title = title.strip()
    if not cleaned_title:
        raise ClassError("请填写记录标题", 400)
    record = StudentTimelineRecord(
        owner_id=user.id,
        class_id=student.class_id,
        student_id=student.id,
        record_type=record_type,
        occurred_on=occurred_on or _today(),
        title=cleaned_title,
        content=content.strip(),
        subject_name=(subject_name or "").strip() or None,
        score=score if record_type == "score" else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _timeline_record_dict(record)


def delete_timeline_record(
    db: Session,
    *,
    user: User,
    record_id: str,
    confirm: bool,
) -> dict[str, Any]:
    if not confirm:
        raise ClassError("删除记录需要二次确认", 400)
    record = db.get(StudentTimelineRecord, record_id)
    if record is None or record.owner_id != user.id:
        raise ClassError("时间轴记录不存在", 404)
    db.delete(record)
    db.commit()
    return {"ok": True, "record_id": record_id}


# ---------------------------------------------------------------------------
# 家校沟通
# ---------------------------------------------------------------------------


def _contact_dict(contact: FamilyContactRecord, student_name: str) -> dict[str, Any]:
    return {
        "id": contact.id,
        "class_id": contact.class_id,
        "student_id": contact.student_id,
        "student_name": student_name,
        "channel": contact.channel,
        "contact_date": contact.contact_date,
        "contact_person": contact.contact_person,
        "topic": contact.topic,
        "content": contact.content,
        "draft": contact.draft,
        "follow_up": contact.follow_up,
        "status": contact.status,
        "created_at": contact.created_at,
        "updated_at": contact.updated_at,
    }


def _student_name_map(db: Session, user_id: str, class_id: str) -> dict[str, str]:
    rows = db.execute(
        select(Student.id, Student.name).where(
            Student.owner_id == user_id,
            Student.class_id == class_id,
        )
    ).all()
    return {row[0]: row[1] for row in rows}


def list_contacts(
    db: Session,
    *,
    user: User,
    class_id: str,
    student_id: str | None = None,
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    query = select(FamilyContactRecord).where(
        FamilyContactRecord.owner_id == user.id,
        FamilyContactRecord.class_id == class_id,
    )
    if student_id:
        query = query.where(FamilyContactRecord.student_id == student_id)
    contacts = db.scalars(
        query.order_by(
            FamilyContactRecord.contact_date.desc(),
            FamilyContactRecord.created_at.desc(),
        )
    ).all()
    names = _student_name_map(db, user.id, class_id)
    items = [_contact_dict(item, names.get(item.student_id, "未知学生")) for item in contacts]
    return {"class_id": school_class.id, "contacts": items, "count": len(items)}


def _validate_contact_student(
    db: Session,
    user: User,
    class_id: str,
    student_id: str,
) -> Student:
    student = _owned_student(db, user, student_id)
    if student.class_id != class_id:
        raise ClassError("该学生不属于当前班级", 400)
    return student


def create_contact(
    db: Session,
    *,
    user: User,
    class_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    _class_or_404(db, class_id)
    student = _validate_contact_student(db, user, class_id, payload["student_id"])
    channel = payload.get("channel", "phone")
    if channel not in CONTACT_CHANNELS:
        raise ClassError("不支持的沟通渠道", 400)
    status = payload.get("status", "recorded")
    if status not in CONTACT_STATUSES:
        raise ClassError("沟通状态必须是 draft 或 recorded", 400)
    content = (payload.get("content") or "").strip()
    draft = (payload.get("draft") or "").strip()
    if not content and not draft:
        raise ClassError("请填写沟通内容或沟通草稿", 400)
    contact = FamilyContactRecord(
        owner_id=user.id,
        class_id=class_id,
        student_id=student.id,
        channel=channel,
        contact_date=payload.get("contact_date") or _today(),
        contact_person=(payload.get("contact_person") or "").strip(),
        topic=(payload.get("topic") or "").strip(),
        content=content,
        draft=draft,
        follow_up=(payload.get("follow_up") or "").strip(),
        status=status,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return _contact_dict(contact, student.name)


def _owned_contact(db: Session, user: User, contact_id: str) -> FamilyContactRecord:
    contact = db.get(FamilyContactRecord, contact_id)
    if contact is None or contact.owner_id != user.id:
        raise ClassError("沟通记录不存在", 404)
    return contact


def update_contact(
    db: Session,
    *,
    user: User,
    contact_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    contact = _owned_contact(db, user, contact_id)
    if "channel" in payload and payload["channel"] is not None:
        if payload["channel"] not in CONTACT_CHANNELS:
            raise ClassError("不支持的沟通渠道", 400)
        contact.channel = payload["channel"]
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in CONTACT_STATUSES:
            raise ClassError("沟通状态必须是 draft 或 recorded", 400)
        contact.status = payload["status"]
    if "contact_date" in payload and payload["contact_date"] is not None:
        contact.contact_date = payload["contact_date"]
    for field in ("contact_person", "topic", "content", "draft", "follow_up"):
        if field in payload and payload[field] is not None:
            setattr(contact, field, str(payload[field]).strip())
    if not contact.content.strip() and not contact.draft.strip():
        raise ClassError("请填写沟通内容或沟通草稿", 400)
    contact.updated_at = utcnow()
    db.commit()
    db.refresh(contact)
    names = _student_name_map(db, user.id, contact.class_id)
    return _contact_dict(contact, names.get(contact.student_id, "未知学生"))


def delete_contact(
    db: Session,
    *,
    user: User,
    contact_id: str,
    confirm: bool,
) -> dict[str, Any]:
    if not confirm:
        raise ClassError("删除沟通记录需要二次确认", 400)
    contact = _owned_contact(db, user, contact_id)
    db.delete(contact)
    db.commit()
    return {"ok": True, "contact_id": contact_id}


def generate_contact_draft(
    db: Session,
    *,
    user: User,
    class_id: str,
    student_id: str,
    channel: str,
    topic: str,
    content: str,
) -> dict[str, str]:
    student = _validate_contact_student(db, user, class_id, student_id)
    if channel not in CONTACT_CHANNELS:
        raise ClassError("不支持的沟通渠道", 400)
    channel_label = CONTACT_CHANNELS[channel]
    teacher_name = user.display_name or user.username
    cleaned_topic = topic.strip() or "近期在校情况"
    cleaned_content = content.strip()
    if cleaned_content:
        body = f"具体情况：{cleaned_content}"
    else:
        body = "想和您同步一下孩子近期的在校情况，也听听您在家里的观察。"
    draft = (
        f"【{student.name}家长您好】\n"
        f"我是{teacher_name}老师。今天通过{channel_label}与您沟通“{cleaned_topic}”。\n"
        f"{body}\n"
        "后续如有需要，我会继续及时与您联系。感谢您的配合！"
    )
    return {"draft": draft}


# ---------------------------------------------------------------------------
# 班级周报
# ---------------------------------------------------------------------------


def _matches_week_pattern(slot: TimetableSlot, week_number: int) -> bool:
    if slot.week_pattern == "odd":
        return week_number % 2 == 1
    if slot.week_pattern == "even":
        return week_number % 2 == 0
    return True


def _build_weekly_sections(
    db: Session,
    *,
    user: User,
    school_class: SchoolClass,
    week_start: date,
    week_end: date,
    week_number: int,
) -> tuple[list[dict[str, Any]], bool]:
    semester = timetable_service.select_semester(db, None)
    version = timetable_service.get_active_version(db, semester)
    slots: list[TimetableSlot] = []
    if version is not None:
        raw_slots = db.scalars(
            select(TimetableSlot).where(
                TimetableSlot.version_id == version.id,
                TimetableSlot.class_id == school_class.id,
            )
        ).all()
        slots = [
            slot
            for slot in raw_slots
            if _matches_week_pattern(slot, week_number)
            and week_start <= week_start + timedelta(days=slot.weekday - 1) <= week_end
        ]
    slots.sort(key=lambda item: (item.weekday, item.start_time, item.display_order))

    day_groups: dict[int, list[str]] = {}
    subject_counts: dict[str, int] = {}
    regular_count = 0
    morning_count = 0
    evening_count = 0
    for slot in slots:
        if slot.period_type == "morning_test":
            label = "早测"
            morning_count += 1
        elif slot.period_type == "evening_study":
            label = "晚修"
            evening_count += 1
        else:
            label = slot.subject_name
            regular_count += 1
            subject_counts[slot.subject_name] = subject_counts.get(slot.subject_name, 0) + 1
        day_groups.setdefault(slot.weekday, []).append(label)
    course_items = [
        f"{WEEKDAY_NAMES[weekday - 1]}：{'、'.join(day_groups[weekday])}"
        for weekday in sorted(day_groups)
        if 1 <= weekday <= 7
    ]
    if slots:
        top_subjects = "、".join(
            f"{name} {count} 节"
            for name, count in sorted(
                subject_counts.items(),
                key=lambda pair: (-pair[1], pair[0]),
            )[:5]
        )
        course_summary = (
            f"本周共 {len(slots)} 节（常规 {regular_count} 节、早测 {morning_count} 次、"
            f"晚修 {evening_count} 次）"
        )
        if top_subjects:
            course_summary += f"；主要学科：{top_subjects}"
    else:
        course_summary = "本周暂无课表数据"

    class_students = db.scalars(
        select(Student).where(
            Student.owner_id == user.id,
            Student.class_id == school_class.id,
        )
    ).all()
    student_names = {item.id: item.name for item in class_students}
    records = db.scalars(
        select(StudentTimelineRecord)
        .where(
            StudentTimelineRecord.owner_id == user.id,
            StudentTimelineRecord.class_id == school_class.id,
            StudentTimelineRecord.occurred_on >= week_start,
            StudentTimelineRecord.occurred_on <= week_end,
        )
        .order_by(
            StudentTimelineRecord.occurred_on.desc(),
            StudentTimelineRecord.created_at.desc(),
        )
    ).all()
    assignment_items: list[str] = []
    exam_items: list[str] = []
    activity_items: list[str] = []
    for record in records:
        student_name = student_names.get(record.student_id, "未知学生")
        prefix = f"{record.occurred_on.strftime('%m-%d')} {student_name}："
        text = prefix + record.title
        if record.content.strip():
            snippet = record.content.strip().replace("\n", " ")
            text += f"（{snippet[:36]}{'…' if len(snippet) > 36 else ''}）"
        if record.record_type == "assignment":
            assignment_items.append(text)
        elif record.record_type in {"exam", "score"}:
            if record.score is not None:
                text += f" · {record.score:g} 分"
            exam_items.append(text)
        elif record.record_type in {"activity", "behavior", "general"}:
            activity_items.append(text)

    week_assignments = db.scalars(
        select(Assignment)
        .where(
            Assignment.owner_id == user.id,
            Assignment.class_id == school_class.id,
            Assignment.assigned_on >= week_start,
            Assignment.assigned_on <= week_end,
        )
        .order_by(Assignment.assigned_on.desc(), Assignment.created_at.desc())
    ).all()
    for item in week_assignments:
        detail = f"提交 {item.submitted_count} 人"
        if item.graded_count:
            detail += f"，已批 {item.graded_count} 人"
        assignment_items.append(
            f"{item.assigned_on.strftime('%m-%d')} 作业：{item.title}（{detail}）"
        )

    week_exams = db.scalars(
        select(Exam)
        .where(
            Exam.owner_id == user.id,
            Exam.class_id == school_class.id,
            Exam.exam_date >= week_start,
            Exam.exam_date <= week_end,
        )
        .order_by(Exam.exam_date.desc(), Exam.created_at.desc())
    ).all()
    for item in week_exams:
        exam_items.append(
            f"{item.exam_date.strftime('%m-%d')} 考试：{item.name}（满分 {item.full_score:g} 分）"
        )

    contacts = db.scalars(
        select(FamilyContactRecord)
        .where(
            FamilyContactRecord.owner_id == user.id,
            FamilyContactRecord.class_id == school_class.id,
            FamilyContactRecord.contact_date >= week_start,
            FamilyContactRecord.contact_date <= week_end,
        )
        .order_by(
            FamilyContactRecord.contact_date.desc(),
            FamilyContactRecord.created_at.desc(),
        )
    ).all()
    contact_items = [
        f"{item.contact_date.strftime('%m-%d')} "
        f"{student_names.get(item.student_id, '未知学生')}"
        f"（{CONTACT_CHANNELS.get(item.channel, item.channel)}）："
        f"{item.topic.strip() or (item.content.strip() or item.draft.strip())[:32]}"
        for item in contacts
    ]

    homework_exam_items = assignment_items + exam_items
    if homework_exam_items:
        homework_exam_summary = (
            f"本周记录作业 {len(assignment_items)} 条、考试/成绩 {len(exam_items)} 条"
        )
    else:
        homework_exam_summary = "本周暂无作业或考试记录"
    activity_summary = (
        f"本周记录活动与表现 {len(activity_items)} 条"
        if activity_items
        else "本周暂无活动与表现记录"
    )
    contact_summary = (
        f"本周共 {len(contact_items)} 次家校沟通"
        if contact_items
        else "本周暂无家校沟通记录"
    )
    sections = [
        {
            "key": "courses",
            "title": "本周课程",
            "summary": course_summary,
            "items": course_items,
            "count": len(slots),
        },
        {
            "key": "assignments_exams",
            "title": "作业与考试",
            "summary": homework_exam_summary,
            "items": homework_exam_items,
            "count": len(homework_exam_items),
        },
        {
            "key": "activities",
            "title": "活动与表现",
            "summary": activity_summary,
            "items": activity_items,
            "count": len(activity_items),
        },
        {
            "key": "contacts",
            "title": "家校沟通",
            "summary": contact_summary,
            "items": contact_items,
            "count": len(contact_items),
        },
    ]
    is_sufficient = bool(slots or records or contacts or week_assignments or week_exams)
    return sections, is_sufficient


def _render_weekly_content(
    *,
    class_name: str,
    week_start: date,
    week_end: date,
    sections: list[dict[str, Any]],
) -> str:
    numerals = ("一", "二", "三", "四", "五")
    lines = [f"{class_name} 班级周报（{week_start.isoformat()} 至 {week_end.isoformat()}）", ""]
    for index, section in enumerate(sections):
        numeral = numerals[index] if index < len(numerals) else str(index + 1)
        lines.append(f"{numeral}、{section['title']}")
        lines.append(section["summary"])
        for item in section["items"]:
            lines.append(f"- {item}")
        lines.append("")
    lines.append("说明：以上内容来自本周真实课表、班级记录与家校沟通记录，可在编辑区补充后再导出。")
    return "\n".join(lines)


def _saved_report_dict(
    report: ClassWeeklyReport,
    class_name: str,
) -> dict[str, Any]:
    return {
        "id": report.id,
        "class_id": report.class_id,
        "class_name": class_name,
        "week_start": report.week_start,
        "week_end": report.week_end,
        "title": report.title,
        "content": report.content,
        "status": report.status,
        "updated_at": report.updated_at,
    }


def build_weekly_report(
    db: Session,
    *,
    user: User,
    class_id: str,
    week_start: date | None = None,
) -> dict[str, Any]:
    school_class = _class_or_404(db, class_id)
    today = _today()
    target_week_start = _monday_of(week_start or today)
    week_end = target_week_start + timedelta(days=6)
    semester = timetable_service.select_semester(db, None)
    semester_monday = _monday_of(semester.start_date)
    week_number = ((target_week_start - semester_monday).days // 7) + 1
    sections, is_sufficient = _build_weekly_sections(
        db,
        user=user,
        school_class=school_class,
        week_start=target_week_start,
        week_end=week_end,
        week_number=week_number,
    )
    active_count = len(_active_students(db, user.id, class_id))
    if week_number >= 1:
        default_title = f"{school_class.name} 第{week_number}周班级周报"
    else:
        default_title = f"{school_class.name} 班级周报"
    default_content = _render_weekly_content(
        class_name=school_class.name,
        week_start=target_week_start,
        week_end=week_end,
        sections=sections,
    )
    saved = db.scalars(
        select(ClassWeeklyReport).where(
            ClassWeeklyReport.owner_id == user.id,
            ClassWeeklyReport.class_id == class_id,
            ClassWeeklyReport.week_start == target_week_start,
        )
    ).first()
    return {
        "class_id": school_class.id,
        "class_name": school_class.name,
        "week_start": target_week_start,
        "week_end": week_end,
        "week_number": week_number,
        "is_current_week": target_week_start == _monday_of(today),
        "is_sufficient": is_sufficient,
        "message": (
            "已根据本周真实课表、班级记录与沟通生成汇总。"
            if is_sufficient
            else "本周记录不足，暂未生成可编造内容。"
        ),
        "student_count": active_count,
        "sections": sections,
        "default_title": default_title,
        "default_content": default_content,
        "saved": _saved_report_dict(saved, school_class.name) if saved is not None else None,
    }


def save_weekly_report(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    school_class = _class_or_404(db, payload["class_id"])
    week_start = _monday_of(payload["week_start"])
    week_end = week_start + timedelta(days=6)
    title = (payload.get("title") or "").strip()
    if not title:
        raise ClassError("请填写周报标题", 400)
    status = payload.get("status", "draft")
    if status not in {"draft", "final"}:
        raise ClassError("周报状态必须是 draft 或 final", 400)
    report = db.scalars(
        select(ClassWeeklyReport).where(
            ClassWeeklyReport.owner_id == user.id,
            ClassWeeklyReport.class_id == school_class.id,
            ClassWeeklyReport.week_start == week_start,
        )
    ).first()
    if report is None:
        report = ClassWeeklyReport(
            owner_id=user.id,
            class_id=school_class.id,
            week_start=week_start,
            week_end=week_end,
        )
        db.add(report)
    report.week_end = week_end
    report.title = title
    report.content = payload.get("content") or ""
    report.status = status
    report.updated_at = utcnow()
    db.commit()
    db.refresh(report)
    return _saved_report_dict(report, school_class.name)


def export_weekly_report(
    db: Session,
    *,
    user: User,
    class_id: str,
    week_start: date | None = None,
) -> tuple[str, str]:
    report = build_weekly_report(db, user=user, class_id=class_id, week_start=week_start)
    saved = report["saved"]
    title = saved["title"] if saved else report["default_title"]
    content = saved["content"] if saved else report["default_content"]
    if not content.strip():
        content = report["default_content"]
    text = (
        f"{title}\n"
        f"{report['week_start'].isoformat()} 至 {report['week_end'].isoformat()}\n\n"
        f"{content.strip()}\n"
    )
    safe_class = re.sub(r'[\\/:*?"<>|]+', "_", report["class_name"])
    filename = f"{safe_class}-班级周报-{report['week_start'].isoformat()}.txt"
    return filename, text
