"""教学底座接口数据结构：教材册、节点、课标、外部链接、导入与课时作战室。"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class TextbookVolumeOut(BaseModel):
    id: str
    subject_name: str
    edition: str = ""
    grade_name: str = ""
    name: str
    code: str = ""
    sort_order: int = 0
    note: str = ""
    created_at: datetime
    updated_at: datetime


class TextbookVolumeCreateIn(BaseModel):
    subject_name: str = Field(min_length=1, max_length=80)
    edition: str = Field(default="", max_length=80)
    grade_name: str = Field(default="", max_length=40)
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(default="", max_length=80)
    sort_order: int = 0
    note: str = ""


class TextbookVolumeUpdateIn(BaseModel):
    subject_name: str | None = Field(default=None, min_length=1, max_length=80)
    edition: str | None = Field(default=None, max_length=80)
    grade_name: str | None = Field(default=None, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    code: str | None = Field(default=None, max_length=80)
    sort_order: int | None = None
    note: str | None = None


class TextbookNodeOut(BaseModel):
    id: str
    volume_id: str
    parent_id: str | None = None
    node_type: str
    code: str = ""
    title: str
    keywords: str = ""
    standard_code: str = ""
    sort_order: int = 0
    note: str = ""
    created_at: datetime
    updated_at: datetime


class TextbookNodeCreateIn(BaseModel):
    volume_id: str = Field(min_length=1, max_length=36)
    parent_id: str | None = Field(default=None, max_length=36)
    node_type: str = Field(default="section", max_length=16)
    code: str = Field(default="", max_length=80)
    title: str = Field(min_length=1, max_length=160)
    keywords: str = Field(default="", max_length=300)
    standard_code: str = Field(default="", max_length=80)
    sort_order: int = 0
    note: str = ""


class TextbookNodeUpdateIn(BaseModel):
    parent_id: str | None = Field(default=None, max_length=36)
    node_type: str | None = Field(default=None, max_length=16)
    code: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    keywords: str | None = Field(default=None, max_length=300)
    standard_code: str | None = Field(default=None, max_length=80)
    sort_order: int | None = None
    note: str | None = None


class CurriculumStandardNodeOut(BaseModel):
    id: str
    subject_name: str
    edition: str = ""
    code: str = ""
    title: str
    content: str = ""
    parent_id: str | None = None
    level: str = ""
    sort_order: int = 0
    note: str = ""
    created_at: datetime
    updated_at: datetime


class CurriculumStandardCreateIn(BaseModel):
    subject_name: str = Field(min_length=1, max_length=80)
    edition: str = Field(default="", max_length=80)
    code: str = Field(default="", max_length=80)
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    parent_id: str | None = Field(default=None, max_length=36)
    level: str = Field(default="", max_length=40)
    sort_order: int = 0
    note: str = ""


class CurriculumStandardUpdateIn(BaseModel):
    subject_name: str | None = Field(default=None, min_length=1, max_length=80)
    edition: str | None = Field(default=None, max_length=80)
    code: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: str | None = None
    parent_id: str | None = Field(default=None, max_length=36)
    level: str | None = Field(default=None, max_length=40)
    sort_order: int | None = None
    note: str | None = None


class ExternalResourceLinkOut(BaseModel):
    id: str
    subject_name: str
    provider: str
    title: str
    url: str
    scope: str
    volume_id: str | None = None
    node_id: str | None = None
    keywords: str = ""
    offline_hint: str = ""
    enabled: bool = True
    sort_order: int = 0
    last_checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExternalResourceLinkCreateIn(BaseModel):
    subject_name: str = Field(min_length=1, max_length=80)
    provider: str = Field(default="custom", max_length=32)
    title: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=1, max_length=500)
    scope: str = Field(default="global", max_length=16)
    volume_id: str | None = Field(default=None, max_length=36)
    node_id: str | None = Field(default=None, max_length=36)
    keywords: str = Field(default="", max_length=300)
    offline_hint: str = Field(default="", max_length=300)
    enabled: bool = True
    sort_order: int = 0


class ExternalResourceLinkUpdateIn(BaseModel):
    subject_name: str | None = Field(default=None, min_length=1, max_length=80)
    provider: str | None = Field(default=None, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    url: str | None = Field(default=None, min_length=1, max_length=500)
    scope: str | None = Field(default=None, max_length=16)
    volume_id: str | None = Field(default=None, max_length=36)
    node_id: str | None = Field(default=None, max_length=36)
    keywords: str | None = Field(default=None, max_length=300)
    offline_hint: str | None = Field(default=None, max_length=300)
    enabled: bool | None = None
    sort_order: int | None = None


class CurriculumSubjectOut(BaseModel):
    subject_name: str
    volume_count: int = 0
    node_count: int = 0
    standard_count: int = 0
    link_count: int = 0


class CurriculumMetaOut(BaseModel):
    subjects: list[CurriculumSubjectOut] = Field(default_factory=list)
    total_volumes: int = 0
    total_nodes: int = 0
    total_standards: int = 0
    total_links: int = 0


class ImportNodeIn(BaseModel):
    code: str = Field(default="", max_length=80)
    title: str = Field(min_length=1, max_length=160)
    node_type: str = Field(default="section", max_length=16)
    keywords: str = Field(default="", max_length=300)
    standard_code: str = Field(default="", max_length=80)
    sort_order: int = 0
    note: str = ""
    parent_code: str | None = Field(default=None, max_length=80)
    children: list["ImportNodeIn"] = Field(default_factory=list)


ImportNodeIn.model_rebuild()


class ImportVolumeIn(BaseModel):
    subject_name: str | None = Field(default=None, max_length=80)
    edition: str | None = Field(default=None, max_length=80)
    code: str = Field(default="", max_length=80)
    name: str = Field(min_length=1, max_length=160)
    grade_name: str = Field(default="", max_length=40)
    sort_order: int = 0
    note: str = ""
    nodes: list[ImportNodeIn] = Field(default_factory=list)


class ImportStandardIn(BaseModel):
    subject_name: str | None = Field(default=None, max_length=80)
    edition: str | None = Field(default=None, max_length=80)
    code: str = Field(default="", max_length=80)
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    level: str = Field(default="", max_length=40)
    parent_code: str | None = Field(default=None, max_length=80)
    sort_order: int = 0
    note: str = ""


class ImportLinkIn(BaseModel):
    subject_name: str | None = Field(default=None, max_length=80)
    provider: str = Field(default="custom", max_length=32)
    title: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=1, max_length=500)
    scope: str = Field(default="global", max_length=16)
    volume_code: str | None = Field(default=None, max_length=80)
    volume_name: str | None = Field(default=None, max_length=160)
    node_code: str | None = Field(default=None, max_length=80)
    keywords: str = Field(default="", max_length=300)
    offline_hint: str = Field(default="", max_length=300)
    enabled: bool = True
    sort_order: int = 0


class CurriculumImportIn(BaseModel):
    subject_name: str = Field(default="", max_length=80)
    edition: str = Field(default="", max_length=80)
    volumes: list[ImportVolumeIn] = Field(default_factory=list)
    standards: list[ImportStandardIn] = Field(default_factory=list)
    links: list[ImportLinkIn] = Field(default_factory=list)


class ImportCountOut(BaseModel):
    create: int = 0
    update: int = 0
    skip: int = 0


class ImportActionOut(BaseModel):
    kind: str
    action: str
    key: str
    title: str
    detail: str = ""


class CurriculumImportOut(BaseModel):
    committed: bool = False
    subject_names: list[str] = Field(default_factory=list)
    volumes: ImportCountOut = Field(default_factory=ImportCountOut)
    nodes: ImportCountOut = Field(default_factory=ImportCountOut)
    standards: ImportCountOut = Field(default_factory=ImportCountOut)
    links: ImportCountOut = Field(default_factory=ImportCountOut)
    samples: list[ImportActionOut] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    can_commit: bool = False


class LessonNodeBriefOut(BaseModel):
    id: str
    title: str
    node_type: str
    code: str = ""


class LessonRoomResourceOut(BaseModel):
    id: str
    title: str
    resource_type: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    external_url: str | None = None
    favorite: bool = False
    use_count: int = 0
    updated_at: datetime


class LessonRoomPlanOut(BaseModel):
    id: str
    title: str
    status: str
    lesson_date: date | None = None
    updated_at: datetime


class CurriculumLessonRoomOut(BaseModel):
    subject_name: str
    volume: TextbookVolumeOut | None = None
    node: TextbookNodeOut | None = None
    path: list[LessonNodeBriefOut] = Field(default_factory=list)
    standards: list[CurriculumStandardNodeOut] = Field(default_factory=list)
    standard_count: int = 0
    links: list[ExternalResourceLinkOut] = Field(default_factory=list)
    resources: list[LessonRoomResourceOut] = Field(default_factory=list)
    resource_count: int = 0
    subject_resource_count: int = 0
    lesson_plans: list[LessonRoomPlanOut] = Field(default_factory=list)
    lesson_plan_count: int = 0
    subject_lesson_plan_count: int = 0
    assignment_count: int = 0
    exam_count: int = 0
    search_keywords: list[str] = Field(default_factory=list)
