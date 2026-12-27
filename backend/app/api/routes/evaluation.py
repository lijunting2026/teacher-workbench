"""教学评价接口：知识点树管理与错题四维分析。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.evaluation import (
    EvaluationAnalysisOut,
    ExamEvaluationOverviewOut,
    KnowledgePointCreateIn,
    KnowledgePointOut,
    KnowledgePointTreeNode,
    KnowledgePointUpdateIn,
    StudentProfileOut,
)
from app.services import comparison_service, evaluation_service

router = APIRouter(prefix="/teaching", tags=["evaluation"])


@router.get("/knowledge-points", response_model=list[KnowledgePointTreeNode])
def list_knowledge_points(
    subject_name: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return evaluation_service.list_knowledge_tree(
        db,
        user=user,
        subject_name=subject_name,
    )


@router.post("/knowledge-points", response_model=KnowledgePointOut)
def create_knowledge_point(
    payload: KnowledgePointCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return evaluation_service.create_knowledge_point(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/knowledge-points/{knowledge_point_id}", response_model=KnowledgePointOut)
def update_knowledge_point(
    knowledge_point_id: str,
    payload: KnowledgePointUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return evaluation_service.update_knowledge_point(
        db,
        user=user,
        knowledge_point_id=knowledge_point_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/evaluation/analysis", response_model=EvaluationAnalysisOut)
def get_evaluation_analysis(
    paper_id: str | None = Query(default=None),
    class_id: str | None = Query(default=None),
    exam_id: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    question_type: str | None = Query(default=None),
    paper_type: str | None = Query(default=None),
    subject_name: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return evaluation_service.build_evaluation_analysis(
        db,
        user=user,
        paper_id=paper_id,
        class_id=class_id,
        exam_id=exam_id,
        date_from=date_from,
        date_to=date_to,
        question_type=question_type,
        paper_type=paper_type,
        subject_name=subject_name,
    )


@router.get("/evaluation/exam-overview", response_model=ExamEvaluationOverviewOut)
def get_exam_evaluation_overview(
    exam_id: str = Query(...),
    trend_limit: int = Query(default=12, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return comparison_service.build_exam_overview(
        db,
        user=user,
        exam_id=exam_id,
        trend_limit=trend_limit,
    )


@router.get("/evaluation/student-profile", response_model=StudentProfileOut)
def get_student_evaluation_profile(
    student_id: str = Query(...),
    subject_name: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return comparison_service.build_student_profile(
        db,
        user=user,
        student_id=student_id,
        subject_name=subject_name,
    )
