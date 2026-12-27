"""create question bank and practice basket

Revision ID: 20261227_0011
Revises: 20261227_0010
Create Date: 2026-12-27 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261227_0011"
down_revision: Union[str, None] = "20261227_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "question_bank_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column(
            "question_type",
            sa.String(length=24),
            nullable=False,
            server_default="solution",
        ),
        sa.Column("prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("options_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "knowledge_points_json",
            sa.Text(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "difficulty",
            sa.String(length=16),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("score", sa.Float(), nullable=False, server_default="5"),
        sa.Column("source", sa.String(length=24), nullable=False, server_default="manual"),
        sa.Column("source_question_id", sa.String(length=36), nullable=True),
        sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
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
            ["source_question_id"],
            ["assessment_questions.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_question_bank_items_owner_id",
        "question_bank_items",
        ["owner_id"],
    )
    op.create_index(
        "ix_question_bank_items_source_question_id",
        "question_bank_items",
        ["source_question_id"],
    )
    op.create_index(
        "ix_question_bank_items_owner_subject",
        "question_bank_items",
        ["owner_id", "subject_name"],
    )
    op.create_index(
        "ix_question_bank_items_owner_type",
        "question_bank_items",
        ["owner_id", "question_type"],
    )

    op.create_table(
        "practice_basket_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_type", sa.String(length=16), nullable=False, server_default="bank"),
        sa.Column("source_question_id", sa.String(length=36), nullable=True),
        sa.Column("bank_item_id", sa.String(length=36), nullable=True),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column(
            "question_type",
            sa.String(length=24),
            nullable=False,
            server_default="solution",
        ),
        sa.Column("prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("options_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "knowledge_points_json",
            sa.Text(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "difficulty",
            sa.String(length=16),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("score", sa.Float(), nullable=False, server_default="5"),
        sa.Column("source_label", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("match_reason", sa.String(length=240), nullable=False, server_default=""),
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
            ["source_question_id"],
            ["assessment_questions.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["bank_item_id"],
            ["question_bank_items.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_practice_basket_items_owner_id",
        "practice_basket_items",
        ["owner_id"],
    )
    op.create_index(
        "ix_practice_basket_items_source_question_id",
        "practice_basket_items",
        ["source_question_id"],
    )
    op.create_index(
        "ix_practice_basket_items_bank_item_id",
        "practice_basket_items",
        ["bank_item_id"],
    )
    op.create_index(
        "ix_practice_basket_items_owner_position",
        "practice_basket_items",
        ["owner_id", "position"],
    )
    op.create_index(
        "ix_practice_basket_items_owner_bank",
        "practice_basket_items",
        ["owner_id", "bank_item_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_practice_basket_items_owner_bank",
        table_name="practice_basket_items",
    )
    op.drop_index(
        "ix_practice_basket_items_owner_position",
        table_name="practice_basket_items",
    )
    op.drop_index(
        "ix_practice_basket_items_bank_item_id",
        table_name="practice_basket_items",
    )
    op.drop_index(
        "ix_practice_basket_items_source_question_id",
        table_name="practice_basket_items",
    )
    op.drop_index(
        "ix_practice_basket_items_owner_id",
        table_name="practice_basket_items",
    )
    op.drop_table("practice_basket_items")
    op.drop_index(
        "ix_question_bank_items_owner_type",
        table_name="question_bank_items",
    )
    op.drop_index(
        "ix_question_bank_items_owner_subject",
        table_name="question_bank_items",
    )
    op.drop_index(
        "ix_question_bank_items_source_question_id",
        table_name="question_bank_items",
    )
    op.drop_index(
        "ix_question_bank_items_owner_id",
        table_name="question_bank_items",
    )
    op.drop_table("question_bank_items")
