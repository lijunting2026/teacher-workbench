"""班级工作台接口：班级上下文、名册、座位表、时间轴、周报与家校沟通。"""

from __future__ import annotations

from datetime import date
import json
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.classroom import (
    ClassCreateIn,
    ClassOverviewOut,
    ClassSummaryOut,
    FamilyContactCreateIn,
    FamilyContactDraftIn,
    FamilyContactDraftOut,
    FamilyContactListOut,
    FamilyContactOut,
    FamilyContactUpdateIn,
    RecycleListOut,
    RosterImportResultOut,
    RosterListOut,
    RosterPreviewOut,
    SeatingLayoutUpdateIn,
    SeatingOut,
    SeatMoveIn,
    StudentOut,
    StudentTimelineOut,
    StudentUpdateIn,
    TimelineCreateIn,
    TimelineRecordOut,
    WeeklyReportOut,
    WeeklyReportSaveIn,
    WeeklyReportSaveOut,
)
from app.services import classroom_service
from app.services.errors import ClassError

router = APIRouter(prefix="/class", tags=["class"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _parse_mapping(raw: str | None) -> dict[str, Any] | None:
    if raw is None or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ClassError("字段映射格式不正确", 400) from exc
    if not isinstance(data, dict):
        raise ClassError("字段映射格式不正确", 400)
    return data


@router.get("/overview", response_model=ClassOverviewOut)
def get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.build_overview(db, user=user)


@router.post("/classes", response_model=ClassSummaryOut)
def create_class(
    payload: ClassCreateIn,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.create_class(
        db,
        name=payload.name,
        grade_name=payload.grade_name,
        class_no=payload.class_no,
    )


@router.post("/roster/preview", response_model=RosterPreviewOut)
async def preview_roster(
    request: Request,
    class_id: str = Query(...),
    filename: str = Query(default="名册.xlsx"),
    sheet: str | None = Query(default=None),
    header_row: int | None = Query(default=None),
    mapping: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return classroom_service.preview_roster(
        db,
        user=user,
        class_id=class_id,
        filename=filename,
        content=content,
        sheet_name=sheet,
        header_row=header_row,
        mapping=_parse_mapping(mapping),
    )


@router.post("/roster/commit", response_model=RosterImportResultOut)
async def commit_roster(
    request: Request,
    class_id: str = Query(...),
    filename: str = Query(default="名册.xlsx"),
    sheet: str | None = Query(default=None),
    header_row: int | None = Query(default=None),
    mapping: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return classroom_service.commit_roster(
        db,
        user=user,
        class_id=class_id,
        filename=filename,
        content=content,
        sheet_name=sheet,
        header_row=header_row,
        mapping=_parse_mapping(mapping),
    )


@router.get("/roster/template")
def download_roster_template(_user: User = Depends(get_current_user)) -> Response:
    content = classroom_service.roster_template()
    filename = "名册模板.xlsx"
    return Response(
        content=content,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": (
                "attachment; filename=\"roster-template.xlsx\"; "
                f"filename*=UTF-8''{quote(filename)}"
            )
        },
    )


@router.get("/roster", response_model=RosterListOut)
def get_roster(
    class_id: str = Query(...),
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.list_roster(db, user=user, class_id=class_id, search=search)


@router.get("/roster/recycle", response_model=RecycleListOut)
def get_recycle_bin(
    class_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.list_recycle_bin(db, user=user, class_id=class_id)


@router.patch("/students/{student_id}", response_model=StudentOut)
def update_student(
    student_id: str,
    payload: StudentUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.update_student(
        db,
        user=user,
        student_id=student_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/students/{student_id}")
def delete_student(
    student_id: str,
    confirm: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.delete_student(
        db,
        user=user,
        student_id=student_id,
        confirm=confirm,
    )


@router.post("/students/{student_id}/restore", response_model=StudentOut)
def restore_student(
    student_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.restore_student(db, user=user, student_id=student_id)


@router.get("/students/{student_id}/timeline", response_model=StudentTimelineOut)
def get_student_timeline(
    student_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.build_student_timeline(db, user=user, student_id=student_id)


@router.post("/students/{student_id}/timeline", response_model=TimelineRecordOut)
def create_student_timeline_record(
    student_id: str,
    payload: TimelineCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.create_timeline_record(
        db,
        user=user,
        student_id=student_id,
        record_type=payload.record_type,
        occurred_on=payload.occurred_on,
        title=payload.title,
        content=payload.content,
        subject_name=payload.subject_name,
        score=payload.score,
    )


@router.delete("/timeline/{record_id}")
def delete_timeline_record(
    record_id: str,
    confirm: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.delete_timeline_record(
        db,
        user=user,
        record_id=record_id,
        confirm=confirm,
    )


@router.get("/seating", response_model=SeatingOut)
def get_seating(
    class_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.build_seating(db, user=user, class_id=class_id)


@router.patch("/seating/layout", response_model=SeatingOut)
def update_seating_layout(
    class_id: str = Query(...),
    payload: SeatingLayoutUpdateIn = ...,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.update_seating_layout(
        db,
        user=user,
        class_id=class_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.post("/seating/move", response_model=SeatingOut)
def move_seat(
    payload: SeatMoveIn,
    class_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.move_seat(
        db,
        user=user,
        class_id=class_id,
        source_row=payload.source_row,
        source_col=payload.source_col,
        target_row=payload.target_row,
        target_col=payload.target_col,
    )


@router.get("/family-contacts", response_model=FamilyContactListOut)
def get_family_contacts(
    class_id: str = Query(...),
    student_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.list_contacts(
        db,
        user=user,
        class_id=class_id,
        student_id=student_id,
    )


@router.post("/family-contacts", response_model=FamilyContactOut)
def create_family_contact(
    payload: FamilyContactCreateIn,
    class_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.create_contact(
        db,
        user=user,
        class_id=class_id,
        payload=payload.model_dump(),
    )


@router.post("/family-contacts/draft", response_model=FamilyContactDraftOut)
def draft_family_contact(
    payload: FamilyContactDraftIn,
    class_id: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.generate_contact_draft(
        db,
        user=user,
        class_id=class_id,
        student_id=payload.student_id,
        channel=payload.channel,
        topic=payload.topic,
        content=payload.content,
    )


@router.patch("/family-contacts/{contact_id}", response_model=FamilyContactOut)
def update_family_contact(
    contact_id: str,
    payload: FamilyContactUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.update_contact(
        db,
        user=user,
        contact_id=contact_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/family-contacts/{contact_id}")
def delete_family_contact(
    contact_id: str,
    confirm: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.delete_contact(
        db,
        user=user,
        contact_id=contact_id,
        confirm=confirm,
    )


@router.get("/weekly-report", response_model=WeeklyReportOut)
def get_weekly_report(
    class_id: str = Query(...),
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.build_weekly_report(
        db,
        user=user,
        class_id=class_id,
        week_start=week_start,
    )


@router.put("/weekly-report", response_model=WeeklyReportSaveOut)
def save_weekly_report(
    payload: WeeklyReportSaveIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return classroom_service.save_weekly_report(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.get("/weekly-report/export")
def export_weekly_report(
    class_id: str = Query(...),
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    filename, text = classroom_service.export_weekly_report(
        db,
        user=user,
        class_id=class_id,
        week_start=week_start,
    )
    return Response(
        content=text,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": (
                "attachment; filename=\"class-weekly.txt\"; "
                f"filename*=UTF-8''{quote(filename)}"
            )
        },
    )
