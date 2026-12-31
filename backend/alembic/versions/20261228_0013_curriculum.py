"""create curriculum foundation tables

Revision ID: 20261228_0013
Revises: 20261228_0012
Create Date: 2026-12-28 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261228_0013"
down_revision: Union[str, None] = "20261228_0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "textbook_volumes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False),
        sa.Column("edition", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("grade_name", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "subject_name",
            "edition",
            "code",
            name="uq_textbook_volumes_key",
        ),
    )
    op.create_index("ix_textbook_volumes_owner_id", "textbook_volumes", ["owner_id"])
    op.create_index(
        "ix_textbook_volumes_owner_subject",
        "textbook_volumes",
        ["owner_id", "subject_name"],
    )

    op.create_table(
        "textbook_nodes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("volume_id", sa.String(length=36), nullable=False),
        sa.Column("parent_id", sa.String(length=36), nullable=True),
        sa.Column("node_type", sa.String(length=16), nullable=False, server_default="section"),
        sa.Column("code", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("keywords", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("standard_code", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
        sa.ForeignKeyConstraint(["volume_id"], ["textbook_volumes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["textbook_nodes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("volume_id", "code", name="uq_textbook_nodes_key"),
    )
    op.create_index("ix_textbook_nodes_owner_id", "textbook_nodes", ["owner_id"])
    op.create_index("ix_textbook_nodes_volume_id", "textbook_nodes", ["volume_id"])
    op.create_index("ix_textbook_nodes_parent_id", "textbook_nodes", ["parent_id"])
    op.create_index(
        "ix_textbook_nodes_volume_parent",
        "textbook_nodes",
        ["volume_id", "parent_id"],
    )
    op.create_index(
        "ix_textbook_nodes_owner",
        "textbook_nodes",
        ["owner_id", "volume_id"],
    )

    op.create_table(
        "curriculum_standard_nodes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False),
        sa.Column("edition", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("code", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("parent_id", sa.String(length=36), nullable=True),
        sa.Column("level", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
            ["parent_id"],
            ["curriculum_standard_nodes.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "subject_name",
            "edition",
            "code",
            name="uq_curriculum_standards_key",
        ),
    )
    op.create_index(
        "ix_curriculum_standard_nodes_owner_id",
        "curriculum_standard_nodes",
        ["owner_id"],
    )
    op.create_index(
        "ix_curriculum_standard_nodes_parent_id",
        "curriculum_standard_nodes",
        ["parent_id"],
    )
    op.create_index(
        "ix_curriculum_standards_owner_subject",
        "curriculum_standard_nodes",
        ["owner_id", "subject_name"],
    )

    op.create_table(
        "external_resource_links",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="custom"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False, server_default="global"),
        sa.Column("volume_id", sa.String(length=36), nullable=True),
        sa.Column("node_id", sa.String(length=36), nullable=True),
        sa.Column("keywords", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("offline_hint", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_checked_at", sa.DateTime(), nullable=True),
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
            ["volume_id"],
            ["textbook_volumes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["node_id"], ["textbook_nodes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_external_resource_links_owner_id",
        "external_resource_links",
        ["owner_id"],
    )
    op.create_index(
        "ix_external_resource_links_volume_id",
        "external_resource_links",
        ["volume_id"],
    )
    op.create_index(
        "ix_external_resource_links_node_id",
        "external_resource_links",
        ["node_id"],
    )
    op.create_index(
        "ix_external_links_owner_subject",
        "external_resource_links",
        ["owner_id", "subject_name"],
    )
    op.create_index(
        "ix_external_links_scope",
        "external_resource_links",
        ["scope", "volume_id", "node_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_external_links_scope", table_name="external_resource_links")
    op.drop_index("ix_external_links_owner_subject", table_name="external_resource_links")
    op.drop_index("ix_external_resource_links_node_id", table_name="external_resource_links")
    op.drop_index("ix_external_resource_links_volume_id", table_name="external_resource_links")
    op.drop_index("ix_external_resource_links_owner_id", table_name="external_resource_links")
    op.drop_table("external_resource_links")

    op.drop_index("ix_curriculum_standards_owner_subject", table_name="curriculum_standard_nodes")
    op.drop_index("ix_curriculum_standard_nodes_parent_id", table_name="curriculum_standard_nodes")
    op.drop_index("ix_curriculum_standard_nodes_owner_id", table_name="curriculum_standard_nodes")
    op.drop_table("curriculum_standard_nodes")

    op.drop_index("ix_textbook_nodes_owner", table_name="textbook_nodes")
    op.drop_index("ix_textbook_nodes_volume_parent", table_name="textbook_nodes")
    op.drop_index("ix_textbook_nodes_parent_id", table_name="textbook_nodes")
    op.drop_index("ix_textbook_nodes_volume_id", table_name="textbook_nodes")
    op.drop_index("ix_textbook_nodes_owner_id", table_name="textbook_nodes")
    op.drop_table("textbook_nodes")

    op.drop_index("ix_textbook_volumes_owner_subject", table_name="textbook_volumes")
    op.drop_index("ix_textbook_volumes_owner_id", table_name="textbook_volumes")
    op.drop_table("textbook_volumes")
