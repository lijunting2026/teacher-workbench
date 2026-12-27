"""S9 教学评价分析接口数据结构：知识点树、错题四维聚合与知识掌握。"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class KnowledgePointCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    subject_name: str = Field(default="数学", max_length=80)
    parent_id: str | None = None
    description: str = ""
    sort_order: int = 0
    aliases: list[str] = Field(default_factory=list)


class KnowledgePointUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    subject_name: str | None = Field(default=None, max_length=80)
    parent_id: str | None = None
    description: str | None = None
    sort_order: int | None = None
    aliases: list[str] | None = None


class KnowledgePointOut(BaseModel):
    id: str
    name: str
    subject_name: str
    parent_id: str | None = None
    description: str = ""
    sort_order: int = 0
    aliases: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class KnowledgePointTreeNode(KnowledgePointOut):
    children: list["KnowledgePointTreeNode"] = Field(default_factory=list)


class CommonErrorOut(BaseModel):
    answer: str
    normalized_answer: str = ""
    count: int = 0
    rate: float = Field(default=0.0, description="占该范围错误作答的百分比")
    is_blank: bool = False


class StudentRefOut(BaseModel):
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    score: float = 0.0
    full_score: float = 0.0
    is_blank: bool = False


class QuestionTypeAnalysisOut(BaseModel):
    question_type: str
    label: str
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    question_count: int = 0


class WrongQuestionAnalysisOut(BaseModel):
    question_id: str
    paper_id: str
    paper_title: str
    paper_type: str
    subject_name: str = ""
    paper_date: date
    exam_id: str | None = None
    exam_name: str | None = None
    class_id: str | None = None
    class_name: str | None = None
    question_no: str = ""
    question_type: str
    question_type_label: str = ""
    prompt: str = ""
    full_score: float = 0.0
    knowledge_points: list[str] = Field(default_factory=list)
    resolved_knowledge_points: list[str] = Field(default_factory=list)
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    average_score: float = 0.0
    full_mark_count: int = 0
    blank_count: int = 0
    common_errors: list[CommonErrorOut] = Field(default_factory=list)
    wrong_students: list[StudentRefOut] = Field(default_factory=list)


class StudentWrongQuestionOut(BaseModel):
    question_id: str
    paper_id: str
    paper_title: str
    paper_date: date
    question_no: str = ""
    question_type: str
    prompt: str = ""
    knowledge_points: list[str] = Field(default_factory=list)
    resolved_knowledge_points: list[str] = Field(default_factory=list)
    score: float = 0.0
    full_score: float = 0.0
    is_blank: bool = False
    student_answer: str = ""
    normalized_answer: str = ""


class StudentWrongAnalysisOut(BaseModel):
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    paper_count: int = 0
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    question_count: int = 0
    wrong_questions: list[StudentWrongQuestionOut] = Field(default_factory=list)


class WeakQuestionOut(BaseModel):
    question_id: str
    paper_id: str
    paper_title: str
    paper_date: date
    question_no: str = ""
    question_type: str
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")


class KnowledgePointMasteryOut(BaseModel):
    knowledge_point_id: str
    name: str
    subject_name: str = ""
    parent_id: str | None = None
    full_path: str
    depth: int = 0
    sort_order: int = 0
    aliases: list[str] = Field(default_factory=list)
    direct_attempts: int = 0
    direct_wrong_count: int = 0
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    question_count: int = 0
    common_errors: list[CommonErrorOut] = Field(default_factory=list)
    weak_questions: list[WeakQuestionOut] = Field(default_factory=list)


class UnmappedKnowledgeOut(BaseModel):
    name: str
    subject_name: str = ""
    normalized_name: str = ""
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    question_count: int = 0
    common_errors: list[CommonErrorOut] = Field(default_factory=list)
    weak_questions: list[WeakQuestionOut] = Field(default_factory=list)


class EvaluationSummaryOut(BaseModel):
    paper_count: int = 0
    record_count: int = 0
    student_count: int = 0
    question_count: int = 0
    attempts: int = 0
    wrong_count: int = 0
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    knowledge_point_count: int = 0
    unmapped_knowledge_point_count: int = 0
    untagged_attempts: int = 0


class EvaluationAnalysisOut(BaseModel):
    summary: EvaluationSummaryOut
    by_question_type: list[QuestionTypeAnalysisOut] = Field(default_factory=list)
    by_question: list[WrongQuestionAnalysisOut] = Field(default_factory=list)
    by_student: list[StudentWrongAnalysisOut] = Field(default_factory=list)
    by_knowledge_point: list[KnowledgePointMasteryOut] = Field(default_factory=list)
    unmapped_knowledge_points: list[UnmappedKnowledgeOut] = Field(default_factory=list)


class DistributionBandOut(BaseModel):
    label: str
    lower: float = 0.0
    upper: float = 0.0
    count: int = 0
    rate: float = Field(default=0.0, description="占已录入人数的百分比")
    upper_inclusive: bool = False


class ExamItemScoreOut(BaseModel):
    question_id: str
    question_no: str = ""
    question_type: str = ""
    prompt: str = ""
    full_score: float = 0.0
    attempts: int = 0
    average_score: float = 0.0
    score_rate: float = Field(default=0.0, description="得分率百分比 0-100")
    wrong_rate: float = Field(default=0.0, description="错误率百分比 0-100")


class ExamEvaluationSummaryOut(BaseModel):
    exam_id: str
    exam_name: str
    subject_name: str = ""
    exam_date: date
    class_id: str | None = None
    class_name: str | None = None
    full_score: float = 0.0
    pass_score: float = 0.0
    excellent_line: float = 0.0
    low_score_line: float = 0.0
    score_total: int = 0
    recorded_count: int = 0
    missing_count: int = 0
    average: float | None = None
    average_score_rate: float | None = None
    highest: float | None = None
    lowest: float | None = None
    std_dev: float | None = None
    pass_rate: float | None = None
    excellent_rate: float | None = None
    low_rate: float | None = None
    distribution: list[DistributionBandOut] = Field(default_factory=list)
    item_scores: list[ExamItemScoreOut] = Field(default_factory=list)
    has_paper: bool = False
    paper_id: str | None = None
    paper_title: str | None = None
    sample_warning: str = ""


class ClassComparisonRowOut(BaseModel):
    exam_id: str
    class_id: str | None = None
    class_name: str
    is_current: bool = False
    rank: int | None = None
    score_total: int = 0
    recorded_count: int = 0
    missing_count: int = 0
    average: float | None = None
    average_score_rate: float | None = None
    pass_rate: float | None = None
    excellent_rate: float | None = None
    low_rate: float | None = None
    std_dev: float | None = None
    sample_warning: str = ""


class ClassComparisonOut(BaseModel):
    exam_name: str
    exam_date: date
    subject_name: str = ""
    full_score: float = 0.0
    pass_score: float = 0.0
    class_count: int = 0
    sample_warning: str = ""
    rows: list[ClassComparisonRowOut] = Field(default_factory=list)


class ExamTrendPointOut(BaseModel):
    exam_id: str
    exam_name: str
    exam_date: date
    full_score: float = 0.0
    recorded_count: int = 0
    missing_count: int = 0
    average: float | None = None
    average_score_rate: float | None = None
    pass_rate: float | None = None
    excellent_rate: float | None = None
    low_rate: float | None = None
    std_dev: float | None = None
    class_rank: int | None = None
    class_count: int = 0


class ExamTrendOut(BaseModel):
    class_id: str | None = None
    class_name: str | None = None
    subject_name: str = ""
    points: list[ExamTrendPointOut] = Field(default_factory=list)


class ExamOverviewStudentOut(BaseModel):
    student_id: str | None = None
    student_no: str = ""
    student_name: str = ""
    score: float | None = None
    score_rate: float | None = None
    status: str = "recorded"
    source: str = ""
    rank: int | None = None
    previous_exam_id: str | None = None
    previous_exam_name: str | None = None
    previous_score_rate: float | None = None
    score_rate_change: float | None = None
    previous_rank: int | None = None
    rank_change: int | None = None


class ExamEvaluationOverviewOut(BaseModel):
    summary: ExamEvaluationSummaryOut
    classes: ClassComparisonOut
    trends: ExamTrendOut
    students: list[ExamOverviewStudentOut] = Field(default_factory=list)


class StudentProfileExamPointOut(BaseModel):
    exam_id: str
    exam_name: str
    exam_date: date
    full_score: float = 0.0
    score: float | None = None
    score_rate: float | None = None
    class_average: float | None = None
    class_rank: int | None = None
    class_size: int = 0
    status: str = "recorded"
    score_rate_change: float | None = None
    rank_change: int | None = None


class StudentProfileItemOut(BaseModel):
    question_id: str
    paper_id: str
    paper_title: str = ""
    paper_date: date
    paper_type: str = ""
    exam_id: str | None = None
    exam_name: str | None = None
    question_no: str = ""
    question_type: str = ""
    prompt: str = ""
    full_score: float = 0.0
    score: float = 0.0
    score_rate: float = 0.0
    is_wrong: bool = False
    is_blank: bool = False
    knowledge_points: list[str] = Field(default_factory=list)


class StudentProfileHomeworkOut(BaseModel):
    assignment_id: str
    assignment_title: str = ""
    subject_name: str = ""
    assigned_on: date
    due_on: date | None = None
    status: str = "submitted"
    score: float | None = None
    note: str = ""


class StudentProfileReportOut(BaseModel):
    id: str
    exam_id: str | None = None
    title: str = ""
    content: str = ""
    updated_at: datetime


class StudentProfileSummaryOut(BaseModel):
    subject_name: str = ""
    exam_count: int = 0
    latest_score_rate: float | None = None
    average_score_rate: float | None = None
    latest_class_rank: int | None = None
    latest_class_size: int = 0
    homework_count: int = 0
    unsubmitted_count: int = 0
    wrong_count: int = 0
    trend_label: str = "暂无趋势"
    trend_delta: float | None = None


class StudentProfileOut(BaseModel):
    student_id: str
    student_no: str = ""
    student_name: str = ""
    class_id: str | None = None
    class_name: str | None = None
    exam_history: list[StudentProfileExamPointOut] = Field(default_factory=list)
    latest_items: list[StudentProfileItemOut] = Field(default_factory=list)
    wrong_questions: list[StudentProfileItemOut] = Field(default_factory=list)
    homework: list[StudentProfileHomeworkOut] = Field(default_factory=list)
    learning_report: StudentProfileReportOut | None = None
    summary: StudentProfileSummaryOut


KnowledgePointTreeNode.model_rebuild()
