"""名册 Excel 解析：自动识别表头、可配置字段映射并保留未映射列。"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from app.services.xlsx_reader import SheetData, WorkbookData, column_letter

FIELD_LABELS = {
    "name": "姓名",
    "student_no": "学号",
    "gender": "性别",
    "note": "备注",
}

HEADER_ALIASES = {
    "name": {"姓名", "学生姓名", "学生名字", "名字"},
    "student_no": {"学号", "学生学号", "学籍号", "学生编号"},
    "gender": {"性别"},
    "note": {"备注", "说明", "备注信息"},
}

PAREN_RE = re.compile(r"[（(][^）)]*[）)]")


class RosterParseError(ValueError):
    """名册工作簿无法解析。"""


@dataclass
class RosterColumn:
    index: int
    letter: str
    label: str
    samples: list[str] = field(default_factory=list)


@dataclass
class ParsedRosterRow:
    row_no: int
    name: str
    student_no: str
    gender: str
    note: str
    extra: dict[str, str] = field(default_factory=dict)


@dataclass
class RosterParseResult:
    sheet: str
    sheets: list[str]
    header_row: int
    columns: list[RosterColumn]
    mapping: dict[str, int | None]
    rows: list[ParsedRosterRow]
    issues: list[str] = field(default_factory=list)


def normalize_student_no(raw: str) -> str:
    value = re.sub(r"\s+", "", raw or "")
    if re.fullmatch(r"\d+\.0+", value):
        value = value.split(".", 1)[0]
    return value


def normalize_gender(raw: str) -> str:
    value = re.sub(r"\s+", "", raw or "")
    if not value:
        return ""
    lowered = value.lower()
    if lowered in {"男", "male", "m", "boy", "1"}:
        return "男"
    if lowered in {"女", "female", "f", "girl", "2"}:
        return "女"
    return value[:8]


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").replace("\u3000", " ").strip())


def _normalize_header(raw: str) -> str:
    value = _clean_text(raw)
    value = PAREN_RE.sub("", value)
    value = value.strip(" :：*＊")
    return re.sub(r"\s+", "", value)


def _match_field(label: str) -> str | None:
    normalized = _normalize_header(label)
    if not normalized:
        return None
    for field_key, aliases in HEADER_ALIASES.items():
        if normalized in aliases:
            return field_key
    return None


def _mapping_from_row(sheet: SheetData, row_no: int) -> dict[str, int | None]:
    mapping: dict[str, int | None] = {key: None for key in FIELD_LABELS}
    for col, value in sorted(sheet.rows.get(row_no, {}).items()):
        field_key = _match_field(value)
        if field_key and mapping[field_key] is None:
            mapping[field_key] = col
    return mapping


def _detect_header(
    sheet: SheetData,
    explicit_row: int | None,
) -> tuple[int, dict[str, int | None], list[str]]:
    rows = sheet.iter_rows()
    if not rows:
        raise RosterParseError("工作表中没有可读取的内容")
    issues: list[str] = []
    if explicit_row is not None:
        if explicit_row < 1:
            raise RosterParseError("表头行号必须从 1 开始")
        if explicit_row not in sheet.rows:
            raise RosterParseError(f"第 {explicit_row} 行没有内容，无法作为表头")
        mapping = _mapping_from_row(sheet, explicit_row)
        if mapping["name"] is None:
            issues.append("未在该行识别到姓名列，请在字段映射中手动指定")
        return explicit_row, mapping, issues

    best_row = 0
    best_mapping: dict[str, int | None] = {key: None for key in FIELD_LABELS}
    best_score = -1
    for row_no in rows[:20]:
        mapping = _mapping_from_row(sheet, row_no)
        score = sum(1 for value in mapping.values() if value is not None)
        if mapping["name"] is not None:
            score += 2
        if score > best_score:
            best_score = score
            best_row = row_no
            best_mapping = mapping
        if mapping["name"] is not None and score >= 4:
            break
    if best_row == 0 or best_score <= 0:
        first_row = rows[0]
        return (
            first_row,
            {key: None for key in FIELD_LABELS},
            ["未自动识别到表头，请手动映射姓名、学号等字段"],
        )
    if best_mapping["name"] is None:
        issues.append("未自动识别到姓名列，请在字段映射中手动指定")
    return best_row, best_mapping, issues


def _coerce_column(value: Any) -> int | None:
    if value is None or value == "" or value == 0:
        return None
    try:
        index = int(value)
    except (TypeError, ValueError) as exc:
        raise RosterParseError(f"字段映射列号无效：{value}") from exc
    if index < 1:
        return None
    return index


def _choose_sheet(
    workbook: WorkbookData,
    sheet_name: str | None,
) -> SheetData:
    if not workbook.sheets:
        raise RosterParseError("工作簿中没有工作表")
    if sheet_name:
        target = sheet_name.strip()
        for sheet in workbook.sheets:
            if sheet.name == target:
                return sheet
        if target.isdigit():
            index = int(target) - 1
            if 0 <= index < len(workbook.sheets):
                return workbook.sheets[index]
        raise RosterParseError(f"未找到工作表：{sheet_name}")
    for sheet in workbook.sheets:
        if not sheet.rows:
            continue
        try:
            row_no, mapping, _ = _detect_header(sheet, None)
        except RosterParseError:
            continue
        if mapping["name"] is not None and row_no:
            return sheet
    for sheet in workbook.sheets:
        if sheet.rows:
            return sheet
    raise RosterParseError("工作簿中没有可读取的数据")


def parse_roster_workbook(
    workbook: WorkbookData,
    *,
    sheet_name: str | None = None,
    header_row: int | None = None,
    mapping: dict[str, Any] | None = None,
) -> RosterParseResult:
    sheet = _choose_sheet(workbook, sheet_name)
    detected_row, detected_mapping, issues = _detect_header(sheet, header_row)
    active_mapping = dict(detected_mapping)
    if mapping:
        for key in FIELD_LABELS:
            if key in mapping:
                active_mapping[key] = _coerce_column(mapping.get(key))
    if active_mapping.get("name") is None:
        issues.append("尚未指定姓名列，无法识别学生")

    column_candidates = [0, *sheet.rows.get(detected_row, {}).keys()]
    column_candidates.extend(
        value for value in active_mapping.values() if value is not None
    )
    max_col = max(column_candidates)
    if max_col <= 0:
        raise RosterParseError("表头行没有可用的列")

    header_values = sheet.rows.get(detected_row, {})
    columns: list[RosterColumn] = []
    for col in range(1, max_col + 1):
        label = _clean_text(header_values.get(col, "")) or f"第{col}列"
        samples: list[str] = []
        for row_no in sheet.iter_rows():
            if row_no <= detected_row:
                continue
            sample = _clean_text(sheet.value(row_no, col))
            if sample:
                samples.append(sample[:24])
                if len(samples) >= 3:
                    break
        columns.append(
            RosterColumn(
                index=col,
                letter=column_letter(col),
                label=label,
                samples=samples,
            )
        )

    used_columns = {value for value in active_mapping.values() if value is not None}
    extra_columns = [
        (col, header_values.get(col, "").strip() or f"第{col}列")
        for col in sorted(header_values)
        if col not in used_columns and _clean_text(header_values.get(col, ""))
    ]

    rows: list[ParsedRosterRow] = []
    for row_no in sheet.iter_rows():
        if row_no <= detected_row:
            continue
        raw_row = sheet.rows.get(row_no, {})
        name_col = active_mapping.get("name")
        no_col = active_mapping.get("student_no")
        gender_col = active_mapping.get("gender")
        note_col = active_mapping.get("note")
        name = _clean_text(sheet.value(row_no, name_col)) if name_col else ""
        student_no = normalize_student_no(sheet.value(row_no, no_col)) if no_col else ""
        gender = normalize_gender(sheet.value(row_no, gender_col)) if gender_col else ""
        note = _clean_text(sheet.value(row_no, note_col)) if note_col else ""
        mapped_values = [name, student_no, gender, note]
        if not any(mapped_values):
            continue
        extra: dict[str, str] = {}
        for col, label in extra_columns:
            value = _clean_text(str(raw_row.get(col, "")))
            if value:
                extra[label] = value
        rows.append(
            ParsedRosterRow(
                row_no=row_no,
                name=name,
                student_no=student_no,
                gender=gender,
                note=note,
                extra=extra,
            )
        )

    return RosterParseResult(
        sheet=sheet.name,
        sheets=[item.name for item in workbook.sheets],
        header_row=detected_row,
        columns=columns,
        mapping=active_mapping,
        rows=rows,
        issues=issues,
    )


def roster_template_bytes() -> bytes:
    from app.services.xlsx_writer import build_xlsx

    return build_xlsx(
        [
            (
                "名册模板",
                [
                    ["学号", "姓名", "性别", "备注", "家长电话"],
                ],
            ),
            (
                "填写说明",
                [
                    ["填写说明"],
                    ["1. 请保留第一行表头，从第二行开始填写学生信息。"],
                    ["2. 姓名必填；学号、性别、备注、家长电话选填。"],
                    ["3. 性别可填写“男”或“女”。"],
                    ["4. 家长电话等额外列会在导入预览中保留为补充信息。"],
                ],
            ),
        ]
    )
