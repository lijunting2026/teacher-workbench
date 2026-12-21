"""课表接口数据结构。"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class SemesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    start_date: date
    end_date: date
    is_active: bool


class SemesterCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    start_date: date
    end_date: date
    is_active: bool = True


class SemesterUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    start_date: date | None = None
    end_date: date | None = None


class SchoolClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    grade_name: str
    class_no: int | None = None


class TimetableMetaOut(BaseModel):
    semesters: list[SemesterOut]
    active_semester: SemesterOut | None = None
    classes: list[SchoolClassOut]
    grades: list[str]
    my_teacher_name: str
    has_data: bool


class TimetablePeriodOut(BaseModel):
    key: str
    label: str
    period_type: str
    period_no: int | None = None
    start_time: str | None = None
    end_time: str | None = None


class TimetableSlotOut(BaseModel):
    id: str
    class_id: str
    class_name: str
    grade_name: str
    weekday: int
    period_type: str
    period_no: int | None = None
    period_key: str
    display_order: int
    start_time: str
    end_time: str
    subject_name: str
    teacher_name: str | None = None
    room: str | None = None
    week_pattern: str = "all"
    note: str | None = None
    is_mine: bool = False
    is_adjusted: bool = False
    adjustment_id: str | None = None
    adjustment_type: str | None = None
    adjustment_label: str | None = None


class TimetableWeekSummaryOut(BaseModel):
    my_regular_count: int = 0
    my_morning_test_count: int = 0
    my_evening_study_count: int = 0
    total_slots: int = 0
    class_count: int = 0


class TimetableWeekOut(BaseModel):
    scope: str
    target_id: str | None = None
    target_name: str
    semester: SemesterOut
    week_start: date
    week_end: date
    week_number: int
    in_semester: bool
    is_current_week: bool
    today_weekday: int | None = None
    periods: list[TimetablePeriodOut]
    classes: list[SchoolClassOut]
    slots: list[TimetableSlotOut]
    summary: TimetableWeekSummaryOut


class ParseIssueOut(BaseModel):
    sheet: str
    cell: str
    reason: str
    raw_text: str = ""
    severity: str = "error"


class TeacherOptionOut(BaseModel):
    index: int
    name: str
    slot_count: int
    issue_count: int


class ImportedClassOut(BaseModel):
    name: str
    grade_name: str
    class_no: int
    slot_count: int


class ImportedSlotOut(BaseModel):
    class_name: str
    grade_name: str
    class_no: int
    weekday: int
    period_type: str
    period_no: int | None = None
    display_order: int
    start_time: str
    end_time: str
    subject_name: str
    teacher_name: str | None = None
    room: str | None = None
    week_pattern: str = "all"
    source_sheet: str
    source_cell: str
    raw_text: str


class ImportSummaryOut(BaseModel):
    slot_count: int = 0
    regular_count: int = 0
    morning_test_count: int = 0
    evening_study_count: int = 0
    class_count: int = 0
    issue_count: int = 0
    error_count: int = 0
    warning_count: int = 0


class TimetableImportPreviewOut(BaseModel):
    kind: str
    filename: str
    file_hash: str
    teachers: list[TeacherOptionOut] = Field(default_factory=list)
    selected_teacher: str | None = None
    selected_teacher_block: int | None = None
    classes: list[ImportedClassOut] = Field(default_factory=list)
    slots: list[ImportedSlotOut] = Field(default_factory=list)
    issues: list[ParseIssueOut] = Field(default_factory=list)
    summary: ImportSummaryOut


class TimetableImportCommitOut(BaseModel):
    batch_id: str
    kind: str
    filename: str
    message: str
    semester: SemesterOut
    total_count: int
    success_count: int
    created_count: int
    updated_count: int
    skipped_count: int
    failed_count: int
    warning_count: int
    placeholders_added: int
    issues: list[ParseIssueOut]
    created_at: datetime


class TimetableTodayOut(BaseModel):
    date: date
    weekday: int
    message: str
    semester: SemesterOut | None = None
    current_slot: TimetableSlotOut | None = None
    next_slot: TimetableSlotOut | None = None
    today_slots: list[TimetableSlotOut] = Field(default_factory=list)
