"""create teaching workbench tables

Revision ID: 20261221_0005
Revises: 20261221_0004
Create Date: 2026-12-21 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0005"
down_revision: Union[str, None] = "20261221_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "lesson_plans",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("grade_name", sa.String(length=40), nullable=True),
        sa.Column("lesson_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("objectives", sa.Text(), nullable=False, server_default=""),
        sa.Column("key_points", sa.Text(), nullable=False, server_default=""),
        sa.Column("difficulties", sa.Text(), nullable=False, server_default=""),
        sa.Column("procedure", sa.Text(), nullable=False, server_default=""),
        sa.Column("board_design", sa.Text(), nullable=False, server_default=""),
        sa.Column("homework", sa.Text(), nullable=False, server_default=""),
        sa.Column("reflection", sa.Text(), nullable=False, server_default=""),
        sa.Column("weak_points", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lesson_plans_owner_id", "lesson_plans", ["owner_id"], unique=False)
    op.create_index("ix_lesson_plans_class_id", "lesson_plans", ["class_id"], unique=False)
    op.create_index(
        "ix_lesson_plans_owner_date",
        "lesson_plans",
        ["owner_id", "lesson_date"],
        unique=False,
    )
    op.create_index(
        "ix_lesson_plans_owner_class",
        "lesson_plans",
        ["owner_id", "class_id"],
        unique=False,
    )

    op.create_table(
        "term_plan_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("semester_label", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("week_no", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("focus", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="planned"),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_term_plan_items_owner_id", "term_plan_items", ["owner_id"], unique=False)
    op.create_index(
        "ix_term_plan_items_owner_semester",
        "term_plan_items",
        ["owner_id", "semester_label"],
        unique=False,
    )

    op.create_table(
        "teaching_resources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column(
            "resource_type",
            sa.String(length=24),
            nullable=False,
            server_default="courseware",
        ),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("grade_name", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("external_url", sa.String(length=500), nullable=True),
        sa.Column("local_path", sa.String(length=500), nullable=True),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("favorite", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("use_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teaching_resources_owner_id",
        "teaching_resources",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_teaching_resources_owner_type",
        "teaching_resources",
        ["owner_id", "resource_type"],
        unique=False,
    )

    op.create_table(
        "lesson_plan_resource_links",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("lesson_plan_id", sa.String(length=36), nullable=False),
        sa.Column("resource_id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lesson_plan_id"], ["lesson_plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resource_id"], ["teaching_resources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "lesson_plan_id",
            "resource_id",
            name="uq_lesson_plan_resource",
        ),
    )
    op.create_index(
        "ix_lesson_plan_resource_links_owner_id",
        "lesson_plan_resource_links",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_lesson_plan_resource_links_lesson_plan_id",
        "lesson_plan_resource_links",
        ["lesson_plan_id"],
        unique=False,
    )
    op.create_index(
        "ix_lesson_plan_resource_links_resource_id",
        "lesson_plan_resource_links",
        ["resource_id"],
        unique=False,
    )
    op.create_index(
        "ix_lesson_plan_resource_owner",
        "lesson_plan_resource_links",
        ["owner_id", "lesson_plan_id"],
        unique=False,
    )

    op.create_table(
        "assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("resource_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("assigned_on", sa.Date(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="assigned"),
        sa.Column("submitted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("graded_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("grading_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("review_points", sa.Text(), nullable=False, server_default=""),
        sa.Column("layered_plan", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["resource_id"],
            ["teaching_resources.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assignments_owner_id", "assignments", ["owner_id"], unique=False)
    op.create_index("ix_assignments_class_id", "assignments", ["class_id"], unique=False)
    op.create_index("ix_assignments_resource_id", "assignments", ["resource_id"], unique=False)
    op.create_index(
        "ix_assignments_owner_assigned",
        "assignments",
        ["owner_id", "assigned_on"],
        unique=False,
    )
    op.create_index(
        "ix_assignments_owner_class",
        "assignments",
        ["owner_id", "class_id"],
        unique=False,
    )

    op.create_table(
        "exams",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("exam_date", sa.Date(), nullable=False),
        sa.Column("full_score", sa.Float(), nullable=False, server_default="100"),
        sa.Column("pass_score", sa.Float(), nullable=False, server_default="60"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_exams_owner_id", "exams", ["owner_id"], unique=False)
    op.create_index("ix_exams_class_id", "exams", ["class_id"], unique=False)
    op.create_index(
        "ix_exams_owner_date",
        "exams",
        ["owner_id", "exam_date"],
        unique=False,
    )
    op.create_index(
        "ix_exams_owner_class",
        "exams",
        ["owner_id", "class_id"],
        unique=False,
    )

    op.create_table(
        "exam_scores",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=True),
        sa.Column("student_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("student_name", sa.String(length=80), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="recorded"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="xlsx"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_exam_scores_owner_id", "exam_scores", ["owner_id"], unique=False)
    op.create_index("ix_exam_scores_exam_id", "exam_scores", ["exam_id"], unique=False)
    op.create_index("ix_exam_scores_student_id", "exam_scores", ["student_id"], unique=False)
    op.create_index(
        "ix_exam_scores_exam_name",
        "exam_scores",
        ["exam_id", "student_name"],
        unique=False,
    )

    op.create_table(
        "wrong_questions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=True),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("lesson_plan_id", sa.String(length=36), nullable=True),
        sa.Column("question_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("knowledge_point", sa.String(length=120), nullable=False),
        sa.Column("question_type", sa.String(length=24), nullable=False, server_default="解答题"),
        sa.Column("wrong_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("difficulty", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lesson_plan_id"], ["lesson_plans.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_wrong_questions_owner_id", "wrong_questions", ["owner_id"], unique=False)
    op.create_index("ix_wrong_questions_exam_id", "wrong_questions", ["exam_id"], unique=False)
    op.create_index("ix_wrong_questions_class_id", "wrong_questions", ["class_id"], unique=False)
    op.create_index(
        "ix_wrong_questions_lesson_plan_id",
        "wrong_questions",
        ["lesson_plan_id"],
        unique=False,
    )
    op.create_index(
        "ix_wrong_questions_owner_exam",
        "wrong_questions",
        ["owner_id", "exam_id"],
        unique=False,
    )

    op.create_table(
        "learning_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=True),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("student_id", sa.String(length=36), nullable=True),
        sa.Column("scope", sa.String(length=12), nullable=False, server_default="class"),
        sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_reports_owner_id", "learning_reports", ["owner_id"], unique=False)
    op.create_index("ix_learning_reports_exam_id", "learning_reports", ["exam_id"], unique=False)
    op.create_index("ix_learning_reports_class_id", "learning_reports", ["class_id"], unique=False)
    op.create_index(
        "ix_learning_reports_student_id",
        "learning_reports",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        "ix_learning_reports_owner_exam",
        "learning_reports",
        ["owner_id", "exam_id"],
        unique=False,
    )

    op.create_table(
        "print_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("doc_type", sa.String(length=16), nullable=False, server_default="exam"),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("class_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("exam_date", sa.Date(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("orientation", sa.String(length=12), nullable=False, server_default="portrait"),
        sa.Column("margin_mm", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("header_text", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("footer_text", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("show_answer_card", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("answer_card_content", sa.Text(), nullable=False, server_default=""),
        sa.Column("show_answer_page", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("answer_content", sa.Text(), nullable=False, server_default=""),
        sa.Column("questions_json", sa.Text(), nullable=False, server_default="[]"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_print_documents_owner_id", "print_documents", ["owner_id"], unique=False)
    op.create_index(
        "ix_print_documents_owner_type",
        "print_documents",
        ["owner_id", "doc_type"],
        unique=False,
    )

    op.create_table(
        "teaching_adjustments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("base_slot_id", sa.String(length=36), nullable=True),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("change_date", sa.Date(), nullable=False),
        sa.Column("change_type", sa.String(length=16), nullable=False),
        sa.Column("class_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("start_time", sa.String(length=5), nullable=False, server_default=""),
        sa.Column("end_time", sa.String(length=5), nullable=False, server_default=""),
        sa.Column("room", sa.String(length=160), nullable=True),
        sa.Column("original_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("after_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("reason", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["base_slot_id"], ["timetable_slots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teaching_adjustments_owner_id",
        "teaching_adjustments",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_teaching_adjustments_base_slot_id",
        "teaching_adjustments",
        ["base_slot_id"],
        unique=False,
    )
    op.create_index(
        "ix_teaching_adjustments_class_id",
        "teaching_adjustments",
        ["class_id"],
        unique=False,
    )
    op.create_index(
        "ix_teaching_adjustments_owner_date",
        "teaching_adjustments",
        ["owner_id", "change_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_teaching_adjustments_owner_date",
        table_name="teaching_adjustments",
    )
    op.drop_index(
        "ix_teaching_adjustments_class_id",
        table_name="teaching_adjustments",
    )
    op.drop_index(
        "ix_teaching_adjustments_base_slot_id",
        table_name="teaching_adjustments",
    )
    op.drop_index(
        "ix_teaching_adjustments_owner_id",
        table_name="teaching_adjustments",
    )
    op.drop_table("teaching_adjustments")

    op.drop_index("ix_print_documents_owner_type", table_name="print_documents")
    op.drop_index("ix_print_documents_owner_id", table_name="print_documents")
    op.drop_table("print_documents")

    op.drop_index("ix_learning_reports_owner_exam", table_name="learning_reports")
    op.drop_index("ix_learning_reports_student_id", table_name="learning_reports")
    op.drop_index("ix_learning_reports_class_id", table_name="learning_reports")
    op.drop_index("ix_learning_reports_exam_id", table_name="learning_reports")
    op.drop_index("ix_learning_reports_owner_id", table_name="learning_reports")
    op.drop_table("learning_reports")

    op.drop_index("ix_wrong_questions_owner_exam", table_name="wrong_questions")
    op.drop_index("ix_wrong_questions_lesson_plan_id", table_name="wrong_questions")
    op.drop_index("ix_wrong_questions_class_id", table_name="wrong_questions")
    op.drop_index("ix_wrong_questions_exam_id", table_name="wrong_questions")
    op.drop_index("ix_wrong_questions_owner_id", table_name="wrong_questions")
    op.drop_table("wrong_questions")

    op.drop_index("ix_exam_scores_exam_name", table_name="exam_scores")
    op.drop_index("ix_exam_scores_student_id", table_name="exam_scores")
    op.drop_index("ix_exam_scores_exam_id", table_name="exam_scores")
    op.drop_index("ix_exam_scores_owner_id", table_name="exam_scores")
    op.drop_table("exam_scores")

    op.drop_index("ix_exams_owner_class", table_name="exams")
    op.drop_index("ix_exams_owner_date", table_name="exams")
    op.drop_index("ix_exams_class_id", table_name="exams")
    op.drop_index("ix_exams_owner_id", table_name="exams")
    op.drop_table("exams")

    op.drop_index("ix_assignments_owner_class", table_name="assignments")
    op.drop_index("ix_assignments_owner_assigned", table_name="assignments")
    op.drop_index("ix_assignments_resource_id", table_name="assignments")
    op.drop_index("ix_assignments_class_id", table_name="assignments")
    op.drop_index("ix_assignments_owner_id", table_name="assignments")
    op.drop_table("assignments")

    op.drop_index(
        "ix_lesson_plan_resource_owner",
        table_name="lesson_plan_resource_links",
    )
    op.drop_index(
        "ix_lesson_plan_resource_links_resource_id",
        table_name="lesson_plan_resource_links",
    )
    op.drop_index(
        "ix_lesson_plan_resource_links_lesson_plan_id",
        table_name="lesson_plan_resource_links",
    )
    op.drop_index(
        "ix_lesson_plan_resource_links_owner_id",
        table_name="lesson_plan_resource_links",
    )
    op.drop_table("lesson_plan_resource_links")

    op.drop_index(
        "ix_teaching_resources_owner_type",
        table_name="teaching_resources",
    )
    op.drop_index(
        "ix_teaching_resources_owner_id",
        table_name="teaching_resources",
    )
    op.drop_table("teaching_resources")

    op.drop_index(
        "ix_term_plan_items_owner_semester",
        table_name="term_plan_items",
    )
    op.drop_index("ix_term_plan_items_owner_id", table_name="term_plan_items")
    op.drop_table("term_plan_items")

    op.drop_index("ix_lesson_plans_owner_class", table_name="lesson_plans")
    op.drop_index("ix_lesson_plans_owner_date", table_name="lesson_plans")
    op.drop_index("ix_lesson_plans_class_id", table_name="lesson_plans")
    op.drop_index("ix_lesson_plans_owner_id", table_name="lesson_plans")
    op.drop_table("lesson_plans")
