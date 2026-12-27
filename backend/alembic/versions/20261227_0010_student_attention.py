"""create student attention rules and targets

Revision ID: 20261227_0010
Revises: 20261224_0009
Create Date: 2026-12-27 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261227_0010"
down_revision: Union[str, None] = "20261224_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_attention_rules",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("pass_band_percent", sa.Float(), nullable=False, server_default="5"),
        sa.Column(
            "excellent_band_percent",
            sa.Float(),
            nullable=False,
            server_default="5",
        ),
        sa.Column(
            "progress_rank_delta",
            sa.Integer(),
            nullable=False,
            server_default="3",
        ),
        sa.Column(
            "regress_rank_delta",
            sa.Integer(),
            nullable=False,
            server_default="5",
        ),
        sa.Column(
            "consecutive_regress_exams",
            sa.Integer(),
            nullable=False,
            server_default="3",
        ),
        sa.Column(
            "consecutive_regress_total",
            sa.Integer(),
            nullable=False,
            server_default="5",
        ),
        sa.Column(
            "multi_fail_window",
            sa.Integer(),
            nullable=False,
            server_default="3",
        ),
        sa.Column("multi_fail_count", sa.Integer(), nullable=False, server_default="2"),
        sa.Column(
            "multi_subject_fail_count",
            sa.Integer(),
            nullable=False,
            server_default="2",
        ),
        sa.Column(
            "subject_bias_percent",
            sa.Float(),
            nullable=False,
            server_default="25",
        ),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            name="uq_student_attention_rules_owner",
        ),
    )
    op.create_index(
        "ix_student_attention_rules_owner_id",
        "student_attention_rules",
        ["owner_id"],
    )

    op.create_table(
        "student_targets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column(
            "category",
            sa.String(length=40),
            nullable=False,
            server_default="重点培优",
        ),
        sa.Column("target_exam_id", sa.String(length=36), nullable=True),
        sa.Column("target_score", sa.Float(), nullable=True),
        sa.Column("target_score_rate", sa.Float(), nullable=True),
        sa.Column(
            "focus_subjects_json",
            sa.Text(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("focus_points", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "follow_up_cycle",
            sa.String(length=40),
            nullable=False,
            server_default="两周一跟进",
        ),
        sa.Column("next_follow_up_on", sa.Date(), nullable=True),
        sa.Column("owner_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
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
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_exam_id"], ["exams.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "student_id",
            "subject_name",
            name="uq_student_targets_owner_student_subject",
        ),
    )
    op.create_index("ix_student_targets_owner_id", "student_targets", ["owner_id"])
    op.create_index("ix_student_targets_student_id", "student_targets", ["student_id"])
    op.create_index("ix_student_targets_class_id", "student_targets", ["class_id"])
    op.create_index(
        "ix_student_targets_target_exam_id",
        "student_targets",
        ["target_exam_id"],
    )
    op.create_index(
        "ix_student_targets_owner_class",
        "student_targets",
        ["owner_id", "class_id"],
    )
    op.create_index(
        "ix_student_targets_owner_student",
        "student_targets",
        ["owner_id", "student_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_student_targets_owner_student", table_name="student_targets")
    op.drop_index("ix_student_targets_owner_class", table_name="student_targets")
    op.drop_index("ix_student_targets_target_exam_id", table_name="student_targets")
    op.drop_index("ix_student_targets_class_id", table_name="student_targets")
    op.drop_index("ix_student_targets_student_id", table_name="student_targets")
    op.drop_index("ix_student_targets_owner_id", table_name="student_targets")
    op.drop_table("student_targets")
    op.drop_index(
        "ix_student_attention_rules_owner_id",
        table_name="student_attention_rules",
    )
    op.drop_table("student_attention_rules")
