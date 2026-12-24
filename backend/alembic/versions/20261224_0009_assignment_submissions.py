"""create assignment submissions table

Revision ID: 20261224_0009
Revises: 20261224_0008
Create Date: 2026-12-24 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261224_0009"
down_revision: Union[str, None] = "20261224_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assignment_submissions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("assignment_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=True),
        sa.Column("student_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("student_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="unsubmitted",
        ),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("grading_record_id", sa.String(length=36), nullable=True),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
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
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["assignment_id"],
            ["assignments.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["grading_record_id"],
            ["grading_records.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assignment_submissions_owner_id",
        "assignment_submissions",
        ["owner_id"],
    )
    op.create_index(
        "ix_assignment_submissions_assignment_id",
        "assignment_submissions",
        ["assignment_id"],
    )
    op.create_index(
        "ix_assignment_submissions_student_id",
        "assignment_submissions",
        ["student_id"],
    )
    op.create_index(
        "ix_assignment_submissions_grading_record_id",
        "assignment_submissions",
        ["grading_record_id"],
    )
    op.create_index(
        "ix_assignment_submissions_owner_assignment",
        "assignment_submissions",
        ["owner_id", "assignment_id"],
    )
    op.create_index(
        "ix_assignment_submissions_assignment_student",
        "assignment_submissions",
        ["assignment_id", "student_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_assignment_submissions_assignment_student",
        table_name="assignment_submissions",
    )
    op.drop_index(
        "ix_assignment_submissions_owner_assignment",
        table_name="assignment_submissions",
    )
    op.drop_index(
        "ix_assignment_submissions_grading_record_id",
        table_name="assignment_submissions",
    )
    op.drop_index(
        "ix_assignment_submissions_student_id",
        table_name="assignment_submissions",
    )
    op.drop_index(
        "ix_assignment_submissions_assignment_id",
        table_name="assignment_submissions",
    )
    op.drop_index(
        "ix_assignment_submissions_owner_id",
        table_name="assignment_submissions",
    )
    op.drop_table("assignment_submissions")
