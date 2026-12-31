"""S9-7 AI 可选增强接口：状态、批改草稿、讲评、变式、评语与辅导计划。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.ai import (
    AiResponseOut,
    AiStatusOut,
    GradingDraftIn,
    LectureOutlineIn,
    PracticeDraftIn,
    StudentCommentIn,
    TutoringPlanIn,
)
from app.services import ai_service

router = APIRouter(prefix="/teaching/evaluation/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusOut)
def get_ai_status(
    _user: User = Depends(get_current_user),
) -> dict:
    return ai_service.ai_status()


@router.post("/grading-draft", response_model=AiResponseOut)
def create_grading_draft(
    payload: GradingDraftIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return ai_service.build_grading_draft(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/lecture-outline", response_model=AiResponseOut)
def create_lecture_outline(
    payload: LectureOutlineIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return ai_service.build_lecture_outline(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/practice-draft", response_model=AiResponseOut)
def create_practice_draft(
    payload: PracticeDraftIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return ai_service.build_practice_draft(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/student-comment", response_model=AiResponseOut)
def create_student_comment(
    payload: StudentCommentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return ai_service.build_student_comment(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.post("/tutoring-plan", response_model=AiResponseOut)
def create_tutoring_plan(
    payload: TutoringPlanIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return ai_service.build_tutoring_plan(
        db,
        user=user,
        payload=payload.model_dump(),
    )
