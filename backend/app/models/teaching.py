"""教学模块数据模型：备课、学期计划、作业、考试、学情、打印、资源与调代课。"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import new_id
from app.core.time import utcnow
from app.db.base import Base


class LessonPlan(Base):
    __tablename__ = "lesson_plans"
    __table_args__ = (
        Index("ix_lesson_plans_owner_date", "owner_id", "lesson_date"),
        Index("ix_lesson_plans_owner_class", "owner_id", "class_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    grade_name: Mapped[str | None] = mapped_column(String(40), nullable=True)
    lesson_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    objectives: Mapped[str] = mapped_column(Text, nullable=False, default="")
    key_points: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulties: Mapped[str] = mapped_column(Text, nullable=False, default="")
    procedure: Mapped[str] = mapped_column(Text, nullable=False, default="")
    board_design: Mapped[str] = mapped_column(Text, nullable=False, default="")
    homework: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reflection: Mapped[str] = mapped_column(Text, nullable=False, default="")
    weak_points: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TermPlanItem(Base):
    __tablename__ = "term_plan_items"
    __table_args__ = (
        Index("ix_term_plan_items_owner_semester", "owner_id", "semester_label"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    semester_label: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    week_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    focus: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="planned")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TeachingResource(Base):
    __tablename__ = "teaching_resources"
    __table_args__ = (
        Index("ix_teaching_resources_owner_type", "owner_id", "resource_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(24), nullable=False, default="courseware")
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    grade_name: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    external_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class LessonPlanResourceLink(Base):
    __tablename__ = "lesson_plan_resource_links"
    __table_args__ = (
        UniqueConstraint(
            "lesson_plan_id",
            "resource_id",
            name="uq_lesson_plan_resource",
        ),
        Index("ix_lesson_plan_resource_owner", "owner_id", "lesson_plan_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_plan_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("lesson_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resource_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("teaching_resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        Index("ix_assignments_owner_assigned", "owner_id", "assigned_on"),
        Index("ix_assignments_owner_class", "owner_id", "class_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    resource_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("teaching_resources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assigned_on: Mapped[date] = mapped_column(Date, nullable=False)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="assigned")
    submitted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    graded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grading_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    review_points: Mapped[str] = mapped_column(Text, nullable=False, default="")
    layered_plan: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (
        Index("ix_exams_owner_date", "owner_id", "exam_date"),
        Index("ix_exams_owner_class", "owner_id", "class_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    exam_date: Mapped[date] = mapped_column(Date, nullable=False)
    full_score: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    pass_score: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ExamScore(Base):
    __tablename__ = "exam_scores"
    __table_args__ = (
        Index("ix_exam_scores_exam_name", "exam_id", "student_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    student_no: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    student_name: Mapped[str] = mapped_column(String(80), nullable=False)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="recorded")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="xlsx")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WrongQuestion(Base):
    __tablename__ = "wrong_questions"
    __table_args__ = (
        Index("ix_wrong_questions_owner_exam", "owner_id", "exam_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("exams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lesson_plan_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("lesson_plans.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    question_no: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    knowledge_point: Mapped[str] = mapped_column(String(120), nullable=False)
    question_type: Mapped[str] = mapped_column(String(24), nullable=False, default="解答题")
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class LearningReport(Base):
    __tablename__ = "learning_reports"
    __table_args__ = (
        Index("ix_learning_reports_owner_exam", "owner_id", "exam_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("exams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    student_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scope: Mapped[str] = mapped_column(String(12), nullable=False, default="class")
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class PrintDocument(Base):
    __tablename__ = "print_documents"
    __table_args__ = (
        Index("ix_print_documents_owner_type", "owner_id", "doc_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(16), nullable=False, default="exam")
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    class_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    exam_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orientation: Mapped[str] = mapped_column(String(12), nullable=False, default="portrait")
    margin_mm: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    header_text: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    footer_text: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    show_answer_card: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    answer_card_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    show_answer_page: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    answer_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    questions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TeachingAdjustment(Base):
    __tablename__ = "teaching_adjustments"
    __table_args__ = (
        Index("ix_teaching_adjustments_owner_date", "owner_id", "change_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    base_slot_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("timetable_slots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    change_date: Mapped[date] = mapped_column(Date, nullable=False)
    change_type: Mapped[str] = mapped_column(String(16), nullable=False)
    class_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    start_time: Mapped[str] = mapped_column(String(5), nullable=False, default="")
    end_time: Mapped[str] = mapped_column(String(5), nullable=False, default="")
    room: Mapped[str | None] = mapped_column(String(160), nullable=True)
    original_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    after_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reason: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class AssessmentPaper(Base):
    __tablename__ = "assessment_papers"
    __table_args__ = (
        Index("ix_assessment_papers_owner_date", "owner_id", "paper_date"),
        Index("ix_assessment_papers_owner_class", "owner_id", "class_id"),
        Index("ix_assessment_papers_owner_type", "owner_id", "paper_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("exams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assignment_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("assignments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    paper_type: Mapped[str] = mapped_column(String(16), nullable=False, default="exam")
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    paper_date: Mapped[date] = mapped_column(Date, nullable=False)
    full_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pass_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    wrong_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.6)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"
    __table_args__ = (
        Index("ix_assessment_questions_owner_paper", "owner_id", "paper_id"),
        Index("ix_assessment_questions_paper_sequence", "paper_id", "sequence"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    paper_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    question_no: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    question_type: Mapped[str] = mapped_column(String(24), nullable=False, default="choice")
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    options_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sub_scores: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    multi_rule: Mapped[str] = mapped_column(String(16), nullable=False, default="half")
    blank_rule: Mapped[str] = mapped_column(String(16), nullable=False, default="each")
    blank_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    partial_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    knowledge_points_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class GradingRecord(Base):
    __tablename__ = "grading_records"
    __table_args__ = (
        Index("ix_grading_records_owner_paper", "owner_id", "paper_id"),
        Index("ix_grading_records_paper_student", "paper_id", "student_id"),
        Index("ix_grading_records_owner_student", "owner_id", "student_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    paper_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    student_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    student_no: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    student_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="confirmed")
    total_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    graded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class AssignmentSubmission(Base):
    __tablename__ = "assignment_submissions"
    __table_args__ = (
        Index(
            "ix_assignment_submissions_owner_assignment",
            "owner_id",
            "assignment_id",
        ),
        Index(
            "ix_assignment_submissions_assignment_student",
            "assignment_id",
            "student_id",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assignment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    student_no: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    student_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="unsubmitted")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    grading_record_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("grading_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "subject_name",
            "name",
            name="uq_knowledge_points_owner_subject_name",
        ),
        Index("ix_knowledge_points_owner_parent", "owner_id", "parent_id"),
        Index("ix_knowledge_points_owner_subject", "owner_id", "subject_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("knowledge_points.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class KnowledgePointAlias(Base):
    __tablename__ = "knowledge_point_aliases"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "subject_name",
            "alias_key",
            name="uq_knowledge_point_alias_owner_subject_key",
        ),
        Index("ix_knowledge_point_aliases_owner_point", "owner_id", "knowledge_point_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    knowledge_point_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("knowledge_points.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    alias: Mapped[str] = mapped_column(String(120), nullable=False)
    alias_key: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class GradingItem(Base):
    __tablename__ = "grading_items"
    __table_args__ = (
        UniqueConstraint(
            "record_id",
            "question_id",
            name="uq_grading_item_record_question",
        ),
        Index("ix_grading_items_owner_record", "owner_id", "record_id"),
        Index("ix_grading_items_question", "question_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("grading_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    awarded_parts_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    full_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_full_mark: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_wrong: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_blank: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_grading: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    graded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class StudentAttentionRule(Base):
    """教师自定义的关注规则；每位教师一套，未配置时使用默认阈值。"""

    __tablename__ = "student_attention_rules"
    __table_args__ = (
        UniqueConstraint("owner_id", name="uq_student_attention_rules_owner"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pass_band_percent: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    excellent_band_percent: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    progress_rank_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    regress_rank_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    consecutive_regress_exams: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    consecutive_regress_total: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    multi_fail_window: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    multi_fail_count: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    multi_subject_fail_count: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    subject_bias_percent: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class StudentTarget(Base):
    """教师手动设置的目标生；不自动给学生贴标签。"""

    __tablename__ = "student_targets"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "student_id",
            "subject_name",
            name="uq_student_targets_owner_student_subject",
        ),
        Index("ix_student_targets_owner_class", "owner_id", "class_id"),
        Index("ix_student_targets_owner_student", "owner_id", "student_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="重点培优")
    target_exam_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("exams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_score_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    focus_subjects_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    focus_points: Mapped[str] = mapped_column(Text, nullable=False, default="")
    follow_up_cycle: Mapped[str] = mapped_column(String(40), nullable=False, default="两周一跟进")
    next_follow_up_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    owner_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class QuestionBankItem(Base):
    """教师本地题库；题目内容以快照保存，供同类题筛选与组题使用。"""

    __tablename__ = "question_bank_items"
    __table_args__ = (
        Index("ix_question_bank_items_owner_subject", "owner_id", "subject_name"),
        Index("ix_question_bank_items_owner_type", "owner_id", "question_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    question_type: Mapped[str] = mapped_column(String(24), nullable=False, default="solution")
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    options_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    knowledge_points_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    source_question_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("assessment_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class PracticeBasketItem(Base):
    """练习篮；保存题目快照，题库修改或删除后历史练习内容不变。"""

    __tablename__ = "practice_basket_items"
    __table_args__ = (
        Index("ix_practice_basket_items_owner_position", "owner_id", "position"),
        Index("ix_practice_basket_items_owner_bank", "owner_id", "bank_item_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False, default="bank")
    source_question_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("assessment_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    bank_item_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("question_bank_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, default="数学")
    question_type: Mapped[str] = mapped_column(String(24), nullable=False, default="solution")
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    options_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    knowledge_points_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    source_label: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    match_reason: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
