"""S7 申报材料包模型：项目、板块、评审标准、材料、缺口与快照。"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import new_id
from app.core.time import utcnow
from app.db.base import Base


class ApplicationProject(Base):
    __tablename__ = "application_projects"
    __table_args__ = (
        Index("ix_application_projects_owner_status", "owner_id", "status"),
        Index("ix_application_projects_owner_updated", "owner_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_type: Mapped[str] = mapped_column(String(20), nullable=False, default="title")
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    cutoff_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    applicant_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ApplicationSection(Base):
    __tablename__ = "application_sections"
    __table_args__ = (
        Index("ix_application_sections_owner_project", "owner_id", "project_id"),
        Index("ix_application_sections_project_order", "project_id", "sort_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("application_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_type: Mapped[str] = mapped_column(String(20), nullable=False, default="custom")
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ApplicationCriterion(Base):
    __tablename__ = "application_criteria"
    __table_args__ = (
        Index("ix_application_criteria_owner_project", "owner_id", "project_id"),
        Index("ix_application_criteria_project_order", "project_id", "sort_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("application_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    requirement_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hard_requirement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    source_locator: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ApplicationMaterial(Base):
    __tablename__ = "application_materials"
    __table_args__ = (
        Index("ix_application_materials_owner_project", "owner_id", "project_id"),
        Index("ix_application_materials_owner_criterion", "owner_id", "criterion_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("application_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("application_criteria.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    section_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("application_sections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    material_type: Mapped[str] = mapped_column(String(20), nullable=False, default="other")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    included: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ApplicationGap(Base):
    __tablename__ = "application_gaps"
    __table_args__ = (
        Index("ix_application_gaps_owner_project", "owner_id", "project_id"),
        Index("ix_application_gaps_project_status", "project_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("application_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("application_criteria.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    gap_type: Mapped[str] = mapped_column(String(20), nullable=False, default="missing")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="warning")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ApplicationSnapshot(Base):
    __tablename__ = "application_snapshots"
    __table_args__ = (
        UniqueConstraint("project_id", "version", name="uq_application_snapshot_version"),
        Index("ix_application_snapshots_owner_project", "owner_id", "project_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("application_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    trigger: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    data_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
