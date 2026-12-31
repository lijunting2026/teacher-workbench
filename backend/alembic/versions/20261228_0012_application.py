"""create application material package tables

Revision ID: 20261228_0012
Revises: 20261227_0011
Create Date: 2026-12-28 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261228_0012"
down_revision: Union[str, None] = "20261227_0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "application_projects",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_type", sa.String(length=20), nullable=False, server_default="title"),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("cutoff_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("applicant_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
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
    )
    op.create_index("ix_application_projects_owner_id", "application_projects", ["owner_id"])
    op.create_index(
        "ix_application_projects_owner_status",
        "application_projects",
        ["owner_id", "status"],
    )
    op.create_index(
        "ix_application_projects_owner_updated",
        "application_projects",
        ["owner_id", "updated_at"],
    )

    op.create_table(
        "application_sections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("section_type", sa.String(length=20), nullable=False, server_default="custom"),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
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
            ["project_id"],
            ["application_projects.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_sections_owner_id", "application_sections", ["owner_id"])
    op.create_index("ix_application_sections_project_id", "application_sections", ["project_id"])
    op.create_index(
        "ix_application_sections_owner_project",
        "application_sections",
        ["owner_id", "project_id"],
    )
    op.create_index(
        "ix_application_sections_project_order",
        "application_sections",
        ["project_id", "sort_order"],
    )

    op.create_table(
        "application_criteria",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("criterion_code", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=60), nullable=False, server_default=""),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("requirement_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("hard_requirement", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("source_title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("source_locator", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
            ["project_id"],
            ["application_projects.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_criteria_owner_id", "application_criteria", ["owner_id"])
    op.create_index("ix_application_criteria_project_id", "application_criteria", ["project_id"])
    op.create_index(
        "ix_application_criteria_owner_project",
        "application_criteria",
        ["owner_id", "project_id"],
    )
    op.create_index(
        "ix_application_criteria_project_order",
        "application_criteria",
        ["project_id", "sort_order"],
    )

    op.create_table(
        "application_materials",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("criterion_id", sa.String(length=36), nullable=True),
        sa.Column("section_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("material_type", sa.String(length=20), nullable=False, server_default="other"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("evidence_date", sa.Date(), nullable=True),
        sa.Column("source_note", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("included", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
            ["project_id"],
            ["application_projects.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["criterion_id"],
            ["application_criteria.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["application_sections.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_materials_owner_id", "application_materials", ["owner_id"])
    op.create_index(
        "ix_application_materials_project_id",
        "application_materials",
        ["project_id"],
    )
    op.create_index(
        "ix_application_materials_criterion_id",
        "application_materials",
        ["criterion_id"],
    )
    op.create_index(
        "ix_application_materials_section_id",
        "application_materials",
        ["section_id"],
    )
    op.create_index(
        "ix_application_materials_owner_project",
        "application_materials",
        ["owner_id", "project_id"],
    )
    op.create_index(
        "ix_application_materials_owner_criterion",
        "application_materials",
        ["owner_id", "criterion_id"],
    )

    op.create_table(
        "application_gaps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("criterion_id", sa.String(length=36), nullable=True),
        sa.Column("gap_type", sa.String(length=20), nullable=False, server_default="missing"),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="manual"),
        sa.Column("severity", sa.String(length=20), nullable=False, server_default="warning"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
        sa.Column("suggested_action", sa.Text(), nullable=False, server_default=""),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
            ["project_id"],
            ["application_projects.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["criterion_id"],
            ["application_criteria.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_gaps_owner_id", "application_gaps", ["owner_id"])
    op.create_index("ix_application_gaps_project_id", "application_gaps", ["project_id"])
    op.create_index("ix_application_gaps_criterion_id", "application_gaps", ["criterion_id"])
    op.create_index(
        "ix_application_gaps_owner_project",
        "application_gaps",
        ["owner_id", "project_id"],
    )
    op.create_index(
        "ix_application_gaps_project_status",
        "application_gaps",
        ["project_id", "status"],
    )

    op.create_table(
        "application_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("label", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("trigger", sa.String(length=20), nullable=False, server_default="manual"),
        sa.Column("data_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["application_projects.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "version", name="uq_application_snapshot_version"),
    )
    op.create_index("ix_application_snapshots_owner_id", "application_snapshots", ["owner_id"])
    op.create_index(
        "ix_application_snapshots_project_id",
        "application_snapshots",
        ["project_id"],
    )
    op.create_index(
        "ix_application_snapshots_owner_project",
        "application_snapshots",
        ["owner_id", "project_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_application_snapshots_owner_project", table_name="application_snapshots")
    op.drop_index("ix_application_snapshots_project_id", table_name="application_snapshots")
    op.drop_index("ix_application_snapshots_owner_id", table_name="application_snapshots")
    op.drop_table("application_snapshots")

    op.drop_index("ix_application_gaps_project_status", table_name="application_gaps")
    op.drop_index("ix_application_gaps_owner_project", table_name="application_gaps")
    op.drop_index("ix_application_gaps_criterion_id", table_name="application_gaps")
    op.drop_index("ix_application_gaps_project_id", table_name="application_gaps")
    op.drop_index("ix_application_gaps_owner_id", table_name="application_gaps")
    op.drop_table("application_gaps")

    op.drop_index("ix_application_materials_owner_criterion", table_name="application_materials")
    op.drop_index("ix_application_materials_owner_project", table_name="application_materials")
    op.drop_index("ix_application_materials_section_id", table_name="application_materials")
    op.drop_index("ix_application_materials_criterion_id", table_name="application_materials")
    op.drop_index("ix_application_materials_project_id", table_name="application_materials")
    op.drop_index("ix_application_materials_owner_id", table_name="application_materials")
    op.drop_table("application_materials")

    op.drop_index("ix_application_criteria_project_order", table_name="application_criteria")
    op.drop_index("ix_application_criteria_owner_project", table_name="application_criteria")
    op.drop_index("ix_application_criteria_project_id", table_name="application_criteria")
    op.drop_index("ix_application_criteria_owner_id", table_name="application_criteria")
    op.drop_table("application_criteria")

    op.drop_index("ix_application_sections_project_order", table_name="application_sections")
    op.drop_index("ix_application_sections_owner_project", table_name="application_sections")
    op.drop_index("ix_application_sections_project_id", table_name="application_sections")
    op.drop_index("ix_application_sections_owner_id", table_name="application_sections")
    op.drop_table("application_sections")

    op.drop_index("ix_application_projects_owner_updated", table_name="application_projects")
    op.drop_index("ix_application_projects_owner_status", table_name="application_projects")
    op.drop_index("ix_application_projects_owner_id", table_name="application_projects")
    op.drop_table("application_projects")
