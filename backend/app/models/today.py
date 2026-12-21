"""今日工作台模型：教师状态、健康、天气、通知、待办与收集箱。"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import new_id
from app.core.time import utcnow
from app.db.base import Base


class TeacherStatus(Base):
    __tablename__ = "teacher_statuses"
    __table_args__ = (
        Index("ix_teacher_statuses_owner_start", "owner_id", "start_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(12), nullable=False, default="manual")
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    linked_class_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    linked_slot_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    suppress_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WellnessSetting(Base):
    __tablename__ = "wellness_settings"

    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    work_start: Mapped[str] = mapped_column(String(5), nullable=False, default="07:00")
    work_end: Mapped[str] = mapped_column(String(5), nullable=False, default="21:30")
    quiet_ranges_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default='[["12:30", "13:30"]]',
    )
    sedentary_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    water_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    max_water_per_day: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    late_night_time: Mapped[str] = mapped_column(String(5), nullable=False, default="22:30")
    late_night_hard_time: Mapped[str] = mapped_column(String(5), nullable=False, default="23:30")
    weekend_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sound_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WellnessState(Base):
    __tablename__ = "wellness_states"

    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    active_since: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sedentary_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    water_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_break_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_water_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sedentary_snooze_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    water_snooze_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    late_night_snooze_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sedentary_muted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    water_muted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    late_night_muted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    late_night_notified_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    late_night_hard_notified_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WellnessEvent(Base):
    __tablename__ = "wellness_events"
    __table_args__ = (
        Index("ix_wellness_events_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    shown_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    snooze_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    meta_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class HydrationLog(Base):
    __tablename__ = "hydration_logs"
    __table_args__ = (
        Index("ix_hydration_logs_owner_logged", "owner_id", "logged_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    logged_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    amount_ml: Mapped[int] = mapped_column(Integer, nullable=False, default=250)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class WeatherLocation(Base):
    __tablename__ = "weather_locations"
    __table_args__ = (
        UniqueConstraint("owner_id", "city_code", name="uq_weather_locations_owner_city"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    city_code: Mapped[str] = mapped_column(String(40), nullable=False)
    city_name: Mapped[str] = mapped_column(String(80), nullable=False)
    province: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WeatherCache(Base):
    __tablename__ = "weather_caches"
    __table_args__ = (
        Index("ix_weather_caches_location_fetched", "location_id", "fetched_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    location_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("weather_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(24), nullable=False, default="open-meteo")
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_owner_status", "owner_id", "status"),
        Index("ix_notifications_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False, default="in_app")
    notify_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    priority: Mapped[str] = mapped_column(String(12), nullable=False, default="normal")
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="system")
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="unread")
    snooze_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TodoItem(Base):
    __tablename__ = "todo_items"
    __table_args__ = (
        Index("ix_todo_items_owner_status", "owner_id", "status"),
        Index("ix_todo_items_owner_due", "owner_id", "due_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(12), nullable=False, default="normal")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="open")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class InboxItem(Base):
    __tablename__ = "inbox_items"
    __table_args__ = (
        Index("ix_inbox_items_owner_status", "owner_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="inbox")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
