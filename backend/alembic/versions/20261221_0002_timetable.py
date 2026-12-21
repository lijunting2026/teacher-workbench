"""create timetable tables

Revision ID: 20261221_0002
Revises: 20261220_0001
Create Date: 2026-12-21 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0002"
down_revision: Union[str, None] = "20261220_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "semesters",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "school_classes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("grade_name", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("class_no", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_school_classes_name"),
    )
    op.create_index("ix_school_classes_grade_name", "school_classes", ["grade_name"], unique=False)
    op.create_table(
        "timetable_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("semester_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False, server_default="标准课表"),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["semester_id"], ["semesters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_timetable_versions_semester_id", "timetable_versions", ["semester_id"], unique=False)
    op.create_table(
        "timetable_import_batches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("semester_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("stored_path", sa.String(length=500), nullable=True),
        sa.Column("teacher_name", sa.String(length=64), nullable=True),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warning_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("placeholders_added", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("report_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["semester_id"], ["semesters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["timetable_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_timetable_import_batches_semester_id",
        "timetable_import_batches",
        ["semester_id"],
        unique=False,
    )
    op.create_index(
        "ix_timetable_import_batches_version_id",
        "timetable_import_batches",
        ["version_id"],
        unique=False,
    )
    op.create_table(
        "timetable_slots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("semester_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("period_no", sa.Integer(), nullable=True),
        sa.Column("period_type", sa.String(length=24), nullable=False, server_default="regular"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("start_time", sa.String(length=5), nullable=False),
        sa.Column("end_time", sa.String(length=5), nullable=False),
        sa.Column("subject_name", sa.String(length=80), nullable=False),
        sa.Column("teacher_name", sa.String(length=64), nullable=True),
        sa.Column("owner_user_id", sa.String(length=36), nullable=True),
        sa.Column("room", sa.String(length=160), nullable=True),
        sa.Column("week_pattern", sa.String(length=16), nullable=False, server_default="all"),
        sa.Column("note", sa.String(length=240), nullable=True),
        sa.Column("source_batch_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["semester_id"], ["semesters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_batch_id"], ["timetable_import_batches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["version_id"], ["timetable_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_timetable_slots_version_id", "timetable_slots", ["version_id"], unique=False)
    op.create_index("ix_timetable_slots_semester_id", "timetable_slots", ["semester_id"], unique=False)
    op.create_index("ix_timetable_slots_class_id", "timetable_slots", ["class_id"], unique=False)
    op.create_index(
        "ix_timetable_slots_version_class_weekday",
        "timetable_slots",
        ["version_id", "class_id", "weekday"],
        unique=False,
    )
    op.create_index(
        "ix_timetable_slots_version_owner",
        "timetable_slots",
        ["version_id", "owner_user_id"],
        unique=False,
    )
    op.create_table(
        "timetable_changes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slot_id", sa.String(length=36), nullable=False),
        sa.Column("change_date", sa.Date(), nullable=False),
        sa.Column("change_type", sa.String(length=24), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("after_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("reason", sa.String(length=240), nullable=True),
        sa.Column("confirmed_by", sa.String(length=36), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["confirmed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["slot_id"], ["timetable_slots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_timetable_changes_slot_id", "timetable_changes", ["slot_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_timetable_changes_slot_id", table_name="timetable_changes")
    op.drop_table("timetable_changes")
    op.drop_index("ix_timetable_slots_version_owner", table_name="timetable_slots")
    op.drop_index("ix_timetable_slots_version_class_weekday", table_name="timetable_slots")
    op.drop_index("ix_timetable_slots_class_id", table_name="timetable_slots")
    op.drop_index("ix_timetable_slots_semester_id", table_name="timetable_slots")
    op.drop_index("ix_timetable_slots_version_id", table_name="timetable_slots")
    op.drop_table("timetable_slots")
    op.drop_index("ix_timetable_import_batches_version_id", table_name="timetable_import_batches")
    op.drop_index("ix_timetable_import_batches_semester_id", table_name="timetable_import_batches")
    op.drop_table("timetable_import_batches")
    op.drop_index("ix_timetable_versions_semester_id", table_name="timetable_versions")
    op.drop_table("timetable_versions")
    op.drop_index("ix_school_classes_grade_name", table_name="school_classes")
    op.drop_table("school_classes")
    op.drop_table("semesters")
