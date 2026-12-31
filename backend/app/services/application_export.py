"""S7 申报材料包导出：统一分页器 + 目录页码一致的 DOCX / PDF / 预览。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape as html_escape
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any
from xml.sax.saxutils import escape as xml_escape
import zipfile

from app.core.time import utc_to_local

PAGE_LINE_CAPACITY = 28
TOC_ENTRIES_PER_PAGE = 20
FOOTER_LINE = ("muted", "", "")

# 每种块的折行宽度（半角单位，1 个中文字符 = 2 单位）与占用的版面行数
BLOCK_UNITS: dict[str, int] = {
    "cover-title": 32,
    "cover-sub": 56,
    "cover-meta": 72,
    "toc-title": 60,
    "toc-item": 72,
    "h1": 60,
    "h2": 66,
    "p": 72,
    "li": 70,
    "muted": 72,
}


@dataclass
class Block:
    kind: str
    text: str
    extra: str = ""
    weight: int = 1


@dataclass
class ExportPage:
    page_no: int
    section_type: str
    title: str
    blocks: list[Block] = field(default_factory=list)

    def plain_lines(self) -> list[str]:
        result: list[str] = []
        for block in self.blocks:
            if block.kind == "toc-item":
                result.append(f"{block.text} …… {block.extra}")
            elif block.text:
                result.append(block.text)
        return result


def _date_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return utc_to_local(value).strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    return text[:10] if len(text) >= 10 and text[4:5] == "-" else text


def _char_width(char: str) -> int:
    return 2 if ord(char) > 127 else 1


def _wrap_units(text: str, max_units: int) -> list[str]:
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    width = 0
    for char in text:
        char_width = _char_width(char)
        if current and width + char_width > max_units:
            lines.append(current)
            current = char
            width = char_width
        else:
            current += char
            width += char_width
    if current:
        lines.append(current)
    return lines


def _line_weight(kind: str) -> int:
    if kind == "cover-title":
        return 2
    if kind == "cover-sub":
        return 2
    return 1


def _blocks_to_lines(blocks: list[Block], capacity: int) -> list[list[Block]]:
    """把块折行后装进固定容量的页面，返回每页的行块列表。"""

    lines: list[Block] = []
    for block in blocks:
        units = BLOCK_UNITS.get(block.kind, 72)
        for piece in _wrap_units(block.text, units):
            lines.append(Block(kind=block.kind, text=piece, extra=block.extra, weight=_line_weight(block.kind)))
        if block.kind in {"h1", "h2", "toc-title"}:
            lines.append(Block(kind="spacer", text="", weight=1))
        if block.kind == "cover-title":
            lines.append(Block(kind="spacer", text="", weight=1))

    pages: list[list[Block]] = []
    current: list[Block] = []
    used = 0
    for line in lines:
        weight = max(1, line.weight)
        if used + weight > capacity and current:
            pages.append(current)
            current = []
            used = 0
        current.append(line)
        used += weight
    if current:
        pages.append(current)
    return pages or [[]]


def _split_lines(content: str) -> list[str]:
    return (content or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _section_blocks(section: dict[str, Any], detail: dict[str, Any]) -> list[Block]:
    section_type = section.get("section_type", "custom")
    content = str(section.get("content") or "")
    blocks: list[Block] = []
    if section_type == "profile":
        blocks.append(Block("h1", section.get("title") or "个人简介"))
        blocks.extend(_content_blocks(content))
    elif section_type == "summary":
        blocks.append(Block("h1", section.get("title") or "工作总结"))
        blocks.extend(_content_blocks(content))
    elif section_type == "custom":
        blocks.append(Block("h1", section.get("title") or "自定义板块"))
        blocks.extend(_content_blocks(content))
    else:
        blocks.append(Block("h1", section.get("title") or ""))
        blocks.extend(_content_blocks(content))
    return blocks


def _content_blocks(content: str) -> list[Block]:
    raw_lines = _split_lines(content)
    blocks: list[Block] = []
    for raw in raw_lines:
        stripped = raw.strip()
        if not stripped:
            blocks.append(Block("spacer", " "))
            continue
        if stripped.startswith("- ") or stripped.startswith("• "):
            blocks.append(Block("li", f"· {stripped[2:].strip()}"))
        else:
            blocks.append(Block("p", stripped))
    if not blocks:
        blocks.append(Block("muted", "（本节暂无内容）"))
    return blocks


def _cover_blocks(detail: dict[str, Any]) -> list[Block]:
    project = detail
    blocks: list[Block] = [
        Block("spacer", " "),
        Block("spacer", " "),
        Block("cover-title", project.get("name") or "申报材料包"),
        Block("cover-sub", f"{project.get('project_type_label') or '申报'} · 材料包"),
        Block("spacer", " "),
        Block("cover-meta", f"申报人：{project.get('applicant_name') or '（未填写）'}"),
        Block(
            "cover-meta",
            f"申报截止：{_date_text(project.get('cutoff_date')) or '未设置'} · 生成日期：{_date_text(detail.get('generated_at'))}",
        ),
    ]
    if project.get("notes"):
        blocks.append(Block("cover-meta", f"备注：{project['notes']}"))
    return blocks


def _checklist_blocks(detail: dict[str, Any]) -> list[Block]:
    metrics = detail["metrics"]
    criteria = detail["criteria"]
    materials = detail["materials"]
    blocks: list[Block] = [
        Block("h1", "材料清单"),
        Block("p", "本清单按评审标准自动汇总，仅作整理辅助，不构成申报资格判定。"),
        Block(
            "muted",
            f"评审标准 {metrics.get('criteria_count', 0)} 条 · 已覆盖 {metrics.get('covered_criteria_count', 0)} 条 · "
            f"材料 {metrics.get('material_count', 0)} 份（纳入 {metrics.get('included_material_count', 0)} 份）· "
            f"未关闭缺口 {metrics.get('open_gap_count', 0)} 条",
        ),
        Block("h2", "评审标准与佐证覆盖"),
    ]
    if not criteria:
        blocks.append(Block("muted", "（尚未录入评审标准）"))
    for index, criterion in enumerate(criteria, start=1):
        hard = "硬性" if criterion.get("hard_requirement") else "参考"
        status = f"已覆盖 {criterion.get('included_material_count', 0)} 份" if criterion.get("covered") else "待补"
        code = f"{criterion.get('criterion_code')} " if criterion.get("criterion_code") else ""
        category = f"{criterion.get('category')}｜" if criterion.get("category") else ""
        blocks.append(
            Block(
                "li",
                f"{index}. {code}{category}{criterion.get('title')}（{hard}）｜{status}",
            )
        )
        source_title = criterion.get("source_title") or ""
        source_locator = criterion.get("source_locator") or ""
        if source_title or source_locator:
            blocks.append(Block("muted", f"     出处：{source_title} {source_locator}".rstrip()))

    blocks.append(Block("h2", "材料明细"))
    if not materials:
        blocks.append(Block("muted", "（暂无材料）"))
    for index, material in enumerate(materials, start=1):
        included = "" if material.get("included") else "｜未纳入"
        date_text = _date_text(material.get("evidence_date"))
        date_part = f"，{date_text}" if date_text else ""
        criterion_part = material.get("criterion_title") or "未关联标准"
        source_note = f"｜{material['source_note']}" if material.get("source_note") else ""
        blocks.append(
            Block(
                "li",
                f"{index}. {material.get('title')}（{material.get('material_type_label') or '其他'}{date_part}）"
                f"｜对应：{criterion_part}{included}{source_note}",
            )
        )
    return blocks


def _appendix_blocks(detail: dict[str, Any]) -> list[Block]:
    included = [item for item in detail["materials"] if item.get("included")]
    blocks: list[Block] = [
        Block("h1", "附件页"),
        Block("p", f"本材料包共纳入 {len(included)} 份附件。"),
    ]
    if not included:
        blocks.append(Block("muted", "（暂无附件）"))
        return blocks
    for index, material in enumerate(included, start=1):
        date_text = _date_text(material.get("evidence_date"))
        date_part = f"，{date_text}" if date_text else ""
        blocks.append(
            Block(
                "li",
                f"附件 {index}：{material.get('title')}（{material.get('material_type_label') or '其他'}{date_part}）",
            )
        )
        if material.get("description"):
            blocks.append(Block("muted", f"     说明：{material['description']}"))
        if material.get("source_note"):
            blocks.append(Block("muted", f"     来源：{material['source_note']}"))
    return blocks


def build_pages(detail: dict[str, Any]) -> list[ExportPage]:
    """按启用的板块顺序分页，目录条目页码与正文起始页一致。"""

    sections = [item for item in detail.get("sections", []) if item.get("enabled", True)]
    ordered = sorted(sections, key=lambda item: item.get("sort_order", 0))
    pages: list[ExportPage] = []
    next_page_no = 1

    def append_pages(section_type: str, title: str, blocks: list[Block]) -> int:
        nonlocal next_page_no
        start_page = next_page_no
        for chunk in _blocks_to_lines(blocks, PAGE_LINE_CAPACITY):
            pages.append(
                ExportPage(
                    page_no=next_page_no,
                    section_type=section_type,
                    title=title,
                    blocks=chunk,
                )
            )
            next_page_no += 1
        return start_page

    cover_section = next((item for item in ordered if item.get("section_type") == "cover"), None)
    toc_section = next((item for item in ordered if item.get("section_type") == "toc"), None)
    body_sections = [
        item
        for item in ordered
        if item.get("section_type") not in {"cover", "toc"}
    ]

    if cover_section is not None:
        append_pages("cover", cover_section.get("title") or "封面", _cover_blocks(detail))

    toc_placeholder_start: int | None = None
    toc_entries: list[tuple[str, int]] = []
    if toc_section is not None:
        toc_placeholder_start = next_page_no
        # 先放占位页：条目数决定目录占几页
        toc_page_count = max(
            (len(body_sections) + TOC_ENTRIES_PER_PAGE - 1) // TOC_ENTRIES_PER_PAGE,
            1,
        )
        for offset in range(toc_page_count):
            pages.append(
                ExportPage(
                    page_no=next_page_no,
                    section_type="toc",
                    title=toc_section.get("title") or "目录",
                    blocks=[],
                )
            )
            next_page_no += 1

    for section in body_sections:
        section_type = section.get("section_type", "custom")
        title = section.get("title") or ""
        if section_type == "checklist":
            blocks = _checklist_blocks(detail)
        elif section_type == "appendix":
            blocks = _appendix_blocks(detail)
        else:
            blocks = _section_blocks(section, detail)
        start_page = append_pages(section_type, title or "板块", blocks)
        toc_entries.append((title or "板块", start_page))

    if toc_placeholder_start is not None:
        toc_pages = [page for page in pages if page.section_type == "toc"]
        entry_index = 0
        for toc_page in toc_pages:
            blocks: list[Block] = []
            if toc_page.page_no == toc_placeholder_start:
                blocks.append(Block("toc-title", toc_section.get("title") or "目录"))
            entry_limit = TOC_ENTRIES_PER_PAGE + (
                1 if toc_page.page_no == toc_placeholder_start else 0
            )
            while (
                entry_index < len(toc_entries)
                and sum(1 for block in blocks if block.kind == "toc-item") < entry_limit
            ):
                entry_title, entry_page = toc_entries[entry_index]
                blocks.append(Block("toc-item", entry_title, extra=str(entry_page)))
                entry_index += 1
            toc_page.blocks = blocks
    return pages


def build_preview(detail: dict[str, Any]) -> dict[str, Any]:
    pages = build_pages(detail)
    toc = [
        {"title": block.text, "page_no": int(block.extra or 0)}
        for page in pages
        if page.section_type == "toc"
        for block in page.blocks
        if block.kind == "toc-item"
    ]
    return {
        "project_id": detail["id"],
        "project_name": detail["name"],
        "page_count": len(pages),
        "toc": toc,
        "pages": [
            {
                "page_no": page.page_no,
                "section_type": page.section_type,
                "title": page.title,
                "lines": page.plain_lines(),
            }
            for page in pages
        ],
        "completeness_percent": detail["metrics"].get("completeness_percent"),
        "open_gap_count": detail["metrics"].get("open_gap_count", 0),
    }


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------


def _html_block(block: Block) -> str:
    text = html_escape(block.text)
    if block.kind == "spacer":
        return '<div class="spacer"></div>'
    if block.kind == "cover-title":
        return f'<p class="cover-title">{text}</p>'
    if block.kind == "cover-sub":
        return f'<p class="cover-sub">{text}</p>'
    if block.kind == "cover-meta":
        return f'<p class="cover-meta">{text}</p>'
    if block.kind == "toc-title":
        return f'<h1 class="toc-title">{text}</h1>'
    if block.kind == "toc-item":
        page_no = html_escape(block.extra)
        return (
            '<p class="toc-item"><span class="toc-name">'
            f"{text}</span><span class=\"toc-dots\"></span>"
            f'<span class="toc-page">{page_no}</span></p>'
        )
    if block.kind == "h1":
        return f"<h1>{text}</h1>"
    if block.kind == "h2":
        return f"<h2>{text}</h2>"
    if block.kind == "li":
        return f'<p class="li">{text}</p>'
    if block.kind == "muted":
        return f'<p class="muted">{text}</p>'
    return f"<p>{text}</p>"


def build_pack_html(detail: dict[str, Any]) -> str:
    pages = build_pages(detail)
    total = len(pages)
    page_html: list[str] = []
    for page in pages:
        blocks = "".join(_html_block(block) for block in page.blocks)
        footer = (
            ""
            if page.section_type == "cover"
            else f'<div class="page-footer">第 {page.page_no} 页 / 共 {total} 页</div>'
        )
        page_html.append(
            f'<section class="page page-{page.section_type}">{blocks}{footer}</section>'
        )
    title = html_escape(detail["name"])
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{
  color: #1c1c1c;
  font-family: "Microsoft YaHei", "PingFang SC", "SimSun", sans-serif;
  font-size: 12pt;
  line-height: 1.75;
}}
.page {{
  position: relative;
  width: 210mm;
  height: 297mm;
  padding: 20mm 18mm 22mm;
  overflow: hidden;
  page-break-after: always;
  break-after: page;
  background: #fff;
}}
.page:last-child {{ page-break-after: auto; break-after: auto; }}
.page-footer {{
  position: absolute;
  left: 18mm;
  right: 18mm;
  bottom: 10mm;
  padding-top: 2mm;
  border-top: 0.5pt solid #c9c2b5;
  color: #777;
  font-size: 9pt;
  text-align: center;
}}
h1 {{
  margin: 0 0 5mm;
  padding-bottom: 2mm;
  border-bottom: 1.2pt solid #1f5b52;
  color: #16463f;
  font-family: "SimHei", "Microsoft YaHei", sans-serif;
  font-size: 17pt;
  line-height: 1.4;
}}
h2 {{
  margin: 5mm 0 2.5mm;
  color: #1f5b52;
  font-family: "SimHei", "Microsoft YaHei", sans-serif;
  font-size: 13pt;
  line-height: 1.4;
}}
p {{ margin: 0 0 2.2mm; overflow-wrap: anywhere; }}
.spacer {{ height: 3mm; }}
.li {{ margin-left: 2mm; }}
.muted {{ color: #666; font-size: 10pt; }}
.page-cover {{
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 30mm 24mm;
  background: linear-gradient(160deg, #fbf8f1 0%, #f2f6f4 100%);
}}
.page-cover .spacer {{ height: 8mm; }}
.cover-title {{
  margin: 0 0 7mm;
  color: #16463f;
  font-family: "SimHei", "Microsoft YaHei", sans-serif;
  font-size: 30pt;
  line-height: 1.35;
  text-align: center;
}}
.cover-sub {{
  margin: 0 0 14mm;
  color: #1f5b52;
  font-size: 15pt;
  text-align: center;
  letter-spacing: 1mm;
}}
.cover-meta {{ margin: 0 0 3mm; color: #444; font-size: 11pt; text-align: center; }}
.toc-title {{ border-bottom: none; text-align: center; margin-bottom: 10mm; }}
.toc-item {{ display: flex; align-items: baseline; margin: 0 0 4mm; font-size: 12pt; }}
.toc-name {{ white-space: nowrap; }}
.toc-dots {{ flex: 1; margin: 0 2mm; border-bottom: 0.8pt dotted #999; transform: translateY(-1.2mm); }}
.toc-page {{ min-width: 8mm; text-align: right; font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>
{''.join(page_html)}
</body>
</html>"""


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _find_edge() -> str | None:
    candidates = [
        os.getenv("EDGE_PATH", ""),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("msedge") or "",
        shutil.which("microsoft-edge") or "",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _edge_pdf(html_text: str) -> bytes | None:
    edge = _find_edge()
    if not edge:
        return None
    with tempfile.TemporaryDirectory(prefix="teacher-workbench-pack-") as temp_dir:
        root = Path(temp_dir)
        html_path = root / "pack.html"
        pdf_path = root / "pack.pdf"
        profile_dir = root / "edge-profile"
        html_path.write_text(html_text, encoding="utf-8")
        try:
            subprocess.run(
                [
                    edge,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-first-run",
                    "--no-default-browser-check",
                    f"--user-data-dir={profile_dir}",
                    "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}",
                    html_path.resolve().as_uri(),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=45,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if not pdf_path.exists():
            return None
        content = pdf_path.read_bytes()
        return content if content.startswith(b"%PDF-") else None


def _pdf_text_width(text: str, size: float) -> float:
    width = 0.0
    for char in text:
        width += float(size) if ord(char) > 127 else size * 0.55
    return width


def _build_fallback_pdf(detail: dict[str, Any]) -> bytes:
    pages = build_pages(detail)
    total = len(pages)
    page_height = 841.89
    page_width = 595.28
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        (
            b"<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light "
            b"/Encoding /UniGB-UCS2-H /DescendantFonts [4 0 R] >>"
        ),
        (
            b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light "
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 2 >> "
            b"/FontDescriptor 5 0 R /DW 1000 >>"
        ),
        (
            b"<< /Type /FontDescriptor /FontName /STSong-Light /Flags 4 "
            b"/FontBBox [-25 -254 1000 880] /ItalicAngle 0 /Ascent 880 "
            b"/Descent -120 /CapHeight 880 /StemV 80 >>"
        ),
    ]
    page_ids: list[int] = []
    for page in pages:
        commands = ["BT"]
        y = 792.0
        for block in page.blocks:
            if block.kind == "spacer":
                y -= 12
                continue
            if block.kind == "cover-title":
                size = 26.0
                y -= 30
            elif block.kind == "cover-sub":
                size = 15.0
            elif block.kind == "cover-meta":
                size = 11.0
            elif block.kind in {"h1", "toc-title"}:
                size = 16.0
                y -= 10
            elif block.kind == "h2":
                size = 12.5
                y -= 6
            elif block.kind == "muted":
                size = 9.5
            elif block.kind == "li":
                size = 10.5
            elif block.kind == "toc-item":
                size = 11.5
            else:
                size = 11.0
            text = block.text
            if block.kind == "toc-item":
                text = f"{block.text} {'·' * 6} {block.extra}"
            centered = block.kind.startswith("cover") or block.kind == "toc-title"
            x = (page_width - _pdf_text_width(text, size)) / 2 if centered else 50.0
            encoded = text.encode("utf-16-be").hex().upper()
            commands.append(f"/F1 {size:.1f} Tf")
            commands.append(f"1 0 0 1 {x:.2f} {y:.2f} Tm <{encoded}> Tj")
            y -= size * 1.85
            if y < 70:
                break
        if page.section_type != "cover":
            footer = f"第 {page.page_no} 页 / 共 {total} 页"
            footer_size = 9.0
            footer_x = (page_width - _pdf_text_width(footer, footer_size)) / 2
            commands.append(f"/F1 {footer_size:.1f} Tf")
            commands.append(
                f"1 0 0 1 {footer_x:.2f} 36.00 Tm <{footer.encode('utf-16-be').hex().upper()}> Tj"
            )
        commands.append("ET")
        stream = "\n".join(commands).encode("ascii")
        content_obj = (
            b"<< /Length "
            + str(len(stream)).encode()
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )
        objects.append(content_obj)
        content_id = len(objects)
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width} {page_height}] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        page_ids.append(len(objects) + 1)
        objects.append(page_obj)
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    parts: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in parts))
        parts.append(f"{index} 0 obj\n".encode("ascii"))
        parts.append(obj)
        parts.append(b"\nendobj\n")
    xref_pos = sum(len(part) for part in parts)
    parts.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    parts.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        parts.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    parts.append(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return b"".join(parts)


def build_pack_pdf(detail: dict[str, Any]) -> bytes:
    pdf = _edge_pdf(build_pack_html(detail))
    if pdf is not None:
        return pdf
    return _build_fallback_pdf(detail)


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def _docx_run(
    text: str,
    *,
    size: int | None = None,
    bold: bool = False,
    color: str | None = None,
) -> str:
    props: list[str] = []
    if bold:
        props.append("<w:b/>")
    if size:
        props.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    if color:
        props.append(f'<w:color w:val="{color}"/>')
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{xml_escape(text)}</w:t></w:r>'


def _docx_paragraph(
    runs: str,
    *,
    style: str | None = None,
    align: str | None = None,
    space_before: int = 0,
    space_after: int = 80,
    keep_next: bool = False,
    tabs: str = "",
) -> str:
    ppr: list[str] = []
    if style:
        ppr.append(f'<w:pStyle w:val="{style}"/>')
    if keep_next:
        ppr.append("<w:keepNext/>")
    if tabs:
        ppr.append(f"<w:tabs>{tabs}</w:tabs>")
    if align:
        ppr.append(f'<w:jc w:val="{align}"/>')
    ppr.append(
        f'<w:spacing w:before="{space_before}" w:after="{space_after}" '
        'w:line="320" w:lineRule="auto"/>'
    )
    return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{runs}</w:p>"


def _docx_page_break() -> str:
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _docx_block(block: Block) -> str:
    if block.kind == "spacer":
        return _docx_paragraph(_docx_run(""), space_after=60)
    if block.kind == "cover-title":
        return _docx_paragraph(
            _docx_run(block.text, size=52, bold=True, color="16463F"),
            align="center",
            space_before=2400,
            space_after=320,
        )
    if block.kind == "cover-sub":
        return _docx_paragraph(
            _docx_run(block.text, size=30, color="1F5B52"),
            align="center",
            space_after=640,
        )
    if block.kind == "cover-meta":
        return _docx_paragraph(
            _docx_run(block.text, size=22, color="444444"),
            align="center",
            space_after=120,
        )
    if block.kind == "toc-title":
        return _docx_paragraph(
            _docx_run(block.text, size=36, bold=True, color="16463F"),
            align="center",
            space_after=320,
        )
    if block.kind == "toc-item":
        tab = '<w:tab w:val="right" w:leader="dot" w:pos="9000"/>'
        runs = (
            _docx_run(block.text, size=24)
            + "<w:r><w:tab/></w:r>"
            + _docx_run(block.extra, size=24)
        )
        return _docx_paragraph(runs, tabs=tab, space_after=140)
    if block.kind == "h1":
        return _docx_paragraph(
            _docx_run(block.text, size=32, bold=True, color="16463F"),
            space_before=120,
            space_after=160,
            keep_next=True,
        )
    if block.kind == "h2":
        return _docx_paragraph(
            _docx_run(block.text, size=26, bold=True, color="1F5B52"),
            space_before=140,
            space_after=100,
            keep_next=True,
        )
    if block.kind == "muted":
        return _docx_paragraph(_docx_run(block.text, size=19, color="666666"), space_after=60)
    return _docx_paragraph(_docx_run(block.text, size=22), space_after=70)


def build_pack_docx(detail: dict[str, Any]) -> bytes:
    pages = build_pages(detail)
    body: list[str] = []
    for index, page in enumerate(pages):
        if index > 0:
            body.append(_docx_page_break())
        for block in page.blocks:
            body.append(_docx_block(block))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{''.join(body)}"
        '<w:sectPr>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1020" w:bottom="1247" w:left="1020" '
        'w:header="720" w:footer="680" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>"
    )
    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t xml:space="preserve">第 </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        '<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t xml:space="preserve"> 页 / 共 </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> NUMPAGES </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        '<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t xml:space="preserve"> 页</w:t></w:r>'
        "</w:p></w:ftr>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:docDefaults><w:rPrDefault><w:rPr>"
        '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/>'
        '<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:spacing w:line="320" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        "</w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style>'
        "</w:styles>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/footer1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        '<Override PartName="/docProps/core.xml" '
        'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" '
        'Target="docProps/app.xml"/>'
        "</Relationships>"
    )
    document_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
        'Target="footer1.xml"/>'
        "</Relationships>"
    )
    now_text = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    title = detail["name"]
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{xml_escape(title)}</dc:title>"
        "<dc:creator>教师工作台</dc:creator>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now_text}</dcterms:created>'
        "</cp:coreProperties>"
    )
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        "<Application>教师工作台</Application></Properties>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/styles.xml", styles_xml)
        archive.writestr("word/footer1.xml", footer_xml)
        archive.writestr("word/_rels/document.xml.rels", document_rels)
        archive.writestr("docProps/core.xml", core_xml)
        archive.writestr("docProps/app.xml", app_xml)
    return buffer.getvalue()
