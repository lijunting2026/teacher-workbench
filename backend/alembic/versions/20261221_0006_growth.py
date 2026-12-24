"""create growth and summary workbench tables

Revision ID: 20261221_0006
Revises: 20261221_0005
Create Date: 2026-12-21 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0006"
down_revision: Union[str, None] = "20261221_0005"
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
        "growth_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("record_type", sa.String(length=24), nullable=False, server_default="certificate"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("issuer", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("certificate_no", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("credit_hours", sa.Float(), nullable=False, server_default="0"),
        sa.Column("verification_status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("reminder_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("evidence_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("local_path", sa.String(length=500), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_growth_records_owner_id", "growth_records", ["owner_id"], unique=False)
    op.create_index(
        "ix_growth_records_owner_date",
        "growth_records",
        ["owner_id", "issued_on"],
        unique=False,
    )
    op.create_index(
        "ix_growth_records_owner_type",
        "growth_records",
        ["owner_id", "record_type"],
        unique=False,
    )

    op.create_table(
        "education_activities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("activity_type", sa.String(length=24), nullable=False, server_default="theme_class"),
        sa.Column("role", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("activity_date", sa.Date(), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("participant_scope", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("outcome", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_education_activities_owner_id",
        "education_activities",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_education_activities_owner_date",
        "education_activities",
        ["owner_id", "activity_date"],
        unique=False,
    )
    op.create_index(
        "ix_education_activities_owner_type",
        "education_activities",
        ["owner_id", "activity_type"],
        unique=False,
    )

    op.create_table(
        "activity_images",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("activity_id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("stored_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False, server_default="image/jpeg"),
        sa.Column("caption", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["education_activities.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activity_images_owner_id", "activity_images", ["owner_id"], unique=False)
    op.create_index(
        "ix_activity_images_activity_id",
        "activity_images",
        ["activity_id"],
        unique=False,
    )
    op.create_index(
        "ix_activity_images_owner_activity",
        "activity_images",
        ["owner_id", "activity_id"],
        unique=False,
    )

    op.create_table(
        "after_class_reflections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=True),
        sa.Column("lesson_plan_id", sa.String(length=36), nullable=True),
        sa.Column("lesson_title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("reflection_date", sa.Date(), nullable=False),
        sa.Column("smooth", sa.Text(), nullable=False, server_default=""),
        sa.Column("blocker", sa.Text(), nullable=False, server_default=""),
        sa.Column("next_adjustment", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lesson_plan_id"], ["lesson_plans.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_after_class_reflections_owner_id",
        "after_class_reflections",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_after_class_reflections_class_id",
        "after_class_reflections",
        ["class_id"],
        unique=False,
    )
    op.create_index(
        "ix_after_class_reflections_lesson_plan_id",
        "after_class_reflections",
        ["lesson_plan_id"],
        unique=False,
    )
    op.create_index(
        "ix_after_class_reflections_owner_date",
        "after_class_reflections",
        ["owner_id", "reflection_date"],
        unique=False,
    )
    op.create_index(
        "ix_after_class_reflections_owner_class",
        "after_class_reflections",
        ["owner_id", "class_id"],
        unique=False,
    )

    op.create_table(
        "work_summaries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False, server_default="month"),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="draft"),
        sa.Column("is_sufficient", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("source_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stats_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("use_ai", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("ai_polished", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "generated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        *_timestamps(),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_work_summaries_owner_id", "work_summaries", ["owner_id"], unique=False)
    op.create_index(
        "ix_work_summaries_owner_period",
        "work_summaries",
        ["owner_id", "period_start", "period_end"],
        unique=False,
    )
    op.create_index(
        "ix_work_summaries_owner_updated",
        "work_summaries",
        ["owner_id", "updated_at"],
        unique=False,
    )

    op.create_table(
        "work_summary_sections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("summary_id", sa.String(length=36), nullable=False),
        sa.Column("section_key", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_kind", sa.String(length=16), nullable=False, server_default="rule"),
        sa.Column("ai_draft", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        *_timestamps(),
        sa.ForeignKeyConstraint(["summary_id"], ["work_summaries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("summary_id", "section_key", name="uq_summary_section_key"),
    )
    op.create_index(
        "ix_work_summary_sections_summary_id",
        "work_summary_sections",
        ["summary_id"],
        unique=False,
    )
    op.create_index(
        "ix_work_summary_sections_summary_order",
        "work_summary_sections",
        ["summary_id", "sort_order"],
        unique=False,
    )

    op.create_table(
        "work_summary_evidences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("summary_id", sa.String(length=36), nullable=False),
        sa.Column("section_key", sa.String(length=32), nullable=False, server_default="overview"),
        sa.Column("section_keys_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("occurred_on", sa.Date(), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("route", sa.String(length=160), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["summary_id"], ["work_summaries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_work_summary_evidences_summary_id",
        "work_summary_evidences",
        ["summary_id"],
        unique=False,
    )
    op.create_index(
        "ix_work_summary_evidences_summary",
        "work_summary_evidences",
        ["summary_id", "section_key"],
        unique=False,
    )
    op.create_index(
        "ix_work_summary_evidences_source",
        "work_summary_evidences",
        ["source_type", "source_id"],
        unique=False,
    )

    op.create_table(
        "work_summary_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("summary_id", sa.String(length=36), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("note", sa.String(length=240), nullable=False, server_default=""),
        sa.Column("snapshot_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["summary_id"], ["work_summaries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("summary_id", "version_no", name="uq_summary_version_no"),
    )
    op.create_index(
        "ix_work_summary_versions_summary_id",
        "work_summary_versions",
        ["summary_id"],
        unique=False,
    )
    op.create_index(
        "ix_work_summary_versions_summary",
        "work_summary_versions",
        ["summary_id", "version_no"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_work_summary_versions_summary", table_name="work_summary_versions")
    op.drop_index("ix_work_summary_versions_summary_id", table_name="work_summary_versions")
    op.drop_table("work_summary_versions")

    op.drop_index("ix_work_summary_evidences_source", table_name="work_summary_evidences")
    op.drop_index("ix_work_summary_evidences_summary", table_name="work_summary_evidences")
    op.drop_index("ix_work_summary_evidences_summary_id", table_name="work_summary_evidences")
    op.drop_table("work_summary_evidences")

    op.drop_index("ix_work_summary_sections_summary_order", table_name="work_summary_sections")
    op.drop_index("ix_work_summary_sections_summary_id", table_name="work_summary_sections")
    op.drop_table("work_summary_sections")

    op.drop_index("ix_work_summaries_owner_updated", table_name="work_summaries")
    op.drop_index("ix_work_summaries_owner_period", table_name="work_summaries")
    op.drop_index("ix_work_summaries_owner_id", table_name="work_summaries")
    op.drop_table("work_summaries")

    op.drop_index(
        "ix_after_class_reflections_owner_class",
        table_name="after_class_reflections",
    )
    op.drop_index(
        "ix_after_class_reflections_owner_date",
        table_name="after_class_reflections",
    )
    op.drop_index(
        "ix_after_class_reflections_lesson_plan_id",
        table_name="after_class_reflections",
    )
    op.drop_index(
        "ix_after_class_reflections_class_id",
        table_name="after_class_reflections",
    )
    op.drop_index(
        "ix_after_class_reflections_owner_id",
        table_name="after_class_reflections",
    )
    op.drop_table("after_class_reflections")

    op.drop_index("ix_activity_images_owner_activity", table_name="activity_images")
    op.drop_index("ix_activity_images_activity_id", table_name="activity_images")
    op.drop_index("ix_activity_images_owner_id", table_name="activity_images")
    op.drop_table("activity_images")

    op.drop_index(
        "ix_education_activities_owner_type",
        table_name="education_activities",
    )
    op.drop_index(
        "ix_education_activities_owner_date",
        table_name="education_activities",
    )
    op.drop_index(
        "ix_education_activities_owner_id",
        table_name="education_activities",
    )
    op.drop_table("education_activities")

    op.drop_index("ix_growth_records_owner_type", table_name="growth_records")
    op.drop_index("ix_growth_records_owner_date", table_name="growth_records")
    op.drop_index("ix_growth_records_owner_id", table_name="growth_records")
    op.drop_table("growth_records")
