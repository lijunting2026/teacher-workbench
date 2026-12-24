"""成长与总结模块接口数据结构。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

GrowthRecordType = Literal[
    "certificate",
    "honor",
    "training",
    "observation",
    "open_class",
    "research",
]
VerificationStatus = Literal["pending", "verified", "missing"]
ActivityType = Literal[
    "theme_class",
    "class_meeting",
    "practice",
    "volunteer",
    "lecture",
    "other",
]
PeriodType = Literal["month", "quarter", "year", "semester", "custom"]
SummaryStatus = Literal["draft", "final"]


class GrowthClassOut(BaseModel):
    id: str
    name: str
    grade_name: str
    class_no: int | None = None


class GrowthRecordOut(BaseModel):
    id: str
    record_type: str
    record_type_label: str
    title: str
    issuer: str = ""
    issued_on: date | None = None
    expires_on: date | None = None
    certificate_no: str = ""
    credit_hours: float = 0.0
    verification_status: str
    verification_status_label: str = ""
    reminder_enabled: bool = True
    evidence_summary: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    local_path: str | None = None
    days_to_expiry: int | None = None
    is_expired: bool = False
    created_at: datetime
    updated_at: datetime


class GrowthRecordCreateIn(BaseModel):
    record_type: GrowthRecordType = "certificate"
    title: str = Field(min_length=1, max_length=160)
    issuer: str = Field(default="", max_length=160)
    issued_on: date | None = None
    expires_on: date | None = None
    certificate_no: str = Field(default="", max_length=120)
    credit_hours: float = Field(default=0.0, ge=0, le=10000)
    verification_status: VerificationStatus = "pending"
    reminder_enabled: bool = True
    evidence_summary: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    local_path: str | None = Field(default=None, max_length=500)


class GrowthRecordUpdateIn(BaseModel):
    record_type: GrowthRecordType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    issuer: str | None = Field(default=None, max_length=160)
    issued_on: date | None = None
    expires_on: date | None = None
    certificate_no: str | None = Field(default=None, max_length=120)
    credit_hours: float | None = Field(default=None, ge=0, le=10000)
    verification_status: VerificationStatus | None = None
    reminder_enabled: bool | None = None
    evidence_summary: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    local_path: str | None = Field(default=None, max_length=500)


class GrowthReminderOut(BaseModel):
    record_id: str
    kind: str
    kind_label: str
    title: str
    expires_on: date
    days_left: int
    level: str
    message: str


class GrowthOverviewOut(BaseModel):
    record_count: int = 0
    certificate_count: int = 0
    honor_count: int = 0
    training_count: int = 0
    observation_count: int = 0
    open_class_count: int = 0
    research_count: int = 0
    pending_verification_count: int = 0
    evidence_gap_count: int = 0
    activity_count: int = 0
    reflection_count: int = 0
    summary_count: int = 0
    last_updated_at: datetime | None = None
    ai_available: bool = False
    reminders: list[GrowthReminderOut] = Field(default_factory=list)
    recent_records: list[GrowthRecordOut] = Field(default_factory=list)
    classes: list[GrowthClassOut] = Field(default_factory=list)


class ActivityImageOut(BaseModel):
    id: str
    activity_id: str
    filename: str
    caption: str = ""
    content_type: str = "image/jpeg"
    size_bytes: int = 0
    url: str = ""
    created_at: datetime


class EducationActivityOut(BaseModel):
    id: str
    title: str
    activity_type: str
    activity_type_label: str = ""
    role: str = ""
    activity_date: date
    location: str = ""
    participant_scope: str = ""
    description: str = ""
    outcome: str = ""
    tags: list[str] = Field(default_factory=list)
    images: list[ActivityImageOut] = Field(default_factory=list)
    image_count: int = 0
    created_at: datetime
    updated_at: datetime


class EducationActivityCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    activity_type: ActivityType = "theme_class"
    role: str = Field(default="", max_length=80)
    activity_date: date | None = None
    location: str = Field(default="", max_length=160)
    participant_scope: str = Field(default="", max_length=120)
    description: str = ""
    outcome: str = ""
    tags: list[str] = Field(default_factory=list)


class EducationActivityUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    activity_type: ActivityType | None = None
    role: str | None = Field(default=None, max_length=80)
    activity_date: date | None = None
    location: str | None = Field(default=None, max_length=160)
    participant_scope: str | None = Field(default=None, max_length=120)
    description: str | None = None
    outcome: str | None = None
    tags: list[str] | None = None


class AfterClassReflectionOut(BaseModel):
    id: str
    class_id: str | None = None
    class_name: str | None = None
    lesson_plan_id: str | None = None
    lesson_title: str = ""
    reflection_date: date
    smooth: str = ""
    blocker: str = ""
    next_adjustment: str = ""
    created_at: datetime
    updated_at: datetime


class AfterClassReflectionCreateIn(BaseModel):
    class_id: str | None = None
    lesson_plan_id: str | None = None
    lesson_title: str = Field(default="", max_length=160)
    reflection_date: date | None = None
    smooth: str = ""
    blocker: str = ""
    next_adjustment: str = ""


class AfterClassReflectionUpdateIn(BaseModel):
    class_id: str | None = None
    lesson_plan_id: str | None = None
    lesson_title: str | None = Field(default=None, max_length=160)
    reflection_date: date | None = None
    smooth: str | None = None
    blocker: str | None = None
    next_adjustment: str | None = None


class WorkSummaryGenerateIn(BaseModel):
    period_type: PeriodType = "month"
    period_start: date | None = None
    period_end: date | None = None
    title: str | None = Field(default=None, max_length=160)


class SummarySectionUpdateIn(BaseModel):
    section_key: str = Field(min_length=1, max_length=32)
    content: str = ""


class WorkSummaryUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    status: SummaryStatus | None = None
    version_note: str = Field(default="", max_length=240)
    sections: list[SummarySectionUpdateIn] | None = None


class SummaryEvidenceOut(BaseModel):
    id: str
    section_key: str
    section_keys: list[str] = Field(default_factory=list)
    source_type: str
    source_type_label: str = ""
    source_id: str
    occurred_on: date | None = None
    title: str = ""
    excerpt: str = ""
    route: str = ""


class WorkSummarySectionOut(BaseModel):
    id: str
    section_key: str
    title: str
    content: str = ""
    sort_order: int = 0
    source_kind: str = "rule"
    ai_draft: bool = False
    evidence: list[SummaryEvidenceOut] = Field(default_factory=list)


class SummaryVersionOut(BaseModel):
    id: str
    version_no: int
    title: str = ""
    note: str = ""
    created_at: datetime


class WorkSummaryOut(BaseModel):
    id: str
    title: str
    period_type: str
    period_type_label: str = ""
    period_start: date
    period_end: date
    period_label: str = ""
    status: str
    status_label: str = ""
    is_sufficient: bool = False
    message: str = ""
    source_count: int = 0
    version_no: int = 1
    use_ai: bool = False
    ai_polished: bool = False
    ai_available: bool = False
    generated_at: datetime
    created_at: datetime
    updated_at: datetime


class WorkSummaryDetailOut(WorkSummaryOut):
    stats: dict[str, int] = Field(default_factory=dict)
    sections: list[WorkSummarySectionOut] = Field(default_factory=list)
    versions: list[SummaryVersionOut] = Field(default_factory=list)


class SummaryPolishOut(BaseModel):
    detail: WorkSummaryDetailOut
    message: str = ""
