"""S9 教学评价接口数据结构：试卷、题目、批改记录与逐题得分。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

GradingQuestionType = Literal["choice", "multi", "judge", "blank", "fill", "solution"]
PaperType = Literal["exam", "homework", "practice"]
MultiRule = Literal["half", "fixed", "each", "zero"]
BlankRule = Literal["each", "all"]
GradingSource = Literal["manual", "xlsx", "ai"]
GradingStatus = Literal["draft", "reviewed", "confirmed"]
Difficulty = Literal["easy", "medium", "hard"]


class AssessmentQuestionIn(BaseModel):
    sequence: int | None = Field(default=None, ge=1)
    question_no: str = Field(default="", max_length=40)
    question_type: GradingQuestionType = "solution"
    prompt: str = ""
    options: list[str] = Field(default_factory=list)
    answer: str = ""
    score: float = Field(default=0, ge=0, le=1000)
    sub_scores: str = Field(default="", max_length=120)
    multi_rule: MultiRule = "half"
    blank_rule: BlankRule = "each"
    blank_count: int = Field(default=1, ge=1, le=50)
    partial_score: float | None = Field(default=None, ge=0, le=1000)
    knowledge_points: list[str] = Field(default_factory=list)
    difficulty: Difficulty = "medium"
    explanation: str = ""


class AssessmentQuestionUpdateIn(BaseModel):
    sequence: int | None = Field(default=None, ge=1)
    question_no: str | None = Field(default=None, max_length=40)
    question_type: GradingQuestionType | None = None
    prompt: str | None = None
    options: list[str] | None = None
    answer: str | None = None
    score: float | None = Field(default=None, ge=0, le=1000)
    sub_scores: str | None = Field(default=None, max_length=120)
    multi_rule: MultiRule | None = None
    blank_rule: BlankRule | None = None
    blank_count: int | None = Field(default=None, ge=1, le=50)
    partial_score: float | None = Field(default=None, ge=0, le=1000)
    knowledge_points: list[str] | None = None
    difficulty: Difficulty | None = None
    explanation: str | None = None


class AssessmentQuestionOut(BaseModel):
    id: str
    paper_id: str
    sequence: int
    question_no: str = ""
    question_type: str
    prompt: str = ""
    options: list[str] = Field(default_factory=list)
    answer: str = ""
    score: float
    sub_scores: str = ""
    multi_rule: str = "half"
    blank_rule: str = "each"
    blank_count: int = 1
    partial_score: float | None = None
    knowledge_points: list[str] = Field(default_factory=list)
    difficulty: str = "medium"
    explanation: str = ""
    created_at: datetime
    updated_at: datetime


class AssessmentPaperCreateIn(BaseModel):
    exam_id: str | None = None
    assignment_id: str | None = None
    class_id: str | None = None
    title: str = Field(min_length=1, max_length=160)
    paper_type: PaperType = "exam"
    subject_name: str = Field(default="数学", max_length=80)
    paper_date: date | None = None
    pass_score: float | None = Field(default=None, ge=0, le=1000)
    wrong_threshold: float = Field(default=0.6, ge=0, le=1)
    description: str = ""
    questions: list[AssessmentQuestionIn] = Field(default_factory=list)


class AssessmentPaperUpdateIn(BaseModel):
    exam_id: str | None = None
    assignment_id: str | None = None
    class_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    paper_type: PaperType | None = None
    subject_name: str | None = Field(default=None, max_length=80)
    paper_date: date | None = None
    pass_score: float | None = Field(default=None, ge=0, le=1000)
    wrong_threshold: float | None = Field(default=None, ge=0, le=1)
    description: str | None = None


class AssessmentPaperOut(BaseModel):
    id: str
    exam_id: str | None = None
    exam_name: str | None = None
    assignment_id: str | None = None
    class_id: str | None = None
    class_name: str | None = None
    title: str
    paper_type: str
    subject_name: str
    paper_date: date
    full_score: float = 0.0
    pass_score: float = 0.0
    wrong_threshold: float = 0.6
    description: str = ""
    question_count: int = 0
    created_at: datetime
    updated_at: datetime


class AssessmentPaperDetailOut(AssessmentPaperOut):
    questions: list[AssessmentQuestionOut] = Field(default_factory=list)


class GradingItemIn(BaseModel):
    question_id: str
    student_answer: str = ""
    awarded_parts: list[float] = Field(default_factory=list)


class GradingRecordCreateIn(BaseModel):
    student_id: str | None = None
    student_no: str = Field(default="", max_length=40)
    student_name: str = Field(default="", max_length=80)
    source: GradingSource = "manual"
    status: GradingStatus | None = None
    note: str = ""
    items: list[GradingItemIn] = Field(default_factory=list)


class GradingItemOut(BaseModel):
    id: str
    question_id: str
    question_no: str = ""
    question_type: str = ""
    sequence: int = 0
    student_answer: str = ""
    normalized_answer: str = ""
    awarded_parts: list[float] = Field(default_factory=list)
    score: float = 0.0
    full_score: float = 0.0
    score_rate: float = 0.0
    is_full_mark: bool = False
    is_wrong: bool = False
    is_blank: bool = False
    needs_grading: bool = False
    detail: str = ""
    graded_at: datetime | None = None


class GradingRecordOut(BaseModel):
    id: str
    paper_id: str
    class_id: str | None = None
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    source: str
    status: str
    total_score: float = 0.0
    full_score: float = 0.0
    graded_question_count: int = 0
    question_count: int = 0
    needs_grading_count: int = 0
    wrong_count: int = 0
    note: str = ""
    graded_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    items: list[GradingItemOut] = Field(default_factory=list)


class GradingRecalculateOut(BaseModel):
    paper_id: str
    recalculated_count: int = 0
    changed_count: int = 0
    message: str = ""


class GradingRecordUpdateIn(BaseModel):
    student_id: str | None = None
    student_no: str | None = Field(default=None, max_length=40)
    student_name: str | None = Field(default=None, max_length=80)
    status: GradingStatus | None = None
    note: str | None = None
    items: list[GradingItemIn] | None = None


class GradingConfirmIn(BaseModel):
    record_ids: list[str] = Field(default_factory=list)


class GradingConfirmSkippedOut(BaseModel):
    record_id: str
    student_name: str = ""
    reason: str = ""


class GradingConfirmOut(BaseModel):
    paper_id: str
    confirmed_count: int = 0
    skipped_count: int = 0
    skipped: list[GradingConfirmSkippedOut] = Field(default_factory=list)
    message: str = ""


class GradingWorkbenchStudentOut(BaseModel):
    student_id: str
    student_no: str = ""
    student_name: str = ""
    record_id: str | None = None
    status: str = "ungraded"
    source: str | None = None
    total_score: float | None = None
    wrong_count: int = 0
    needs_grading_count: int = 0
    updated_at: datetime | None = None


class GradingWorkbenchPendingOut(BaseModel):
    record_id: str
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    source: str = ""
    status: str = ""
    total_score: float = 0.0
    wrong_count: int = 0
    needs_grading_count: int = 0
    updated_at: datetime | None = None
    reason: str = ""


class GradingWorkbenchSummaryOut(BaseModel):
    total_students: int = 0
    graded: int = 0
    ungraded: int = 0
    draft: int = 0
    reviewed: int = 0
    confirmed: int = 0
    pending_count: int = 0
    needs_review_count: int = 0
    all_confirmed: bool = False
    ready_for_import: bool = False


class GradingWorkbenchOut(BaseModel):
    paper: AssessmentPaperOut
    questions: list[AssessmentQuestionOut] = Field(default_factory=list)
    students: list[GradingWorkbenchStudentOut] = Field(default_factory=list)
    pending_records: list[GradingWorkbenchPendingOut] = Field(default_factory=list)
    summary: GradingWorkbenchSummaryOut


class GradingImportExamIn(BaseModel):
    exam_id: str | None = None


class GradingImportRecordBriefOut(BaseModel):
    record_id: str
    student_name: str = ""
    status: str = ""


class GradingImportExamOut(BaseModel):
    paper_id: str
    exam_id: str
    exam_name: str
    created_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0
    skipped_records: list[GradingImportRecordBriefOut] = Field(default_factory=list)
    recorded_count: int = 0
    missing_count: int = 0
    message: str = ""


class GradingImportAssignmentIn(BaseModel):
    assignment_id: str | None = None


class GradingUnsubmittedStudentOut(BaseModel):
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""


class GradingImportAssignmentOut(BaseModel):
    paper_id: str
    assignment_id: str
    assignment_title: str
    created_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0
    skipped_records: list[GradingImportRecordBriefOut] = Field(default_factory=list)
    submitted_count: int = 0
    graded_count: int = 0
    unsubmitted_count: int = 0
    unsubmitted_students: list[GradingUnsubmittedStudentOut] = Field(default_factory=list)
    message: str = ""


class AssignmentSubmissionOut(BaseModel):
    id: str
    assignment_id: str
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    status: str = "unsubmitted"
    score: float | None = None
    grading_record_id: str | None = None
    note: str = ""
    created_at: datetime
    updated_at: datetime


class AssignmentSubmissionUpdateIn(BaseModel):
    status: Literal["unsubmitted", "submitted", "graded", "excellent", "needs_correction"] | None = None
    score: float | None = Field(default=None, ge=0, le=1000)
    note: str | None = None


class AssignmentSubmissionSummaryOut(BaseModel):
    total_students: int = 0
    submitted_count: int = 0
    graded_count: int = 0
    unsubmitted_count: int = 0
    excellent_count: int = 0
    needs_correction_count: int = 0


class AssignmentSubmissionsOut(BaseModel):
    assignment_id: str
    assignment_title: str
    summary: AssignmentSubmissionSummaryOut
    items: list[AssignmentSubmissionOut] = Field(default_factory=list)
