"""create class workbench tables

Revision ID: 20261221_0004
Revises: 20261221_0003
Create Date: 2026-12-21 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0004"
down_revision: Union[str, None] = "20261221_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "students",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("student_no", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("gender", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("extra_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_students_owner_id", "students", ["owner_id"], unique=False)
    op.create_index("ix_students_class_id", "students", ["class_id"], unique=False)
    op.create_index("ix_students_owner_class", "students", ["owner_id", "class_id"], unique=False)
    op.create_index(
        "ix_students_owner_deleted",
        "students",
        ["owner_id", "deleted_at"],
        unique=False,
    )

    op.create_table(
        "classroom_layouts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("cols", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("aisle_every", sa.Integer(), nullable=False, server_default="2"),
        sa.Column(
            "podium_position",
            sa.String(length=12),
            nullable=False,
            server_default="front",
        ),
        sa.Column(
            "show_student_no",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "show_seat_no",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "print_orientation",
            sa.String(length=12),
            nullable=False,
            server_default="landscape",
        ),
        sa.Column("print_margin_mm", sa.Integer(), nullable=False, server_default="10"),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "class_id",
            name="uq_classroom_layouts_owner_class",
        ),
    )
    op.create_index(
        "ix_classroom_layouts_owner_id",
        "classroom_layouts",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_classroom_layouts_class_id",
        "classroom_layouts",
        ["class_id"],
        unique=False,
    )

    op.create_table(
        "seat_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("row_no", sa.Integer(), nullable=False),
        sa.Column("col_no", sa.Integer(), nullable=False),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "class_id",
            "row_no",
            "col_no",
            name="uq_seat_assignments_position",
        ),
        sa.UniqueConstraint(
            "owner_id",
            "class_id",
            "student_id",
            name="uq_seat_assignments_student",
        ),
    )
    op.create_index("ix_seat_assignments_owner_id", "seat_assignments", ["owner_id"], unique=False)
    op.create_index("ix_seat_assignments_class_id", "seat_assignments", ["class_id"], unique=False)
    op.create_index(
        "ix_seat_assignments_student_id",
        "seat_assignments",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        "ix_seat_assignments_owner_class",
        "seat_assignments",
        ["owner_id", "class_id"],
        unique=False,
    )

    op.create_table(
        "seat_change_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("after_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("note", sa.String(length=240), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_seat_change_logs_owner_id", "seat_change_logs", ["owner_id"], unique=False)
    op.create_index("ix_seat_change_logs_class_id", "seat_change_logs", ["class_id"], unique=False)
    op.create_index(
        "ix_seat_change_logs_owner_class_created",
        "seat_change_logs",
        ["owner_id", "class_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "student_timeline_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("record_type", sa.String(length=24), nullable=False, server_default="general"),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("subject_name", sa.String(length=80), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_student_timeline_records_owner_id",
        "student_timeline_records",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_student_timeline_records_class_id",
        "student_timeline_records",
        ["class_id"],
        unique=False,
    )
    op.create_index(
        "ix_student_timeline_records_student_id",
        "student_timeline_records",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        "ix_timeline_owner_student_date",
        "student_timeline_records",
        ["owner_id", "student_id", "occurred_on"],
        unique=False,
    )
    op.create_index(
        "ix_timeline_owner_class_date",
        "student_timeline_records",
        ["owner_id", "class_id", "occurred_on"],
        unique=False,
    )

    op.create_table(
        "family_contact_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("student_id", sa.String(length=36), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="phone"),
        sa.Column("contact_date", sa.Date(), nullable=False),
        sa.Column("contact_person", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("topic", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("draft", sa.Text(), nullable=False, server_default=""),
        sa.Column("follow_up", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="recorded"),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_family_contact_records_owner_id",
        "family_contact_records",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_family_contact_records_class_id",
        "family_contact_records",
        ["class_id"],
        unique=False,
    )
    op.create_index(
        "ix_family_contact_records_student_id",
        "family_contact_records",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        "ix_family_contacts_owner_class_date",
        "family_contact_records",
        ["owner_id", "class_id", "contact_date"],
        unique=False,
    )
    op.create_index(
        "ix_family_contacts_owner_student",
        "family_contact_records",
        ["owner_id", "student_id"],
        unique=False,
    )

    op.create_table(
        "class_weekly_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("class_id", sa.String(length=36), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("week_end", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("auto_summary_json", sa.Text(), nullable=False, server_default="{}"),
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
        sa.ForeignKeyConstraint(["class_id"], ["school_classes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "owner_id",
            "class_id",
            "week_start",
            name="uq_class_weekly_reports_owner_class_week",
        ),
    )
    op.create_index(
        "ix_class_weekly_reports_owner_id",
        "class_weekly_reports",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_class_weekly_reports_class_id",
        "class_weekly_reports",
        ["class_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_class_weekly_reports_class_id", table_name="class_weekly_reports")
    op.drop_index("ix_class_weekly_reports_owner_id", table_name="class_weekly_reports")
    op.drop_table("class_weekly_reports")

    op.drop_index("ix_family_contacts_owner_student", table_name="family_contact_records")
    op.drop_index("ix_family_contacts_owner_class_date", table_name="family_contact_records")
    op.drop_index("ix_family_contact_records_student_id", table_name="family_contact_records")
    op.drop_index("ix_family_contact_records_class_id", table_name="family_contact_records")
    op.drop_index("ix_family_contact_records_owner_id", table_name="family_contact_records")
    op.drop_table("family_contact_records")

    op.drop_index("ix_timeline_owner_class_date", table_name="student_timeline_records")
    op.drop_index("ix_timeline_owner_student_date", table_name="student_timeline_records")
    op.drop_index("ix_student_timeline_records_student_id", table_name="student_timeline_records")
    op.drop_index("ix_student_timeline_records_class_id", table_name="student_timeline_records")
    op.drop_index("ix_student_timeline_records_owner_id", table_name="student_timeline_records")
    op.drop_table("student_timeline_records")

    op.drop_index(
        "ix_seat_change_logs_owner_class_created",
        table_name="seat_change_logs",
    )
    op.drop_index("ix_seat_change_logs_class_id", table_name="seat_change_logs")
    op.drop_index("ix_seat_change_logs_owner_id", table_name="seat_change_logs")
    op.drop_table("seat_change_logs")

    op.drop_index("ix_seat_assignments_owner_class", table_name="seat_assignments")
    op.drop_index("ix_seat_assignments_student_id", table_name="seat_assignments")
    op.drop_index("ix_seat_assignments_class_id", table_name="seat_assignments")
    op.drop_index("ix_seat_assignments_owner_id", table_name="seat_assignments")
    op.drop_table("seat_assignments")

    op.drop_index("ix_classroom_layouts_class_id", table_name="classroom_layouts")
    op.drop_index("ix_classroom_layouts_owner_id", table_name="classroom_layouts")
    op.drop_table("classroom_layouts")

    op.drop_index("ix_students_owner_deleted", table_name="students")
    op.drop_index("ix_students_owner_class", table_name="students")
    op.drop_index("ix_students_class_id", table_name="students")
    op.drop_index("ix_students_owner_id", table_name="students")
    op.drop_table("students")
