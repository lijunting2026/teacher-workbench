"""课表 Excel 解析：把学校课表与教师课表转换为统一课程槽结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from app.services.xlsx_reader import SheetData, WorkbookData, column_letter

WEEKDAY_MAP = {
    "星期一": 1,
    "周一": 1,
    "星期二": 2,
    "周二": 2,
    "星期三": 3,
    "周三": 3,
    "星期四": 4,
    "周四": 4,
    "星期五": 5,
    "周五": 5,
    "星期六": 6,
    "周六": 6,
    "星期日": 7,
    "星期天": 7,
    "周日": 7,
    "周天": 7,
}
TIME_RANGE_RE = re.compile(
    r"(?P<start>\d{1,2}:\d{2})\s*[-—–~～至]\s*(?P<end>\d{1,2}:\d{2})"
)
CLASS_RE = re.compile(r"^(.*?)[（(]?(\d+)[)）]?班$")
WEEK_PATTERN_RE = re.compile(r"^(.*?)\s*[（(]?\s*(单双周|单周|双周)\s*[）)]?$")

MORNING_TEST_TIME = ("07:10", "07:50")
EVENING_STUDY_TIME = ("19:00", "20:30")


@dataclass(frozen=True)
class ClassInfo:
    name: str
    grade_name: str
    class_no: int


@dataclass
class ParseIssue:
    sheet: str
    cell: str
    reason: str
    raw_text: str = ""
    severity: str = "error"


@dataclass
class ParsedSlot:
    class_name: str
    grade_name: str
    class_no: int
    weekday: int
    period_type: str
    period_no: int | None
    display_order: int
    start_time: str
    end_time: str
    subject_name: str
    room: str | None
    week_pattern: str
    source_sheet: str
    source_cell: str
    raw_text: str
    teacher_name: str | None = None


@dataclass
class ParsedClassSummary:
    name: str
    grade_name: str
    class_no: int
    slot_count: int


@dataclass
class GradeParseResult:
    slots: list[ParsedSlot] = field(default_factory=list)
    issues: list[ParseIssue] = field(default_factory=list)
    classes: list[ParsedClassSummary] = field(default_factory=list)


@dataclass
class TeacherBlock:
    index: int
    name: str
    slots: list[ParsedSlot] = field(default_factory=list)
    issues: list[ParseIssue] = field(default_factory=list)


@dataclass
class TeacherParseResult:
    blocks: list[TeacherBlock] = field(default_factory=list)


def normalize_class_name(raw: str) -> ClassInfo | None:
    compact = re.sub(r"\s+", "", raw)
    match = CLASS_RE.fullmatch(compact)
    if not match:
        return None
    grade_name = match.group(1).strip()
    if not grade_name:
        return None
    class_no = int(match.group(2))
    return ClassInfo(
        name=f"{grade_name}{class_no}班",
        grade_name=grade_name,
        class_no=class_no,
    )


def _class_from_sheet(sheet: SheetData) -> ClassInfo | None:
    for candidate in (sheet.name, sheet.value(1, 1)):
        if not candidate:
            continue
        match = re.search(r"[^\s]+?班", candidate)
        if not match:
            continue
        info = normalize_class_name(match.group(0))
        if info:
            return info
    return None


def _parse_weekday(text: str) -> int | None:
    compact = re.sub(r"\s+", "", text)
    for name, weekday in WEEKDAY_MAP.items():
        if name == compact:
            return weekday
    return None


def _parse_period_label(text: str) -> tuple[str, int | None] | None:
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return None
    if any(keyword in compact for keyword in ("午休", "休息", "午餐")):
        return None
    if "早测" in compact or "早读" in compact:
        return ("morning_test", None)
    if "晚修" in compact or "晚自习" in compact:
        return ("evening_study", None)
    match = re.search(r"第?(\d+)节?", compact)
    if not match:
        return None
    period_no = int(match.group(1))
    if period_no < 1 or period_no > 20:
        return None
    return ("regular", period_no)


def _normalize_time(raw: str) -> str | None:
    parts = raw.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError:
        return None
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def _extract_week_pattern(subject: str) -> tuple[str, str]:
    text = subject.strip()
    match = WEEK_PATTERN_RE.match(text)
    if not match:
        return text, "all"
    base = match.group(1).strip() or text
    suffix = match.group(2)
    if suffix == "单周":
        return base, "odd"
    if suffix == "双周":
        return base, "even"
    return base, "all"


def _split_cell_entries(
    text: str,
    *,
    with_class: bool,
) -> tuple[list[dict[str, object]], list[str]]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized.split("\n") if line.strip()]
    entries: list[dict[str, object]] = []
    errors: list[str] = []
    buffer: list[str] = []

    for line in lines:
        time_match = TIME_RANGE_RE.fullmatch(line)
        if not time_match:
            buffer.append(line)
            continue
        start_time = _normalize_time(time_match.group("start"))
        end_time = _normalize_time(time_match.group("end"))
        if not start_time or not end_time or start_time >= end_time:
            errors.append(f"时间格式不正确：{line}")
            buffer = []
            continue
        if not buffer:
            errors.append("缺少学科信息")
            continue
        if with_class:
            if len(buffer) < 2:
                errors.append(f"缺少班级信息：{buffer[0]}")
                buffer = []
                continue
            subject_raw = buffer[0]
            class_raw = buffer[1]
            room = " / ".join(buffer[2:]) if len(buffer) > 2 else None
            class_info = normalize_class_name(class_raw)
            if class_info is None:
                errors.append(f"无法识别班级：{class_raw}")
                buffer = []
                continue
            subject_name, week_pattern = _extract_week_pattern(subject_raw)
            if not subject_name:
                errors.append("缺少学科名称")
                buffer = []
                continue
            entries.append(
                {
                    "subject_name": subject_name,
                    "week_pattern": week_pattern,
                    "class_info": class_info,
                    "room": room,
                    "start_time": start_time,
                    "end_time": end_time,
                }
            )
        else:
            subject_raw = buffer[0]
            room = " / ".join(buffer[1:]) if len(buffer) > 1 else None
            subject_name, week_pattern = _extract_week_pattern(subject_raw)
            if not subject_name:
                errors.append("缺少学科名称")
                buffer = []
                continue
            entries.append(
                {
                    "subject_name": subject_name,
                    "week_pattern": week_pattern,
                    "room": room,
                    "start_time": start_time,
                    "end_time": end_time,
                }
            )
        buffer = []

    if buffer:
        errors.append(f"无法识别时间：{' / '.join(buffer)}")
    return entries, errors


def _weekday_columns(sheet: SheetData, row_no: int) -> dict[int, int]:
    result: dict[int, int] = {}
    row = sheet.rows.get(row_no, {})
    for col, value in row.items():
        weekday = _parse_weekday(value)
        if weekday:
            result[col] = weekday
    return result


def _find_weekday_header(sheet: SheetData) -> tuple[int, dict[int, int]] | None:
    for row_no in sheet.iter_rows()[:30]:
        columns = _weekday_columns(sheet, row_no)
        if columns:
            return row_no, columns
    return None


def _cell_ref(row_no: int, col: int) -> str:
    return f"{column_letter(col)}{row_no}"


def _special_default_time(period_type: str) -> tuple[str, str]:
    if period_type == "morning_test":
        return MORNING_TEST_TIME
    return EVENING_STUDY_TIME


def parse_grade_workbook(workbook: WorkbookData) -> GradeParseResult:
    result = GradeParseResult()
    for sheet in workbook.sheets:
        class_info = _class_from_sheet(sheet)
        if class_info is None:
            result.issues.append(
                ParseIssue(
                    sheet=sheet.name,
                    cell="A1",
                    reason="无法从工作表名称或标题识别班级",
                    raw_text=sheet.value(1, 1),
                )
            )
            continue
        header = _find_weekday_header(sheet)
        if header is None:
            result.issues.append(
                ParseIssue(
                    sheet=sheet.name,
                    cell="A1",
                    reason="未找到星期表头",
                )
            )
            continue
        header_row, weekday_cols = header
        sheet_slot_count = 0
        for row_no in sheet.iter_rows():
            if row_no <= header_row:
                continue
            label = sheet.value(row_no, 1)
            period_info = _parse_period_label(label)
            if period_info is None:
                continue
            period_type, period_no = period_info
            for col, weekday in weekday_cols.items():
                raw = sheet.value(row_no, col).strip()
                if not raw:
                    continue
                cell_ref = _cell_ref(row_no, col)
                if period_type in {"morning_test", "evening_study"} and not TIME_RANGE_RE.search(raw):
                    default_start, default_end = _special_default_time(period_type)
                    subject_name, week_pattern = _extract_week_pattern(raw)
                    entries: list[dict[str, object]] = [
                        {
                            "subject_name": subject_name,
                            "week_pattern": week_pattern,
                            "room": None,
                            "start_time": default_start,
                            "end_time": default_end,
                        }
                    ]
                    errors: list[str] = []
                else:
                    entries, errors = _split_cell_entries(raw, with_class=False)
                for error in errors:
                    result.issues.append(
                        ParseIssue(
                            sheet=sheet.name,
                            cell=cell_ref,
                            reason=error,
                            raw_text=raw,
                        )
                    )
                for index, entry in enumerate(entries):
                    subject = str(entry["subject_name"])
                    if period_type == "morning_test" and subject == "早测":
                        subject = "早测"
                    elif period_type == "evening_study" and subject == "晚修":
                        subject = "晚修"
                    result.slots.append(
                        ParsedSlot(
                            class_name=class_info.name,
                            grade_name=class_info.grade_name,
                            class_no=class_info.class_no,
                            weekday=weekday,
                            period_type=period_type,
                            period_no=period_no,
                            display_order=index,
                            start_time=str(entry["start_time"]),
                            end_time=str(entry["end_time"]),
                            subject_name=subject,
                            room=entry["room"] if isinstance(entry["room"], str) else None,
                            week_pattern=str(entry["week_pattern"]),
                            source_sheet=sheet.name,
                            source_cell=cell_ref,
                            raw_text=raw,
                        )
                    )
                    sheet_slot_count += 1
        result.classes.append(
            ParsedClassSummary(
                name=class_info.name,
                grade_name=class_info.grade_name,
                class_no=class_info.class_no,
                slot_count=sheet_slot_count,
            )
        )
    return result


def _extract_teacher_name(title: str, fallback_index: int) -> str:
    if "教师课表" in title:
        name = title.split("教师课表", 1)[1].strip()
        if name:
            return name
    return f"未命名教师{fallback_index + 1}"


def _teacher_conflicts(block: TeacherBlock) -> None:
    grouped: dict[tuple[int, str, int | None, str], list[ParsedSlot]] = {}
    for slot in block.slots:
        key = (slot.weekday, slot.period_type, slot.period_no, slot.week_pattern)
        grouped.setdefault(key, []).append(slot)
    for slots in grouped.values():
        if len(slots) < 2:
            continue
        variants = {(slot.class_name, slot.subject_name) for slot in slots}
        if len(variants) < 2:
            continue
        cells = "、".join(sorted({slot.source_cell for slot in slots}))
        block.issues.append(
            ParseIssue(
                sheet=slots[0].source_sheet,
                cell=cells,
                reason="同一教师同一节次出现多个班级或学科，请核对原表",
                raw_text=" | ".join(slot.raw_text for slot in slots),
                severity="warning",
            )
        )


def parse_teacher_workbook(workbook: WorkbookData) -> TeacherParseResult:
    blocks: list[TeacherBlock] = []
    for sheet in workbook.sheets:
        current: TeacherBlock | None = None
        weekday_cols: dict[int, int] = {}
        for row_no in sheet.iter_rows():
            row = sheet.rows.get(row_no, {})
            first = str(row.get(1, "")).strip()
            if "教师课表" in first:
                current = TeacherBlock(
                    index=len(blocks),
                    name=_extract_teacher_name(first, len(blocks)),
                )
                blocks.append(current)
                weekday_cols = {}
                continue
            header = _weekday_columns(sheet, row_no)
            if header:
                if current is None:
                    current = TeacherBlock(
                        index=len(blocks),
                        name=_extract_teacher_name("", len(blocks)),
                    )
                    blocks.append(current)
                weekday_cols = header
                continue
            if current is None or not weekday_cols:
                continue
            label = sheet.value(row_no, 1)
            period_info = _parse_period_label(label)
            if period_info is None:
                continue
            period_type, period_no = period_info
            for col, weekday in weekday_cols.items():
                raw = row.get(col, "").strip()
                if not raw:
                    continue
                cell_ref = _cell_ref(row_no, col)
                entries, errors = _split_cell_entries(raw, with_class=True)
                for error in errors:
                    current.issues.append(
                        ParseIssue(
                            sheet=sheet.name,
                            cell=cell_ref,
                            reason=error,
                            raw_text=raw,
                        )
                    )
                for index, entry in enumerate(entries):
                    class_info = entry["class_info"]
                    if not isinstance(class_info, ClassInfo):
                        current.issues.append(
                            ParseIssue(
                                sheet=sheet.name,
                                cell=cell_ref,
                                reason="早测/晚修行缺少班级信息",
                                raw_text=raw,
                            )
                        )
                        continue
                    current.slots.append(
                        ParsedSlot(
                            class_name=class_info.name,
                            grade_name=class_info.grade_name,
                            class_no=class_info.class_no,
                            weekday=weekday,
                            period_type=period_type,
                            period_no=period_no,
                            display_order=index,
                            start_time=str(entry["start_time"]),
                            end_time=str(entry["end_time"]),
                            subject_name=str(entry["subject_name"]),
                            room=entry["room"] if isinstance(entry["room"], str) else None,
                            week_pattern=str(entry["week_pattern"]),
                            source_sheet=sheet.name,
                            source_cell=cell_ref,
                            raw_text=raw,
                            teacher_name=current.name,
                        )
                    )
    for block in blocks:
        _teacher_conflicts(block)
    return TeacherParseResult(blocks=blocks)
