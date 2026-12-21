"""教学接口：备课、作业、考试学情、打印、资源与调代课。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.teaching import (
    AssignmentCreateIn,
    AssignmentOut,
    AssignmentUpdateIn,
    ExamCreateIn,
    ExamDetailOut,
    ExamOut,
    ExamScoreCommitOut,
    ExamScoreOut,
    ExamScorePreviewOut,
    ExamScoreUpdateIn,
    ExamUpdateIn,
    LearningReportDraftIn,
    LearningReportDraftOut,
    LearningReportOut,
    LearningReportSaveIn,
    LessonPlanCreateIn,
    LessonPlanDetailOut,
    LessonPlanOut,
    LessonPlanUpdateIn,
    PrintDocumentCreateIn,
    PrintDocumentOut,
    PrintDocumentUpdateIn,
    TeachingAdjustmentCreateIn,
    TeachingAdjustmentOut,
    TeachingOverviewOut,
    TeachingResourceCreateIn,
    TeachingResourceOut,
    TeachingResourceUpdateIn,
    TermPlanItemCreateIn,
    TermPlanItemOut,
    TermPlanItemUpdateIn,
    WrongQuestionCreateIn,
    WrongQuestionOut,
    WrongQuestionUpdateIn,
)
from app.services import teaching_service

router = APIRouter(prefix="/teaching", tags=["teaching"])


@router.get("/overview", response_model=TeachingOverviewOut)
def get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.build_overview(db, user=user)


# ---------------------------------------------------------------------------
# 备课与学期计划
# ---------------------------------------------------------------------------


@router.get("/lesson-plans", response_model=list[LessonPlanOut])
def list_lesson_plans(
    class_id: str | None = Query(default=None),
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_lesson_plans(
        db,
        user=user,
        class_id=class_id,
        search=search,
    )


@router.post("/lesson-plans", response_model=LessonPlanOut)
def create_lesson_plan(
    payload: LessonPlanCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_lesson_plan(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.get("/lesson-plans/{lesson_id}", response_model=LessonPlanDetailOut)
def get_lesson_plan_detail(
    lesson_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.build_lesson_plan_detail(db, user=user, lesson_id=lesson_id)


@router.patch("/lesson-plans/{lesson_id}", response_model=LessonPlanOut)
def update_lesson_plan(
    lesson_id: str,
    payload: LessonPlanUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_lesson_plan(
        db,
        user=user,
        lesson_id=lesson_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/term-plan", response_model=list[TermPlanItemOut])
def list_term_plan(
    semester_label: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_term_plan(
        db,
        user=user,
        semester_label=semester_label,
    )


@router.post("/term-plan", response_model=TermPlanItemOut)
def create_term_plan_item(
    payload: TermPlanItemCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_term_plan_item(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/term-plan/{item_id}", response_model=TermPlanItemOut)
def update_term_plan_item(
    item_id: str,
    payload: TermPlanItemUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_term_plan_item(
        db,
        user=user,
        item_id=item_id,
        payload=payload.model_dump(exclude_unset=True),
    )


# ---------------------------------------------------------------------------
# 教学资源
# ---------------------------------------------------------------------------


@router.get("/resources", response_model=list[TeachingResourceOut])
def list_resources(
    resource_type: str | None = Query(default=None),
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_resources(
        db,
        user=user,
        resource_type=resource_type,
        search=search,
    )


@router.post("/resources", response_model=TeachingResourceOut)
def create_resource(
    payload: TeachingResourceCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_resource(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/resources/{resource_id}", response_model=TeachingResourceOut)
def update_resource(
    resource_id: str,
    payload: TeachingResourceUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_resource(
        db,
        user=user,
        resource_id=resource_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.post("/resources/{resource_id}/use", response_model=TeachingResourceOut)
def use_resource(
    resource_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.use_resource(db, user=user, resource_id=resource_id)


# ---------------------------------------------------------------------------
# 作业
# ---------------------------------------------------------------------------


@router.get("/assignments", response_model=list[AssignmentOut])
def list_assignments(
    class_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_assignments(
        db,
        user=user,
        class_id=class_id,
        status=status,
    )


@router.post("/assignments", response_model=AssignmentOut)
def create_assignment(
    payload: AssignmentCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_assignment(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    assignment_id: str,
    payload: AssignmentUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_assignment(
        db,
        user=user,
        assignment_id=assignment_id,
        payload=payload.model_dump(exclude_unset=True),
    )


# ---------------------------------------------------------------------------
# 考试、成绩与学情
# ---------------------------------------------------------------------------


@router.get("/exams", response_model=list[ExamOut])
def list_exams(
    class_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_exams(db, user=user, class_id=class_id)


@router.post("/exams", response_model=ExamOut)
def create_exam(
    payload: ExamCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_exam(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/exams/{exam_id}", response_model=ExamOut)
def update_exam(
    exam_id: str,
    payload: ExamUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_exam(
        db,
        user=user,
        exam_id=exam_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/exams/{exam_id}", response_model=ExamDetailOut)
def get_exam_detail(
    exam_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.build_exam_detail(db, user=user, exam_id=exam_id)


@router.post("/exams/{exam_id}/scores/preview", response_model=ExamScorePreviewOut)
async def preview_exam_scores(
    exam_id: str,
    request: Request,
    filename: str = Query(default="成绩表.xlsx"),
    sheet: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return teaching_service.preview_exam_scores(
        db,
        user=user,
        exam_id=exam_id,
        filename=filename,
        content=content,
        sheet_name=sheet,
    )


@router.post("/exams/{exam_id}/scores/commit", response_model=ExamScoreCommitOut)
async def commit_exam_scores(
    exam_id: str,
    request: Request,
    filename: str = Query(default="成绩表.xlsx"),
    sheet: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content = await request.body()
    return teaching_service.commit_exam_scores(
        db,
        user=user,
        exam_id=exam_id,
        filename=filename,
        content=content,
        sheet_name=sheet,
    )


@router.patch("/exams/{exam_id}/scores/{score_id}", response_model=ExamScoreOut)
def update_exam_score(
    exam_id: str,
    score_id: str,
    payload: ExamScoreUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_exam_score(
        db,
        user=user,
        exam_id=exam_id,
        score_id=score_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/wrong-questions", response_model=list[WrongQuestionOut])
def list_wrong_questions(
    exam_id: str | None = Query(default=None),
    class_id: str | None = Query(default=None),
    lesson_plan_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_wrong_questions(
        db,
        user=user,
        exam_id=exam_id,
        class_id=class_id,
        lesson_plan_id=lesson_plan_id,
    )


@router.post("/wrong-questions", response_model=WrongQuestionOut)
def create_wrong_question(
    payload: WrongQuestionCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_wrong_question(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/wrong-questions/{question_id}", response_model=WrongQuestionOut)
def update_wrong_question(
    question_id: str,
    payload: WrongQuestionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_wrong_question(
        db,
        user=user,
        question_id=question_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.get("/learning-reports", response_model=list[LearningReportOut])
def list_learning_reports(
    exam_id: str | None = Query(default=None),
    scope: str | None = Query(default=None),
    student_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_learning_reports(
        db,
        user=user,
        exam_id=exam_id,
        scope=scope,
        student_id=student_id,
    )


@router.post("/learning-reports/draft", response_model=LearningReportDraftOut)
def build_learning_report_draft(
    payload: LearningReportDraftIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.build_report_draft(
        db,
        user=user,
        exam_id=payload.exam_id,
        scope=payload.scope,
        student_id=payload.student_id,
    )


@router.post("/learning-reports", response_model=LearningReportOut)
def save_learning_report(
    payload: LearningReportSaveIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.save_learning_report(
        db,
        user=user,
        payload=payload.model_dump(),
    )


# ---------------------------------------------------------------------------
# 打印
# ---------------------------------------------------------------------------


@router.get("/print-documents", response_model=list[PrintDocumentOut])
def list_print_documents(
    doc_type: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_print_documents(db, user=user, doc_type=doc_type)


@router.post("/print-documents", response_model=PrintDocumentOut)
def create_print_document(
    payload: PrintDocumentCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_print_document(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/print-documents/{document_id}", response_model=PrintDocumentOut)
def update_print_document(
    document_id: str,
    payload: PrintDocumentUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.update_print_document(
        db,
        user=user,
        document_id=document_id,
        payload=payload.model_dump(exclude_unset=True),
    )


# ---------------------------------------------------------------------------
# 调代课
# ---------------------------------------------------------------------------


@router.get("/adjustments", response_model=list[TeachingAdjustmentOut])
def list_adjustments(
    change_date: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return teaching_service.list_adjustments(
        db,
        user=user,
        change_date=change_date,
    )


@router.post("/adjustments", response_model=TeachingAdjustmentOut)
def create_adjustment(
    payload: TeachingAdjustmentCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return teaching_service.create_adjustment(
        db,
        user=user,
        payload=payload.model_dump(),
    )
