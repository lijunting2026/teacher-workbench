"""教学模块接口数据结构。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

LessonPlanStatus = Literal["draft", "ready", "archived"]
TermPlanStatus = Literal["planned", "in_progress", "done"]
AssignmentStatus = Literal["assigned", "collecting", "grading", "reviewed"]
ResourceType = Literal["courseware", "worksheet", "link", "video", "other"]
WrongDifficulty = Literal["easy", "medium", "hard"]
PrintDocType = Literal["exam", "homework", "practice"]
PaperOrientation = Literal["portrait", "landscape"]
PrintQuestionType = Literal["choice", "fill", "solution"]
AdjustmentType = Literal["swap", "substitute", "cancel", "extra"]
ReportScope = Literal["class", "student"]


class TeachingClassOut(BaseModel):
    id: str
    name: str
    grade_name: str
    class_no: int | None = None
    student_count: int = 0


class TeachingOverviewOut(BaseModel):
    lesson_plan_count: int = 0
    lesson_plan_draft_count: int = 0
    term_plan_count: int = 0
    term_plan_open_count: int = 0
    assignment_count: int = 0
    assignment_open_count: int = 0
    exam_count: int = 0
    resource_count: int = 0
    print_document_count: int = 0
    today_adjustment_count: int = 0
    classes: list[TeachingClassOut] = Field(default_factory=list)


class LessonPlanResourceBriefOut(BaseModel):
    id: str
    title: str
    resource_type: str
    tags: list[str] = Field(default_factory=list)


class WrongQuestionBriefOut(BaseModel):
    id: str
    question_no: str
    knowledge_point: str
    wrong_count: int
    total_count: int
    difficulty: str


class LessonPlanOut(BaseModel):
    id: str
    title: str
    subject_name: str
    grade_name: str | None = None
    class_id: str | None = None
    class_name: str | None = None
    lesson_date: date | None = None
    status: str
    objectives: str = ""
    key_points: str = ""
    difficulties: str = ""
    procedure: str = ""
    board_design: str = ""
    homework: str = ""
    reflection: str = ""
    weak_points: str = ""
    resource_ids: list[str] = Field(default_factory=list)
    resource_count: int = 0
    created_at: datetime
    updated_at: datetime


class LessonPlanDetailOut(LessonPlanOut):
    resources: list[LessonPlanResourceBriefOut] = Field(default_factory=list)
    wrong_questions: list[WrongQuestionBriefOut] = Field(default_factory=list)


class LessonPlanCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    subject_name: str = Field(default="数学", max_length=80)
    grade_name: str | None = Field(default=None, max_length=40)
    class_id: str | None = None
    lesson_date: date | None = None
    status: LessonPlanStatus = "draft"
    objectives: str = ""
    key_points: str = ""
    difficulties: str = ""
    procedure: str = ""
    board_design: str = ""
    homework: str = ""
    reflection: str = ""
    weak_points: str = ""
    resource_ids: list[str] = Field(default_factory=list)


class LessonPlanUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    subject_name: str | None = Field(default=None, max_length=80)
    grade_name: str | None = Field(default=None, max_length=40)
    class_id: str | None = None
    lesson_date: date | None = None
    status: LessonPlanStatus | None = None
    objectives: str | None = None
    key_points: str | None = None
    difficulties: str | None = None
    procedure: str | None = None
    board_design: str | None = None
    homework: str | None = None
    reflection: str | None = None
    weak_points: str | None = None
    resource_ids: list[str] | None = None


class TermPlanItemOut(BaseModel):
    id: str
    semester_label: str
    subject_name: str
    week_no: int | None = None
    title: str
    focus: str = ""
    status: str
    start_date: date | None = None
    end_date: date | None = None
    created_at: datetime
    updated_at: datetime


class TermPlanItemCreateIn(BaseModel):
    semester_label: str = Field(default="", max_length=80)
    subject_name: str = Field(default="数学", max_length=80)
    week_no: int | None = Field(default=None, ge=1, le=30)
    title: str = Field(min_length=1, max_length=160)
    focus: str = ""
    status: TermPlanStatus = "planned"
    start_date: date | None = None
    end_date: date | None = None


class TermPlanItemUpdateIn(BaseModel):
    semester_label: str | None = Field(default=None, max_length=80)
    subject_name: str | None = Field(default=None, max_length=80)
    week_no: int | None = Field(default=None, ge=1, le=30)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    focus: str | None = None
    status: TermPlanStatus | None = None
    start_date: date | None = None
    end_date: date | None = None


class TeachingResourceOut(BaseModel):
    id: str
    title: str
    resource_type: str
    subject_name: str = ""
    grade_name: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    external_url: str | None = None
    local_path: str | None = None
    content: str = ""
    favorite: bool = False
    use_count: int = 0
    last_used_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TeachingResourceCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    resource_type: ResourceType = "courseware"
    subject_name: str = Field(default="", max_length=80)
    grade_name: str = Field(default="", max_length=40)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    external_url: str | None = Field(default=None, max_length=500)
    local_path: str | None = Field(default=None, max_length=500)
    content: str = ""
    favorite: bool = False


class TeachingResourceUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    resource_type: ResourceType | None = None
    subject_name: str | None = Field(default=None, max_length=80)
    grade_name: str | None = Field(default=None, max_length=40)
    description: str | None = None
    tags: list[str] | None = None
    external_url: str | None = Field(default=None, max_length=500)
    local_path: str | None = Field(default=None, max_length=500)
    content: str | None = None
    favorite: bool | None = None


class AssignmentOut(BaseModel):
    id: str
    class_id: str | None = None
    class_name: str | None = None
    resource_id: str | None = None
    resource_title: str | None = None
    title: str
    subject_name: str
    description: str = ""
    assigned_on: date
    due_on: date | None = None
    status: str
    submitted_count: int = 0
    graded_count: int = 0
    total_students: int = 0
    submitted_rate: float = 0.0
    graded_rate: float = 0.0
    grading_notes: str = ""
    review_points: str = ""
    layered_plan: str = ""
    created_at: datetime
    updated_at: datetime


class AssignmentCreateIn(BaseModel):
    class_id: str | None = None
    resource_id: str | None = None
    title: str = Field(min_length=1, max_length=160)
    subject_name: str = Field(default="数学", max_length=80)
    description: str = ""
    assigned_on: date | None = None
    due_on: date | None = None
    status: AssignmentStatus = "assigned"
    submitted_count: int = Field(default=0, ge=0)
    graded_count: int = Field(default=0, ge=0)
    grading_notes: str = ""
    review_points: str = ""
    layered_plan: str = ""


class AssignmentUpdateIn(BaseModel):
    class_id: str | None = None
    resource_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    subject_name: str | None = Field(default=None, max_length=80)
    description: str | None = None
    assigned_on: date | None = None
    due_on: date | None = None
    status: AssignmentStatus | None = None
    submitted_count: int | None = Field(default=None, ge=0)
    graded_count: int | None = Field(default=None, ge=0)
    grading_notes: str | None = None
    review_points: str | None = None
    layered_plan: str | None = None


class ExamScoreOut(BaseModel):
    id: str
    student_id: str | None = None
    student_no: str = ""
    student_name: str
    score: float | None = None
    status: str
    source: str = "xlsx"
    updated_at: datetime


class ExamScoreUpdateIn(BaseModel):
    score: float | None = None
    status: Literal["recorded", "missing"] | None = None


class WrongQuestionOut(BaseModel):
    id: str
    exam_id: str | None = None
    exam_name: str | None = None
    class_id: str | None = None
    class_name: str | None = None
    lesson_plan_id: str | None = None
    lesson_plan_title: str | None = None
    question_no: str = ""
    knowledge_point: str
    question_type: str = "解答题"
    wrong_count: int = 0
    total_count: int = 0
    wrong_rate: float = 0.0
    difficulty: str = "medium"
    note: str = ""
    created_at: datetime
    updated_at: datetime


class WrongQuestionCreateIn(BaseModel):
    exam_id: str | None = None
    class_id: str | None = None
    lesson_plan_id: str | None = None
    question_no: str = Field(default="", max_length=40)
    knowledge_point: str = Field(min_length=1, max_length=120)
    question_type: str = Field(default="解答题", max_length=24)
    wrong_count: int = Field(default=0, ge=0)
    total_count: int = Field(default=0, ge=0)
    difficulty: WrongDifficulty = "medium"
    note: str = ""


class WrongQuestionUpdateIn(BaseModel):
    lesson_plan_id: str | None = None
    question_no: str | None = Field(default=None, max_length=40)
    knowledge_point: str | None = Field(default=None, min_length=1, max_length=120)
    question_type: str | None = Field(default=None, max_length=24)
    wrong_count: int | None = Field(default=None, ge=0)
    total_count: int | None = Field(default=None, ge=0)
    difficulty: WrongDifficulty | None = None
    note: str | None = None


class LearningReportOut(BaseModel):
    id: str
    exam_id: str | None = None
    class_id: str | None = None
    student_id: str | None = None
    scope: str
    title: str = ""
    content: str = ""
    updated_at: datetime


class LearningReportSaveIn(BaseModel):
    exam_id: str | None = None
    class_id: str | None = None
    student_id: str | None = None
    scope: ReportScope = "class"
    title: str = Field(default="", max_length=160)
    content: str = ""


class ExamOut(BaseModel):
    id: str
    class_id: str | None = None
    class_name: str | None = None
    name: str
    subject_name: str
    exam_date: date
    full_score: float
    pass_score: float
    description: str = ""
    score_total: int = 0
    recorded_count: int = 0
    missing_count: int = 0
    average: float | None = None
    highest: float | None = None
    lowest: float | None = None
    pass_rate: float | None = None
    excellent_rate: float | None = None
    wrong_question_count: int = 0
    created_at: datetime
    updated_at: datetime


class LearningReportDraftOut(BaseModel):
    title: str = ""
    content: str = ""


class LearningReportDraftIn(BaseModel):
    exam_id: str
    scope: ReportScope = "class"
    student_id: str | None = None


class ExamDetailOut(ExamOut):
    scores: list[ExamScoreOut] = Field(default_factory=list)
    wrong_questions: list[WrongQuestionOut] = Field(default_factory=list)
    learning_report: LearningReportOut | None = None


class ExamCreateIn(BaseModel):
    class_id: str | None = None
    name: str = Field(min_length=1, max_length=160)
    subject_name: str = Field(default="数学", max_length=80)
    exam_date: date | None = None
    full_score: float = Field(default=100.0, gt=0, le=1000)
    pass_score: float = Field(default=60.0, ge=0, le=1000)
    description: str = ""


class ExamUpdateIn(BaseModel):
    class_id: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=160)
    subject_name: str | None = Field(default=None, max_length=80)
    exam_date: date | None = None
    full_score: float | None = Field(default=None, gt=0, le=1000)
    pass_score: float | None = Field(default=None, ge=0, le=1000)
    description: str | None = None


class ScoreColumnOut(BaseModel):
    index: int
    letter: str
    label: str
    samples: list[str] = Field(default_factory=list)


class ScoreMappingOut(BaseModel):
    student_no: int | None = None
    student_name: int | None = None
    score: int | None = None


class ExamScorePreviewRowOut(BaseModel):
    row_no: int
    student_no: str = ""
    student_name: str = ""
    score: float | None = None
    status: str
    message: str
    existing_id: str | None = None


class ExamScoreSummaryOut(BaseModel):
    total_rows: int = 0
    new_count: int = 0
    update_count: int = 0
    unchanged_count: int = 0
    missing_count: int = 0
    error_count: int = 0
    importable_count: int = 0


class ExamScorePreviewOut(BaseModel):
    exam_id: str
    exam_name: str
    filename: str
    sheet: str
    sheets: list[str] = Field(default_factory=list)
    header_row: int = 1
    columns: list[ScoreColumnOut] = Field(default_factory=list)
    mapping: ScoreMappingOut
    rows: list[ExamScorePreviewRowOut] = Field(default_factory=list)
    summary: ExamScoreSummaryOut
    issues: list[str] = Field(default_factory=list)


class ExamScoreCommitOut(BaseModel):
    exam_id: str
    exam_name: str
    filename: str
    message: str
    total_rows: int = 0
    created_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    recorded_count: int = 0
    missing_count: int = 0
    issues: list[str] = Field(default_factory=list)


class PrintQuestionOut(BaseModel):
    number: str = ""
    question_type: str = "solution"
    prompt: str = ""
    score: float = 0.0
    answer_space_mm: int = 30
    options: list[str] = Field(default_factory=list)


class PrintQuestionIn(BaseModel):
    number: str = Field(default="", max_length=20)
    question_type: PrintQuestionType = "solution"
    prompt: str = ""
    score: float = Field(default=0.0, ge=0, le=1000)
    answer_space_mm: int = Field(default=30, ge=0, le=160)
    options: list[str] = Field(default_factory=list)


class PrintDocumentOut(BaseModel):
    id: str
    title: str
    doc_type: str
    subject_name: str
    class_name: str = ""
    exam_date: date | None = None
    duration_minutes: int | None = None
    orientation: str
    margin_mm: int
    header_text: str = ""
    footer_text: str = ""
    show_answer_card: bool = True
    answer_card_content: str = ""
    show_answer_page: bool = True
    answer_content: str = ""
    questions: list[PrintQuestionOut] = Field(default_factory=list)
    question_count: int = 0
    total_score: float = 0.0
    created_at: datetime
    updated_at: datetime


class PrintDocumentCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    doc_type: PrintDocType = "exam"
    subject_name: str = Field(default="数学", max_length=80)
    class_name: str = Field(default="", max_length=80)
    exam_date: date | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    orientation: PaperOrientation = "portrait"
    margin_mm: int = Field(default=15, ge=10, le=25)
    header_text: str = Field(default="", max_length=240)
    footer_text: str = Field(default="", max_length=240)
    show_answer_card: bool = True
    answer_card_content: str = ""
    show_answer_page: bool = True
    answer_content: str = ""
    questions: list[PrintQuestionIn] = Field(default_factory=list)


class PrintDocumentUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    doc_type: PrintDocType | None = None
    subject_name: str | None = Field(default=None, max_length=80)
    class_name: str | None = Field(default=None, max_length=80)
    exam_date: date | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    orientation: PaperOrientation | None = None
    margin_mm: int | None = Field(default=None, ge=10, le=25)
    header_text: str | None = Field(default=None, max_length=240)
    footer_text: str | None = Field(default=None, max_length=240)
    show_answer_card: bool | None = None
    answer_card_content: str | None = None
    show_answer_page: bool | None = None
    answer_content: str | None = None
    questions: list[PrintQuestionIn] | None = None


class TeachingAdjustmentOut(BaseModel):
    id: str
    base_slot_id: str | None = None
    change_date: date
    change_type: str
    change_type_label: str = ""
    class_id: str | None = None
    class_name: str = ""
    subject_name: str = ""
    start_time: str = ""
    end_time: str = ""
    room: str | None = None
    original_text: str = ""
    after_text: str = ""
    reason: str = ""
    confirmed_at: datetime | None = None
    created_at: datetime


class TeachingAdjustmentCreateIn(BaseModel):
    base_slot_id: str | None = None
    change_date: date
    change_type: AdjustmentType
    class_id: str | None = None
    class_name: str = Field(default="", max_length=80)
    subject_name: str = Field(default="", max_length=80)
    start_time: str = Field(default="", max_length=5)
    end_time: str = Field(default="", max_length=5)
    room: str | None = Field(default=None, max_length=160)
    reason: str = Field(default="", max_length=240)
    confirmed: bool = False
