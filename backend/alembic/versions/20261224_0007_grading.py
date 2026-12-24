"""create grading and assessment tables

Revision ID: 20261224_0007
Revises: 20261221_0006
Create Date: 2026-12-24 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261224_0007"
down_revision: Union[str, None] = "20261221_0006"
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
        "assessment_papers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("exam_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("paper_type", sa.String(length=16), nullable=False, server_default="exam"),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("paper_date", sa.Date(), nullable=False),
        sa.Column("full_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("pass_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "wrong_threshold",
            sa.Float(),
            nullable=False,
            server_default="0.6",
        ),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assignment_id"], ["assignments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assessment_papers_owner_id", "assessment_papers", ["owner_id"])
    op.create_index("ix_assessment_papers_exam_id", "assessment_papers", ["exam_id"])
    op.create_index(
        "ix_assessment_papers_assignment_id",
        "assessment_papers",
        ["assignment_id"],
    )
    op.create_index("ix_assessment_papers_class_id", "assessment_papers", ["class_id"])
    op.create_index(
        "ix_assessment_papers_owner_date",
        "assessment_papers",
        ["owner_id", "paper_date"],
    )
    op.create_index(
        "ix_assessment_papers_owner_class",
        "assessment_papers",
        ["owner_id", "class_id"],
    )
    op.create_index(
        "ix_assessment_papers_owner_type",
        "assessment_papers",
        ["owner_id", "paper_type"],
    )

    op.create_table(
        "assessment_questions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("paper_id", sa.String(length=36), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("question_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column(
            "question_type",
            sa.String(length=24),
            nullable=False,
            server_default="choice",
        ),
        sa.Column("prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("options_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("sub_scores", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("multi_rule", sa.String(length=16), nullable=False, server_default="half"),
        sa.Column("blank_rule", sa.String(length=16), nullable=False, server_default="each"),
        sa.Column("blank_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("partial_score", sa.Float(), nullable=True),
        sa.Column(
            "knowledge_points_json",
            sa.Text(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("difficulty", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["paper_id"],
            ["assessment_papers.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assessment_questions_owner_id", "assessment_questions", ["owner_id"])
    op.create_index("ix_assessment_questions_paper_id", "assessment_questions", ["paper_id"])
    op.create_index(
        "ix_assessment_questions_owner_paper",
        "assessment_questions",
        ["owner_id", "paper_id"],
    )
    op.create_index(
        "ix_assessment_questions_paper_sequence",
        "assessment_questions",
        ["paper_id", "sequence"],
    )

    op.create_table(
        "grading_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("paper_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("student_id", sa.String(length=36), nullable=True),
        sa.Column("student_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("student_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="confirmed"),
        sa.Column("total_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("graded_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["paper_id"],
            ["assessment_papers.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grading_records_owner_id", "grading_records", ["owner_id"])
    op.create_index("ix_grading_records_paper_id", "grading_records", ["paper_id"])
    op.create_index("ix_grading_records_class_id", "grading_records", ["class_id"])
    op.create_index("ix_grading_records_student_id", "grading_records", ["student_id"])
    op.create_index(
        "ix_grading_records_owner_paper",
        "grading_records",
        ["owner_id", "paper_id"],
    )
    op.create_index(
        "ix_grading_records_paper_student",
        "grading_records",
        ["paper_id", "student_id"],
    )
    op.create_index(
        "ix_grading_records_owner_student",
        "grading_records",
        ["owner_id", "student_id"],
    )

    op.create_table(
        "grading_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("record_id", sa.String(length=36), nullable=False),
        sa.Column("question_id", sa.String(length=36), nullable=False),
        sa.Column("student_answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("normalized_answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("awarded_parts_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("full_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "is_full_mark",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("is_wrong", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_blank", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "needs_grading",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
        sa.Column("graded_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["record_id"],
            ["grading_records.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["assessment_questions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "record_id",
            "question_id",
            name="uq_grading_item_record_question",
        ),
    )
    op.create_index("ix_grading_items_owner_id", "grading_items", ["owner_id"])
    op.create_index("ix_grading_items_record_id", "grading_items", ["record_id"])
    op.create_index("ix_grading_items_question_id", "grading_items", ["question_id"])
    op.create_index(
        "ix_grading_items_owner_record",
        "grading_items",
        ["owner_id", "record_id"],
    )
    op.create_index("ix_grading_items_question", "grading_items", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_grading_items_question", table_name="grading_items")
    op.drop_index("ix_grading_items_owner_record", table_name="grading_items")
    op.drop_index("ix_grading_items_question_id", table_name="grading_items")
    op.drop_index("ix_grading_items_record_id", table_name="grading_items")
    op.drop_index("ix_grading_items_owner_id", table_name="grading_items")
    op.drop_table("grading_items")

    op.drop_index("ix_grading_records_owner_student", table_name="grading_records")
    op.drop_index("ix_grading_records_paper_student", table_name="grading_records")
    op.drop_index("ix_grading_records_owner_paper", table_name="grading_records")
    op.drop_index("ix_grading_records_student_id", table_name="grading_records")
    op.drop_index("ix_grading_records_class_id", table_name="grading_records")
    op.drop_index("ix_grading_records_paper_id", table_name="grading_records")
    op.drop_index("ix_grading_records_owner_id", table_name="grading_records")
    op.drop_table("grading_records")

    op.drop_index(
        "ix_assessment_questions_paper_sequence",
        table_name="assessment_questions",
    )
    op.drop_index(
        "ix_assessment_questions_owner_paper",
        table_name="assessment_questions",
    )
    op.drop_index("ix_assessment_questions_paper_id", table_name="assessment_questions")
    op.drop_index("ix_assessment_questions_owner_id", table_name="assessment_questions")
    op.drop_table("assessment_questions")

    op.drop_index("ix_assessment_papers_owner_type", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_owner_class", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_owner_date", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_class_id", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_assignment_id", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_exam_id", table_name="assessment_papers")
    op.drop_index("ix_assessment_papers_owner_id", table_name="assessment_papers")
    op.drop_table("assessment_papers")
