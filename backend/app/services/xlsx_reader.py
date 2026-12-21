"""轻量 xlsx 只读解析：用标准库读取工作簿、共享字符串与单元格文本。"""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
CELL_REF_RE = re.compile(r"^([A-Z]+)(\d+)$")


class XlsxReadError(ValueError):
    """xlsx 文件无法读取或结构不完整。"""


@dataclass
class SheetData:
    name: str
    rows: dict[int, dict[int, str]] = field(default_factory=dict)
    merges: list[str] = field(default_factory=list)

    def value(self, row: int, col: int, default: str = "") -> str:
        return self.rows.get(row, {}).get(col, default)

    def iter_rows(self) -> list[int]:
        return sorted(self.rows)


@dataclass
class WorkbookData:
    sheets: list[SheetData] = field(default_factory=list)

    def find_sheet(self, keyword: str) -> SheetData | None:
        for sheet in self.sheets:
            if keyword in sheet.name:
                return sheet
        return None


def column_index(ref: str) -> int:
    match = CELL_REF_RE.match(ref.upper())
    if not match:
        raise XlsxReadError(f"无法识别单元格坐标：{ref}")
    letters = match.group(1)
    index = 0
    for letter in letters:
        index = index * 26 + (ord(letter) - ord("A") + 1)
    return index


def column_letter(col: int) -> str:
    if col < 1:
        raise ValueError("列号必须从 1 开始")
    letters = ""
    value = col
    while value:
        value, remainder = divmod(value - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def _read_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    try:
        raw = archive.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = ET.fromstring(raw)
    values: list[str] = []
    for item in root.findall("m:si", NS):
        values.append("".join(node.text or "" for node in item.findall(".//m:t", NS)))
    return values


def _read_sheet_entries(archive: zipfile.ZipFile) -> list[tuple[str, str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    rel_map = {
        rel.attrib["Id"]: rel.attrib["Target"]
        for rel in rels.findall("rel:Relationship", NS)
    }
    entries: list[tuple[str, str]] = []
    for sheet in workbook.findall("m:sheets/m:sheet", NS):
        name = sheet.attrib.get("name", "")
        rid = sheet.attrib.get(f"{{{NS['r']}}}id", "")
        target = rel_map.get(rid)
        if not target:
            continue
        if target.startswith("/"):
            path = target.lstrip("/")
        else:
            path = posixpath.normpath(posixpath.join("xl", target))
        entries.append((name, path))
    return entries


def _cell_text(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.attrib.get("t", "")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//m:t", NS))
    value = cell.find("m:v", NS)
    if value is None or value.text is None:
        inline = cell.find("m:is", NS)
        if inline is not None:
            return "".join(node.text or "" for node in inline.findall(".//m:t", NS))
        return ""
    if cell_type == "s":
        try:
            return shared_strings[int(value.text)]
        except (ValueError, IndexError):
            return ""
    return value.text


def _read_sheet(archive: zipfile.ZipFile, path: str, name: str, shared: list[str]) -> SheetData:
    root = ET.fromstring(archive.read(path))
    sheet = SheetData(name=name)
    sheet.merges = [
        node.attrib.get("ref", "")
        for node in root.findall("m:mergeCells/m:mergeCell", NS)
        if node.attrib.get("ref")
    ]
    fallback_row = 0
    for row in root.findall("m:sheetData/m:row", NS):
        row_attr = row.attrib.get("r")
        row_no = int(row_attr) if row_attr and row_attr.isdigit() else fallback_row + 1
        fallback_row = row_no
        values: dict[int, str] = {}
        fallback_col = 0
        for cell in row.findall("m:c", NS):
            ref = cell.attrib.get("r", "")
            if ref:
                col = column_index(ref)
            else:
                col = fallback_col + 1
            fallback_col = col
            text = _cell_text(cell, shared)
            if text != "":
                values[col] = text
        if values:
            sheet.rows[row_no] = values
    return sheet


def read_xlsx(data: bytes) -> WorkbookData:
    """读取 xlsx 字节内容。只读取单元格文本，不计算公式。"""
    if not data:
        raise XlsxReadError("文件为空")
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            shared = _read_shared_strings(archive)
            entries = _read_sheet_entries(archive)
            if not entries:
                raise XlsxReadError("未找到工作表")
            sheets = [
                _read_sheet(archive, path, name, shared)
                for name, path in entries
            ]
            return WorkbookData(sheets=sheets)
    except XlsxReadError:
        raise
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        raise XlsxReadError("文件不是有效的 .xlsx 工作簿") from exc
