"""教学底座数据模型：教材册、教材节点、课标节点与外部资源链接。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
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


class TextbookVolume(Base):
    __tablename__ = "textbook_volumes"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "subject_name",
            "edition",
            "code",
            name="uq_textbook_volumes_key",
        ),
        Index("ix_textbook_volumes_owner_subject", "owner_id", "subject_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False)
    edition: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    grade_name: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TextbookNode(Base):
    __tablename__ = "textbook_nodes"
    __table_args__ = (
        UniqueConstraint("volume_id", "code", name="uq_textbook_nodes_key"),
        Index("ix_textbook_nodes_volume_parent", "volume_id", "parent_id"),
        Index("ix_textbook_nodes_owner", "owner_id", "volume_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    volume_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("textbook_volumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("textbook_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    node_type: Mapped[str] = mapped_column(String(16), nullable=False, default="section")
    code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    keywords: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    standard_code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class CurriculumStandardNode(Base):
    __tablename__ = "curriculum_standard_nodes"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "subject_name",
            "edition",
            "code",
            name="uq_curriculum_standards_key",
        ),
        Index(
            "ix_curriculum_standards_owner_subject",
            "owner_id",
            "subject_name",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False)
    edition: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parent_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("curriculum_standard_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    level: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ExternalResourceLink(Base):
    __tablename__ = "external_resource_links"
    __table_args__ = (
        Index("ix_external_links_owner_subject", "owner_id", "subject_name"),
        Index("ix_external_links_scope", "scope", "volume_id", "node_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="custom")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="global")
    volume_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("textbook_volumes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    node_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("textbook_nodes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    keywords: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    offline_hint: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
