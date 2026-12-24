"""成长与总结模块模型：档案、教育活动、课后复盘、工作总结与证据。"""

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


class GrowthRecord(Base):
    __tablename__ = "growth_records"
    __table_args__ = (
        Index("ix_growth_records_owner_date", "owner_id", "issued_on"),
        Index("ix_growth_records_owner_type", "owner_id", "record_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_type: Mapped[str] = mapped_column(String(24), nullable=False, default="certificate")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    issuer: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    issued_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    certificate_no: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    credit_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    verification_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
    )
    reminder_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class EducationActivity(Base):
    __tablename__ = "education_activities"
    __table_args__ = (
        Index("ix_education_activities_owner_date", "owner_id", "activity_date"),
        Index("ix_education_activities_owner_type", "owner_id", "activity_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    activity_type: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="theme_class",
    )
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    activity_date: Mapped[date] = mapped_column(Date, nullable=False)
    location: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    participant_scope: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    outcome: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ActivityImage(Base):
    __tablename__ = "activity_images"
    __table_args__ = (
        Index("ix_activity_images_owner_activity", "owner_id", "activity_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    activity_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("education_activities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(80), nullable=False, default="image/jpeg")
    caption: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class AfterClassReflection(Base):
    __tablename__ = "after_class_reflections"
    __table_args__ = (
        Index("ix_after_class_reflections_owner_date", "owner_id", "reflection_date"),
        Index("ix_after_class_reflections_owner_class", "owner_id", "class_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    class_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("school_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lesson_plan_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("lesson_plans.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lesson_title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    reflection_date: Mapped[date] = mapped_column(Date, nullable=False)
    smooth: Mapped[str] = mapped_column(Text, nullable=False, default="")
    blocker: Mapped[str] = mapped_column(Text, nullable=False, default="")
    next_adjustment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WorkSummary(Base):
    __tablename__ = "work_summaries"
    __table_args__ = (
        Index("ix_work_summaries_owner_period", "owner_id", "period_start", "period_end"),
        Index("ix_work_summaries_owner_updated", "owner_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False, default="month")
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft")
    is_sufficient: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    use_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_polished: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WorkSummarySection(Base):
    __tablename__ = "work_summary_sections"
    __table_args__ = (
        UniqueConstraint("summary_id", "section_key", name="uq_summary_section_key"),
        Index("ix_work_summary_sections_summary_order", "summary_id", "sort_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    summary_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("work_summaries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_key: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="rule")
    ai_draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class WorkSummaryEvidence(Base):
    __tablename__ = "work_summary_evidences"
    __table_args__ = (
        Index("ix_work_summary_evidences_summary", "summary_id", "section_key"),
        Index("ix_work_summary_evidences_source", "source_type", "source_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    summary_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("work_summaries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_key: Mapped[str] = mapped_column(String(32), nullable=False, default="overview")
    section_keys_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    route: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class WorkSummaryVersion(Base):
    __tablename__ = "work_summary_versions"
    __table_args__ = (
        UniqueConstraint("summary_id", "version_no", name="uq_summary_version_no"),
        Index("ix_work_summary_versions_summary", "summary_id", "version_no"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    summary_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("work_summaries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
