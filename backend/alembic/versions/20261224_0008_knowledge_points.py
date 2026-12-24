"""create knowledge point tree and aliases

Revision ID: 20261224_0008
Revises: 20261224_0007
Create Date: 2026-12-24 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261224_0008"
down_revision: Union[str, None] = "20261224_0007"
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
        "knowledge_points",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("parent_id", sa.String(length=36), nullable=True),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["knowledge_points.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "subject_name",
            "name",
            name="uq_knowledge_points_owner_subject_name",
        ),
    )
    op.create_index("ix_knowledge_points_owner_id", "knowledge_points", ["owner_id"])
    op.create_index("ix_knowledge_points_parent_id", "knowledge_points", ["parent_id"])
    op.create_index(
        "ix_knowledge_points_owner_parent",
        "knowledge_points",
        ["owner_id", "parent_id"],
    )
    op.create_index(
        "ix_knowledge_points_owner_subject",
        "knowledge_points",
        ["owner_id", "subject_name"],
    )

    op.create_table(
        "knowledge_point_aliases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("knowledge_point_id", sa.String(length=36), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False, server_default="数学"),
        sa.Column("alias", sa.String(length=120), nullable=False),
        sa.Column("alias_key", sa.String(length=160), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id"],
            ["knowledge_points.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "subject_name",
            "alias_key",
            name="uq_knowledge_point_alias_owner_subject_key",
        ),
    )
    op.create_index(
        "ix_knowledge_point_aliases_owner_id",
        "knowledge_point_aliases",
        ["owner_id"],
    )
    op.create_index(
        "ix_knowledge_point_aliases_knowledge_point_id",
        "knowledge_point_aliases",
        ["knowledge_point_id"],
    )
    op.create_index(
        "ix_knowledge_point_aliases_owner_point",
        "knowledge_point_aliases",
        ["owner_id", "knowledge_point_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_knowledge_point_aliases_owner_point",
        table_name="knowledge_point_aliases",
    )
    op.drop_index(
        "ix_knowledge_point_aliases_knowledge_point_id",
        table_name="knowledge_point_aliases",
    )
    op.drop_index(
        "ix_knowledge_point_aliases_owner_id",
        table_name="knowledge_point_aliases",
    )
    op.drop_table("knowledge_point_aliases")

    op.drop_index("ix_knowledge_points_owner_subject", table_name="knowledge_points")
    op.drop_index("ix_knowledge_points_owner_parent", table_name="knowledge_points")
    op.drop_index("ix_knowledge_points_parent_id", table_name="knowledge_points")
    op.drop_index("ix_knowledge_points_owner_id", table_name="knowledge_points")
    op.drop_table("knowledge_points")
