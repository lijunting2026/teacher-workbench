"""教学评价接口：试卷题目、批改记录、自动判分与规则重算。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.grading import (
    AssignmentSubmissionOut,
    AssignmentSubmissionUpdateIn,
    AssignmentSubmissionsOut,
    AssessmentPaperCreateIn,
    AssessmentPaperDetailOut,
    AssessmentPaperOut,
    AssessmentPaperUpdateIn,
    AssessmentQuestionIn,
    AssessmentQuestionOut,
    AssessmentQuestionUpdateIn,
    GradingConfirmIn,
    GradingConfirmOut,
    GradingImportAssignmentIn,
    GradingImportAssignmentOut,
    GradingImportExamIn,
    GradingImportExamOut,
    GradingRecalculateOut,
    GradingRecordCreateIn,
    GradingRecordOut,
    GradingRecordUpdateIn,
    GradingWorkbenchOut,
)
from app.services import grading_service

router = APIRouter(prefix="/teaching", tags=["grading"])


@router.get("/assessment-papers", response_model=list[AssessmentPaperOut])
def list_assessment_papers(
    class_id: str | None = Query(default=None),
    paper_type: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return grading_service.list_papers(
        db,
        user=user,
        class_id=class_id,
        paper_type=paper_type,
    )


@router.post("/assessment-papers", response_model=AssessmentPaperDetailOut)
def create_assessment_paper(
    payload: AssessmentPaperCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.create_paper(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.get("/assessment-papers/{paper_id}", response_model=AssessmentPaperDetailOut)
def get_assessment_paper(
    paper_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.get_paper_detail(db, user=user, paper_id=paper_id)


@router.patch("/assessment-papers/{paper_id}", response_model=AssessmentPaperDetailOut)
def update_assessment_paper(
    paper_id: str,
    payload: AssessmentPaperUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.update_paper(
        db,
        user=user,
        paper_id=paper_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.post(
    "/assessment-papers/{paper_id}/questions",
    response_model=AssessmentQuestionOut,
)
def add_assessment_question(
    paper_id: str,
    payload: AssessmentQuestionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.add_question(
        db,
        user=user,
        paper_id=paper_id,
        payload=payload.model_dump(),
    )


@router.patch(
    "/assessment-papers/{paper_id}/questions/{question_id}",
    response_model=AssessmentQuestionOut,
)
def update_assessment_question(
    paper_id: str,
    question_id: str,
    payload: AssessmentQuestionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.update_question(
        db,
        user=user,
        paper_id=paper_id,
        question_id=question_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get(
    "/assessment-papers/{paper_id}/grading-records",
    response_model=list[GradingRecordOut],
)
def list_grading_records(
    paper_id: str,
    class_id: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return grading_service.list_grading_records(
        db,
        user=user,
        paper_id=paper_id,
        class_id=class_id,
        student_id=student_id,
    )


@router.post(
    "/assessment-papers/{paper_id}/grading-records",
    response_model=GradingRecordOut,
)
def create_grading_record(
    paper_id: str,
    payload: GradingRecordCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.create_grading_record(
        db,
        user=user,
        paper_id=paper_id,
        payload=payload.model_dump(),
    )


@router.post(
    "/assessment-papers/{paper_id}/recalculate",
    response_model=GradingRecalculateOut,
)
def recalculate_assessment_paper(
    paper_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.recalculate_paper(db, user=user, paper_id=paper_id)


@router.get("/grading-records/{record_id}", response_model=GradingRecordOut)
def get_grading_record(
    record_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.get_grading_record(db, user=user, record_id=record_id)


@router.get(
    "/assessment-papers/{paper_id}/grading-workbench",
    response_model=GradingWorkbenchOut,
)
def get_grading_workbench(
    paper_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.get_grading_workbench(db, user=user, paper_id=paper_id)


@router.post(
    "/assessment-papers/{paper_id}/grading-records/upsert",
    response_model=GradingRecordOut,
)
def upsert_grading_record(
    paper_id: str,
    payload: GradingRecordCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.upsert_grading_record(
        db,
        user=user,
        paper_id=paper_id,
        payload=payload.model_dump(),
    )


@router.patch("/grading-records/{record_id}", response_model=GradingRecordOut)
def update_grading_record(
    record_id: str,
    payload: GradingRecordUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.update_grading_record(
        db,
        user=user,
        record_id=record_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.post(
    "/assessment-papers/{paper_id}/grading-records/confirm",
    response_model=GradingConfirmOut,
)
def confirm_grading_records(
    paper_id: str,
    payload: GradingConfirmIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.confirm_grading_records(
        db,
        user=user,
        paper_id=paper_id,
        payload=payload.model_dump(),
    )


@router.post(
    "/assessment-papers/{paper_id}/import-to-exam",
    response_model=GradingImportExamOut,
)
def import_paper_to_exam(
    paper_id: str,
    payload: GradingImportExamIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.import_to_exam(
        db,
        user=user,
        paper_id=paper_id,
        exam_id=payload.exam_id,
    )


@router.post(
    "/assessment-papers/{paper_id}/import-to-assignment",
    response_model=GradingImportAssignmentOut,
)
def import_paper_to_assignment(
    paper_id: str,
    payload: GradingImportAssignmentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.import_to_assignment(
        db,
        user=user,
        paper_id=paper_id,
        assignment_id=payload.assignment_id,
    )


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=AssignmentSubmissionsOut,
)
def list_assignment_submissions(
    assignment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.list_assignment_submissions(
        db,
        user=user,
        assignment_id=assignment_id,
    )


@router.patch(
    "/assignments/{assignment_id}/submissions/{submission_id}",
    response_model=AssignmentSubmissionOut,
)
def update_assignment_submission(
    assignment_id: str,
    submission_id: str,
    payload: AssignmentSubmissionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return grading_service.update_assignment_submission(
        db,
        user=user,
        assignment_id=assignment_id,
        submission_id=submission_id,
        payload=payload.model_dump(exclude_unset=True),
    )
