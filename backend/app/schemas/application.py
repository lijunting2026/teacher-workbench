"""S7 申报材料包接口数据结构。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

ProjectType = Literal["title", "honor", "recommend", "custom"]
ProjectStatus = Literal["draft", "ready", "archived"]
SectionType = Literal["cover", "toc", "checklist", "profile", "summary", "appendix", "custom"]
MaterialType = Literal[
    "certificate",
    "honor",
    "training",
    "lesson",
    "paper",
    "award",
    "other",
]
GapType = Literal["missing", "unclear", "expired", "low_evidence", "date_unverified"]
GapSeverity = Literal["blocking", "warning", "info"]
GapStatus = Literal["open", "resolved", "ignored"]
GapSource = Literal["auto", "manual"]


class ApplicationSectionOut(BaseModel):
    id: str
    project_id: str
    section_type: str
    section_type_label: str = ""
    title: str
    content: str = ""
    sort_order: int = 0
    enabled: bool = True
    material_count: int = 0
    updated_at: datetime


class ApplicationCriterionOut(BaseModel):
    id: str
    project_id: str
    criterion_code: str = ""
    category: str = ""
    title: str
    requirement_text: str = ""
    hard_requirement: bool = False
    source_title: str = ""
    source_locator: str = ""
    sort_order: int = 0
    material_count: int = 0
    included_material_count: int = 0
    covered: bool = False
    updated_at: datetime


class ApplicationMaterialOut(BaseModel):
    id: str
    project_id: str
    criterion_id: str | None = None
    criterion_title: str = ""
    section_id: str | None = None
    section_title: str = ""
    title: str
    material_type: str
    material_type_label: str = ""
    description: str = ""
    evidence_date: date | None = None
    source_note: str = ""
    included: bool = True
    sort_order: int = 0
    updated_at: datetime


class ApplicationGapOut(BaseModel):
    id: str
    project_id: str
    criterion_id: str | None = None
    criterion_title: str = ""
    gap_type: str
    gap_type_label: str = ""
    source: str = "manual"
    source_label: str = ""
    severity: str
    severity_label: str = ""
    title: str
    detail: str = ""
    suggested_action: str = ""
    due_date: date | None = None
    status: str
    status_label: str = ""
    resolved_at: datetime | None = None
    sort_order: int = 0
    created_at: datetime
    updated_at: datetime


class ApplicationSnapshotOut(BaseModel):
    id: str
    project_id: str
    version: int
    label: str = ""
    trigger: str = "manual"
    trigger_label: str = ""
    criteria_count: int = 0
    material_count: int = 0
    gap_count: int = 0
    completeness_percent: int | None = None
    created_at: datetime


class ApplicationMetricsOut(BaseModel):
    criteria_count: int = 0
    covered_criteria_count: int = 0
    completeness_percent: int | None = None
    material_count: int = 0
    included_material_count: int = 0
    section_count: int = 0
    section_filled_count: int = 0
    open_gap_count: int = 0
    blocking_open_gap_count: int = 0
    message: str = ""


class ApplicationProjectOut(BaseModel):
    id: str
    project_type: str
    project_type_label: str = ""
    name: str
    cutoff_date: date | None = None
    days_to_cutoff: int | None = None
    status: str
    status_label: str = ""
    applicant_name: str = ""
    notes: str = ""
    completeness_percent: int | None = None
    criteria_count: int = 0
    material_count: int = 0
    open_gap_count: int = 0
    snapshot_count: int = 0
    created_at: datetime
    updated_at: datetime


class ApplicationProjectDetailOut(ApplicationProjectOut):
    sections: list[ApplicationSectionOut] = Field(default_factory=list)
    criteria: list[ApplicationCriterionOut] = Field(default_factory=list)
    materials: list[ApplicationMaterialOut] = Field(default_factory=list)
    gaps: list[ApplicationGapOut] = Field(default_factory=list)
    snapshots: list[ApplicationSnapshotOut] = Field(default_factory=list)
    metrics: ApplicationMetricsOut = Field(default_factory=ApplicationMetricsOut)


class ApplicationOverviewOut(BaseModel):
    project_count: int = 0
    active_project_count: int = 0
    archived_project_count: int = 0
    open_gap_count: int = 0
    blocking_gap_count: int = 0
    material_count: int = 0
    current_project: ApplicationProjectOut | None = None
    projects: list[ApplicationProjectOut] = Field(default_factory=list)


class ApplicationProjectCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    project_type: ProjectType = "title"
    cutoff_date: date | None = None
    applicant_name: str = Field(default="", max_length=80)
    notes: str = ""


class ApplicationProjectUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    project_type: ProjectType | None = None
    cutoff_date: date | None = None
    status: ProjectStatus | None = None
    applicant_name: str | None = Field(default=None, max_length=80)
    notes: str | None = None


class ApplicationSectionCreateIn(BaseModel):
    section_type: SectionType = "custom"
    title: str = Field(min_length=1, max_length=80)
    content: str = ""
    enabled: bool = True
    sort_order: int | None = None


class ApplicationSectionUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    content: str | None = None
    enabled: bool | None = None
    sort_order: int | None = None


class ApplicationSectionReorderIn(BaseModel):
    section_ids: list[str] = Field(default_factory=list)


class ApplicationCriterionCreateIn(BaseModel):
    criterion_code: str = Field(default="", max_length=40)
    category: str = Field(default="", max_length=60)
    title: str = Field(min_length=1, max_length=160)
    requirement_text: str = ""
    hard_requirement: bool = False
    source_title: str = Field(default="", max_length=160)
    source_locator: str = Field(default="", max_length=200)
    sort_order: int | None = None


class ApplicationCriterionUpdateIn(BaseModel):
    criterion_code: str | None = Field(default=None, max_length=40)
    category: str | None = Field(default=None, max_length=60)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    requirement_text: str | None = None
    hard_requirement: bool | None = None
    source_title: str | None = Field(default=None, max_length=160)
    source_locator: str | None = Field(default=None, max_length=200)
    sort_order: int | None = None


class ApplicationMaterialCreateIn(BaseModel):
    criterion_id: str | None = None
    section_id: str | None = None
    title: str = Field(min_length=1, max_length=160)
    material_type: MaterialType = "other"
    description: str = ""
    evidence_date: date | None = None
    source_note: str = Field(default="", max_length=240)
    included: bool = True
    sort_order: int | None = None


class ApplicationMaterialUpdateIn(BaseModel):
    criterion_id: str | None = None
    section_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    material_type: MaterialType | None = None
    description: str | None = None
    evidence_date: date | None = None
    source_note: str | None = Field(default=None, max_length=240)
    included: bool | None = None
    sort_order: int | None = None


class ApplicationGapCreateIn(BaseModel):
    criterion_id: str | None = None
    gap_type: GapType = "missing"
    severity: GapSeverity = "warning"
    title: str = Field(min_length=1, max_length=160)
    detail: str = ""
    suggested_action: str = ""
    due_date: date | None = None
    sort_order: int | None = None


class ApplicationGapUpdateIn(BaseModel):
    severity: GapSeverity | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    detail: str | None = None
    suggested_action: str | None = None
    due_date: date | None = None
    status: GapStatus | None = None
    sort_order: int | None = None


class ApplicationSnapshotCreateIn(BaseModel):
    label: str = Field(default="", max_length=120)


class PreviewTocItemOut(BaseModel):
    title: str
    page_no: int


class PreviewPageOut(BaseModel):
    page_no: int
    section_type: str
    title: str
    lines: list[str] = Field(default_factory=list)


class ApplicationPreviewOut(BaseModel):
    project_id: str
    project_name: str
    page_count: int = 0
    toc: list[PreviewTocItemOut] = Field(default_factory=list)
    pages: list[PreviewPageOut] = Field(default_factory=list)
    completeness_percent: int | None = None
    open_gap_count: int = 0
