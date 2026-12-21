"""create today workbench tables

Revision ID: 20261221_0003
Revises: 20261221_0002
Create Date: 2026-12-21 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261221_0003"
down_revision: Union[str, None] = "20261221_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "teacher_statuses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("status_type", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=12), nullable=False, server_default="manual"),
        sa.Column(
            "start_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("end_at", sa.DateTime(), nullable=True),
        sa.Column("linked_class_id", sa.String(length=36), nullable=True),
        sa.Column("linked_slot_id", sa.String(length=36), nullable=True),
        sa.Column("note", sa.String(length=240), nullable=True),
        sa.Column(
            "suppress_reminders",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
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
    )
    op.create_index(
        "ix_teacher_statuses_owner_id",
        "teacher_statuses",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        "ix_teacher_statuses_owner_start",
        "teacher_statuses",
        ["owner_id", "start_at"],
        unique=False,
    )

    op.create_table(
        "wellness_settings",
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("work_start", sa.String(length=5), nullable=False, server_default="07:00"),
        sa.Column("work_end", sa.String(length=5), nullable=False, server_default="21:30"),
        sa.Column(
            "quiet_ranges_json",
            sa.Text(),
            nullable=False,
            server_default='[["12:30", "13:30"]]',
        ),
        sa.Column("sedentary_minutes", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("water_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("max_water_per_day", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("late_night_time", sa.String(length=5), nullable=False, server_default="22:30"),
        sa.Column(
            "late_night_hard_time",
            sa.String(length=5),
            nullable=False,
            server_default="23:30",
        ),
        sa.Column("weekend_mode", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("sound_enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("owner_id"),
    )

    op.create_table(
        "wellness_states",
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("active_since", sa.DateTime(), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(), nullable=True),
        sa.Column("active_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sedentary_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("water_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_break_at", sa.DateTime(), nullable=True),
        sa.Column("last_water_at", sa.DateTime(), nullable=True),
        sa.Column("sedentary_snooze_until", sa.DateTime(), nullable=True),
        sa.Column("water_snooze_until", sa.DateTime(), nullable=True),
        sa.Column("late_night_snooze_until", sa.DateTime(), nullable=True),
        sa.Column("sedentary_muted_date", sa.Date(), nullable=True),
        sa.Column("water_muted_date", sa.Date(), nullable=True),
        sa.Column("late_night_muted_date", sa.Date(), nullable=True),
        sa.Column("late_night_notified_date", sa.Date(), nullable=True),
        sa.Column("late_night_hard_notified_date", sa.Date(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("owner_id"),
    )

    op.create_table(
        "wellness_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("shown_at", sa.DateTime(), nullable=True),
        sa.Column("snooze_until", sa.DateTime(), nullable=True),
        sa.Column("meta_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_wellness_events_owner_id", "wellness_events", ["owner_id"], unique=False)
    op.create_index(
        "ix_wellness_events_owner_created",
        "wellness_events",
        ["owner_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "hydration_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column(
            "logged_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("amount_ml", sa.Integer(), nullable=False, server_default="250"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hydration_logs_owner_id", "hydration_logs", ["owner_id"], unique=False)
    op.create_index(
        "ix_hydration_logs_owner_logged",
        "hydration_logs",
        ["owner_id", "logged_at"],
        unique=False,
    )

    op.create_table(
        "weather_locations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("city_code", sa.String(length=40), nullable=False),
        sa.Column("city_name", sa.String(length=80), nullable=False),
        sa.Column("province", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("0")),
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
            "city_code",
            name="uq_weather_locations_owner_city",
        ),
    )
    op.create_index(
        "ix_weather_locations_owner_id",
        "weather_locations",
        ["owner_id"],
        unique=False,
    )

    op.create_table(
        "weather_caches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("location_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=False, server_default="open-meteo"),
        sa.Column(
            "fetched_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["weather_locations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_weather_caches_location_id",
        "weather_caches",
        ["location_id"],
        unique=False,
    )
    op.create_index(
        "ix_weather_caches_location_fetched",
        "weather_caches",
        ["location_id", "fetched_at"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="in_app"),
        sa.Column("notify_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("priority", sa.String(length=12), nullable=False, server_default="normal"),
        sa.Column("source", sa.String(length=24), nullable=False, server_default="system"),
        sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("dedupe_key", sa.String(length=160), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="unread"),
        sa.Column("snooze_until", sa.DateTime(), nullable=True),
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
    op.create_index("ix_notifications_owner_id", "notifications", ["owner_id"], unique=False)
    op.create_index(
        "ix_notifications_owner_status",
        "notifications",
        ["owner_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_owner_created",
        "notifications",
        ["owner_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "todo_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("priority", sa.String(length=12), nullable=False, server_default="normal"),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="open"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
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
    op.create_index("ix_todo_items_owner_id", "todo_items", ["owner_id"], unique=False)
    op.create_index(
        "ix_todo_items_owner_status",
        "todo_items",
        ["owner_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_todo_items_owner_due",
        "todo_items",
        ["owner_id", "due_date"],
        unique=False,
    )

    op.create_table(
        "inbox_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="inbox"),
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
    op.create_index("ix_inbox_items_owner_id", "inbox_items", ["owner_id"], unique=False)
    op.create_index(
        "ix_inbox_items_owner_status",
        "inbox_items",
        ["owner_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_inbox_items_owner_status", table_name="inbox_items")
    op.drop_index("ix_inbox_items_owner_id", table_name="inbox_items")
    op.drop_table("inbox_items")

    op.drop_index("ix_todo_items_owner_due", table_name="todo_items")
    op.drop_index("ix_todo_items_owner_status", table_name="todo_items")
    op.drop_index("ix_todo_items_owner_id", table_name="todo_items")
    op.drop_table("todo_items")

    op.drop_index("ix_notifications_owner_created", table_name="notifications")
    op.drop_index("ix_notifications_owner_status", table_name="notifications")
    op.drop_index("ix_notifications_owner_id", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_weather_caches_location_fetched", table_name="weather_caches")
    op.drop_index("ix_weather_caches_location_id", table_name="weather_caches")
    op.drop_table("weather_caches")

    op.drop_index("ix_weather_locations_owner_id", table_name="weather_locations")
    op.drop_table("weather_locations")

    op.drop_index("ix_hydration_logs_owner_logged", table_name="hydration_logs")
    op.drop_index("ix_hydration_logs_owner_id", table_name="hydration_logs")
    op.drop_table("hydration_logs")

    op.drop_index("ix_wellness_events_owner_created", table_name="wellness_events")
    op.drop_index("ix_wellness_events_owner_id", table_name="wellness_events")
    op.drop_table("wellness_events")

    op.drop_table("wellness_states")
    op.drop_table("wellness_settings")

    op.drop_index("ix_teacher_statuses_owner_start", table_name="teacher_statuses")
    op.drop_index("ix_teacher_statuses_owner_id", table_name="teacher_statuses")
    op.drop_table("teacher_statuses")
