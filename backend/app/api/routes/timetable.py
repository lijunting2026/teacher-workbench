"""课表接口：学期、课表视图、导入预览与提交、早测晚修认领。"""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.timetable import (
    SemesterCreateIn,
    SemesterOut,
    SemesterUpdateIn,
    TimetableImportCommitOut,
    TimetableImportPreviewOut,
    TimetableMetaOut,
    TimetableSlotOut,
    TimetableTodayOut,
    TimetableWeekOut,
)
from app.services import timetable_service

router = APIRouter(prefix="/timetable", tags=["timetable"])


@router.get("/meta", response_model=TimetableMetaOut)
def get_meta(
    semester_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return timetable_service.build_meta(db, user=user, semester_id=semester_id)


@router.post("/semesters", response_model=SemesterOut)
def create_semester(
    payload: SemesterCreateIn,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    semester = timetable_service.create_semester(
        db,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
    )
    return timetable_service._semester_dict(semester)


@router.patch("/semesters/{semester_id}", response_model=SemesterOut)
def update_semester(
    semester_id: str,
    payload: SemesterUpdateIn,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    semester = timetable_service.update_semester(
        db,
        semester_id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return timetable_service._semester_dict(semester)


@router.get("/view", response_model=TimetableWeekOut)
def get_week_view(
    scope: Literal["personal", "class", "grade"] = Query(default="personal"),
    target_id: str | None = Query(default=None),
    target: str | None = Query(default=None),
    semester_id: str | None = Query(default=None),
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return timetable_service.build_week_view(
        db,
        user=user,
        scope=scope,
        target_id=target_id,
        target=target,
        week_start=week_start,
        semester_id=semester_id,
    )


@router.post("/import/preview", response_model=TimetableImportPreviewOut)
async def preview_import(
    request: Request,
    kind: Literal["grade", "teacher"] = Query(...),
    filename: str = Query(default="课表.xlsx"),
    teacher_block: int | None = Query(default=None),
    teacher_name: str | None = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return timetable_service.preview_import(
        db,
        kind=kind,
        filename=filename,
        content=content,
        teacher_block=teacher_block,
        teacher_name=teacher_name,
    )


@router.post("/import/commit", response_model=TimetableImportCommitOut)
async def commit_import(
    request: Request,
    kind: Literal["grade", "teacher"] = Query(...),
    filename: str = Query(default="课表.xlsx"),
    semester_id: str | None = Query(default=None),
    teacher_block: int | None = Query(default=None),
    teacher_name: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return timetable_service.commit_import(
        db,
        user=user,
        kind=kind,
        filename=filename,
        content=content,
        semester_id=semester_id,
        teacher_block=teacher_block,
        teacher_name=teacher_name,
    )


@router.post("/slots/{slot_id}/claim", response_model=TimetableSlotOut)
def claim_slot(
    slot_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return timetable_service.claim_slot(db, user=user, slot_id=slot_id)


@router.post("/slots/{slot_id}/release", response_model=TimetableSlotOut)
def release_slot(
    slot_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return timetable_service.release_slot(db, user=user, slot_id=slot_id)


@router.get("/today", response_model=TimetableTodayOut)
def get_today(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return timetable_service.build_today_briefing(db, user=user)
