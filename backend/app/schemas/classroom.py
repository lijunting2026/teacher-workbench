"""班级工作台接口数据结构。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TimelineType = Literal[
    "score",
    "behavior",
    "communication",
    "activity",
    "assignment",
    "exam",
    "general",
]
ContactChannel = Literal["phone", "wechat", "interview", "home_visit", "other"]
ContactStatus = Literal["draft", "recorded"]


class ClassSummaryOut(BaseModel):
    id: str
    name: str
    grade_name: str
    class_no: int | None = None
    student_count: int = 0
    recycle_count: int = 0
    has_layout: bool = False


class ClassOverviewOut(BaseModel):
    classes: list[ClassSummaryOut]
    total_classes: int


class ClassCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    grade_name: str | None = Field(default=None, max_length=40)
    class_no: int | None = Field(default=None, ge=1, le=99)


class RosterColumnOut(BaseModel):
    index: int
    letter: str
    label: str
    samples: list[str] = Field(default_factory=list)


class RosterMappingOut(BaseModel):
    name: int | None = None
    student_no: int | None = None
    gender: int | None = None
    note: int | None = None


class RosterPreviewRowOut(BaseModel):
    row_no: int
    name: str
    student_no: str
    gender: str
    note: str
    extra: dict[str, str] = Field(default_factory=dict)
    status: str
    message: str
    existing_id: str | None = None
    existing_deleted: bool = False


class RosterSummaryOut(BaseModel):
    total_rows: int = 0
    new_count: int = 0
    duplicate_count: int = 0
    recycle_count: int = 0
    invalid_count: int = 0
    importable_count: int = 0


class RosterPreviewOut(BaseModel):
    class_id: str
    class_name: str
    filename: str
    file_hash: str
    sheet: str
    sheets: list[str]
    header_row: int
    columns: list[RosterColumnOut]
    mapping: RosterMappingOut
    rows: list[RosterPreviewRowOut]
    summary: RosterSummaryOut
    issues: list[str]


class RosterImportResultOut(BaseModel):
    class_id: str
    class_name: str
    filename: str
    message: str
    total_rows: int
    created_count: int
    restored_count: int
    skipped_count: int
    failed_count: int
    issues: list[str]


class StudentOut(BaseModel):
    id: str
    class_id: str
    student_no: str
    name: str
    gender: str
    note: str
    extra: dict[str, str] = Field(default_factory=dict)
    status: str
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    seat_label: str | None = None


class RosterListOut(BaseModel):
    class_id: str
    class_name: str
    students: list[StudentOut]
    active_count: int
    male_count: int
    female_count: int
    recycle_count: int


class RecycleListOut(BaseModel):
    class_id: str
    class_name: str
    students: list[StudentOut]
    count: int


class StudentUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    student_no: str | None = Field(default=None, max_length=40)
    gender: str | None = Field(default=None, max_length=8)
    note: str | None = None


class TimelineRecordOut(BaseModel):
    id: str
    student_id: str
    record_type: str
    occurred_on: date
    title: str
    content: str
    subject_name: str | None = None
    score: float | None = None
    source: str = "manual"
    editable: bool = True
    created_at: datetime


class StudentTimelineOut(BaseModel):
    student: StudentOut
    counts: dict[str, int] = Field(default_factory=dict)
    items: list[TimelineRecordOut]


class TimelineCreateIn(BaseModel):
    record_type: TimelineType = "general"
    occurred_on: date | None = None
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    subject_name: str | None = Field(default=None, max_length=80)
    score: float | None = None


class SeatStudentOut(BaseModel):
    id: str
    name: str
    student_no: str
    gender: str


class SeatCellOut(BaseModel):
    row: int
    col: int
    seat_no: int
    seat_label: str
    student: SeatStudentOut | None = None


class SeatLayoutOut(BaseModel):
    rows: int
    cols: int
    aisle_every: int
    podium_position: str
    show_student_no: bool
    show_seat_no: bool
    print_orientation: str
    print_margin_mm: int


class SeatChangeLogOut(BaseModel):
    id: str
    action: str
    note: str
    created_at: datetime


class SeatingOut(BaseModel):
    class_id: str
    class_name: str
    layout: SeatLayoutOut
    cells: list[SeatCellOut]
    student_count: int
    seat_count: int
    unseated_count: int
    updated_at: datetime
    logs: list[SeatChangeLogOut]


class SeatingLayoutUpdateIn(BaseModel):
    rows: int | None = Field(default=None, ge=1, le=15)
    cols: int | None = Field(default=None, ge=1, le=15)
    aisle_every: int | None = Field(default=None, ge=0, le=8)
    podium_position: Literal["front", "back", "left", "right"] | None = None
    show_student_no: bool | None = None
    show_seat_no: bool | None = None
    print_orientation: Literal["landscape", "portrait"] | None = None
    print_margin_mm: int | None = Field(default=None, ge=10, le=25)


class SeatMoveIn(BaseModel):
    source_row: int = Field(ge=1, le=15)
    source_col: int = Field(ge=1, le=15)
    target_row: int = Field(ge=1, le=15)
    target_col: int = Field(ge=1, le=15)


class FamilyContactOut(BaseModel):
    id: str
    class_id: str
    student_id: str
    student_name: str
    channel: str
    contact_date: date
    contact_person: str
    topic: str
    content: str
    draft: str
    follow_up: str
    status: str
    created_at: datetime
    updated_at: datetime


class FamilyContactListOut(BaseModel):
    class_id: str
    contacts: list[FamilyContactOut]
    count: int


class FamilyContactCreateIn(BaseModel):
    student_id: str
    channel: ContactChannel = "phone"
    contact_date: date | None = None
    contact_person: str = Field(default="", max_length=80)
    topic: str = Field(default="", max_length=160)
    content: str = ""
    draft: str = ""
    follow_up: str = ""
    status: ContactStatus = "recorded"


class FamilyContactUpdateIn(BaseModel):
    channel: ContactChannel | None = None
    contact_date: date | None = None
    contact_person: str | None = Field(default=None, max_length=80)
    topic: str | None = Field(default=None, max_length=160)
    content: str | None = None
    draft: str | None = None
    follow_up: str | None = None
    status: ContactStatus | None = None


class FamilyContactDraftIn(BaseModel):
    student_id: str
    channel: ContactChannel = "phone"
    topic: str = Field(default="", max_length=160)
    content: str = ""


class FamilyContactDraftOut(BaseModel):
    draft: str


class WeeklyReportSectionOut(BaseModel):
    key: str
    title: str
    summary: str
    items: list[str] = Field(default_factory=list)
    count: int = 0


class SavedWeeklyReportOut(BaseModel):
    id: str
    class_id: str
    class_name: str
    week_start: date
    week_end: date
    title: str
    content: str
    status: str
    updated_at: datetime


class WeeklyReportOut(BaseModel):
    class_id: str
    class_name: str
    week_start: date
    week_end: date
    week_number: int
    is_current_week: bool
    is_sufficient: bool
    message: str
    student_count: int
    sections: list[WeeklyReportSectionOut]
    default_title: str
    default_content: str
    saved: SavedWeeklyReportOut | None = None


class WeeklyReportSaveIn(BaseModel):
    class_id: str
    week_start: date
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    status: Literal["draft", "final"] = "draft"


class WeeklyReportSaveOut(BaseModel):
    id: str
    class_id: str
    class_name: str
    week_start: date
    week_end: date
    title: str
    content: str
    status: str
    updated_at: datetime
