"""工作总结导出：DOCX 使用标准 OOXML；PDF 优先调用本机 Edge 打印，缺失时降级为内置 PDF。"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any
from xml.sax.saxutils import escape as xml_escape
import zipfile

from app.core.time import utc_to_local


def _date_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return utc_to_local(value).strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    return text[:10] if len(text) >= 10 and text[4:5] == "-" else text


def _lines(value: str) -> list[str]:
    return [line.strip() for line in (value or "").splitlines() if line.strip()]


def _evidence_summary(evidence: list[dict[str, Any]]) -> list[str]:
    result: list[str] = []
    for index, item in enumerate(evidence, start=1):
        occurred = _date_text(item.get("occurred_on"))
        prefix = f"{index}. " + (f"{occurred} · " if occurred else "")
        detail = f"{prefix}{item.get('title') or '原始记录'}"
        excerpt = str(item.get("excerpt") or "").strip()
        if excerpt:
            detail += f"（{excerpt[:120]}）"
        result.append(detail)
    return result


def _normalize_detail(detail: dict[str, Any]) -> dict[str, Any]:
    sections = []
    for section in detail.get("sections") or []:
        sections.append(
            {
                "section_key": str(section.get("section_key") or ""),
                "title": str(section.get("title") or ""),
                "content": str(section.get("content") or ""),
                "source_kind": str(section.get("source_kind") or "rule"),
                "ai_draft": bool(section.get("ai_draft")),
                "evidence": list(section.get("evidence") or []),
            }
        )
    return {
        "title": str(detail.get("title") or "工作总结"),
        "period_label": str(detail.get("period_label") or ""),
        "period_start": detail.get("period_start"),
        "period_end": detail.get("period_end"),
        "status_label": str(detail.get("status_label") or "草稿"),
        "message": str(detail.get("message") or ""),
        "generated_at": detail.get("generated_at"),
        "version_no": int(detail.get("version_no") or 1),
        "ai_polished": bool(detail.get("ai_polished")),
        "sections": sections,
    }


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def _docx_run(text: str, *, size: int | None = None, bold: bool = False, color: str | None = None) -> str:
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
    text: str = "",
    *,
    style: str | None = None,
    size: int | None = None,
    bold: bool = False,
    color: str | None = None,
    align: str | None = None,
    space_after: int = 120,
) -> str:
    ppr: list[str] = []
    if style:
        ppr.append(f'<w:pStyle w:val="{style}"/>')
    if align:
        ppr.append(f'<w:jc w:val="{align}"/>')
    ppr.append(f'<w:spacing w:after="{space_after}" w:line="360" w:lineRule="auto"/>')
    ppr_xml = f"<w:pPr>{''.join(ppr)}</w:pPr>"
    return f"<w:p>{ppr_xml}{_docx_run(text, size=size, bold=bold, color=color)}</w:p>"


def build_summary_docx(detail: dict[str, Any]) -> bytes:
    data = _normalize_detail(detail)
    paragraphs: list[str] = [
        _docx_paragraph(data["title"], style="Title", size=40, bold=True, align="center"),
        _docx_paragraph(
            f"{data['period_label']} · {data['status_label']} · v{data['version_no']}",
            align="center",
            size=20,
            color="666666",
        ),
        _docx_paragraph(
            f"生成时间：{_date_text(data['generated_at'])}"
            + (" · 含 AI 润色草稿，需教师审定" if data["ai_polished"] else " · 事实版（未调用 AI）"),
            size=18,
            color="666666",
        ),
    ]
    if data["message"]:
        paragraphs.append(_docx_paragraph(data["message"], size=20, color="7A551F"))

    for section in data["sections"]:
        paragraphs.append(_docx_paragraph(section["title"], style="Heading1", size=28, bold=True))
        if section["ai_draft"]:
            paragraphs.append(_docx_paragraph("AI 草稿，需教师审定", size=18, color="9F493D"))
        content_lines = _lines(section["content"])
        if content_lines:
            for line in content_lines:
                paragraphs.append(_docx_paragraph(line, size=21))
        else:
            paragraphs.append(_docx_paragraph("（本节暂无内容）", size=20, color="777777"))
        evidence_lines = _evidence_summary(section["evidence"])
        if evidence_lines:
            paragraphs.append(_docx_paragraph("来源与证据", size=19, bold=True, color="1F5B52"))
            for line in evidence_lines:
                paragraphs.append(_docx_paragraph(line, size=18, color="555555", space_after=60))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(paragraphs)}"
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
        'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
        "</w:body></w:document>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/>'
        '<w:sz w:val="21"/><w:szCs w:val="21"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:spacing w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        "</w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>'
        '<w:basedOn w:val="Normal"/><w:rPr><w:rFonts w:eastAsia="黑体"/><w:b/><w:sz w:val="40"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
        '<w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/></w:pPr>'
        '<w:rPr><w:rFonts w:eastAsia="黑体"/><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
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
        "</Relationships>"
    )
    now_text = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{xml_escape(data['title'])}</dc:title>"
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
    import io

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/styles.xml", styles_xml)
        archive.writestr("word/_rels/document.xml.rels", document_rels)
        archive.writestr("docProps/core.xml", core_xml)
        archive.writestr("docProps/app.xml", app_xml)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def build_summary_html(detail: dict[str, Any]) -> str:
    data = _normalize_detail(detail)
    sections_html: list[str] = []
    for section in data["sections"]:
        content_html = "".join(
            f"<p>{escape(line)}</p>" for line in _lines(section["content"])
        ) or '<p class="muted">（本节暂无内容）</p>'
        evidence_lines = _evidence_summary(section["evidence"])
        evidence_html = ""
        if evidence_lines:
            evidence_html = (
                '<div class="evidence"><strong>来源与证据</strong><ol>'
                + "".join(f"<li>{escape(line)}</li>" for line in evidence_lines)
                + "</ol></div>"
            )
        ai_html = '<p class="ai">AI 草稿，需教师审定</p>' if section["ai_draft"] else ""
        sections_html.append(
            f'<section class="summary-section"><h2>{escape(section["title"])}</h2>'
            f"{ai_html}{content_html}{evidence_html}</section>"
        )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{escape(data["title"])}</title>
<style>
@page {{ size: A4; margin: 20mm 18mm; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  color: #111;
  font-family: "Microsoft YaHei", "PingFang SC", "SimSun", sans-serif;
  font-size: 11pt;
  line-height: 1.72;
}}
header {{ border-bottom: 1.5pt solid #1f5b52; padding-bottom: 8mm; margin-bottom: 8mm; }}
h1 {{ margin: 0 0 3mm; font-family: "SimHei", "Microsoft YaHei", sans-serif; font-size: 22pt; line-height: 1.3; }}
.meta, .notice {{ color: #555; font-size: 9.5pt; }}
.notice {{ margin: 4mm 0 0; padding: 3mm 4mm; border-left: 3pt solid #b97a2e; background: #faf4e8; color: #6d4a1e; }}
.summary-section {{ margin: 0 0 7mm; }}
.summary-section h2 {{ margin: 0 0 2.5mm; padding-bottom: 1.5mm; border-bottom: 0.6pt solid #bbb; font-family: "SimHei", "Microsoft YaHei", sans-serif; font-size: 14pt; break-after: avoid; }}
.summary-section p {{ margin: 0 0 2mm; white-space: pre-wrap; overflow-wrap: anywhere; }}
.muted {{ color: #777; }}
.ai {{ color: #9f493d; font-size: 9pt; }}
.evidence {{ margin-top: 3mm; padding: 2.5mm 4mm; border: 0.6pt solid #d6c8b1; border-radius: 2mm; background: #fbf8f1; color: #555; font-size: 8.8pt; break-inside: avoid; }}
.evidence strong {{ color: #1f5b52; }}
.evidence ol {{ margin: 1.5mm 0 0; padding-left: 5mm; }}
.evidence li {{ margin: 0 0 1mm; overflow-wrap: anywhere; }}
</style>
</head>
<body>
<header>
  <h1>{escape(data["title"])}</h1>
  <p class="meta">{escape(data["period_label"])} · {escape(data["status_label"])} · v{data["version_no"]}</p>
  <p class="meta">生成时间：{escape(_date_text(data["generated_at"]))} · {"含 AI 润色草稿，需教师审定" if data["ai_polished"] else "事实版（未调用 AI）"}</p>
  {f'<p class="notice">{escape(data["message"])}</p>' if data["message"] else ""}
</header>
{''.join(sections_html)}
</body>
</html>"""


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
    with tempfile.TemporaryDirectory(prefix="teacher-workbench-pdf-") as temp_dir:
        root = Path(temp_dir)
        html_path = root / "summary.html"
        pdf_path = root / "summary.pdf"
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
                timeout=35,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if not pdf_path.exists():
            return None
        content = pdf_path.read_bytes()
        return content if content.startswith(b"%PDF-") else None


def _fallback_lines(data: dict[str, Any]) -> list[tuple[str, int]]:
    lines: list[tuple[str, int]] = [(data["title"], 18), (data["period_label"], 10)]
    meta = f"生成时间：{_date_text(data['generated_at'])}｜{data['status_label']}｜v{data['version_no']}"
    lines.append((meta, 9))
    if data["message"]:
        lines.append((data["message"], 9))
    for section in data["sections"]:
        lines.append(("", 8))
        lines.append((section["title"], 14))
        if section["ai_draft"]:
            lines.append(("AI 草稿，需教师审定", 9))
        for line in _lines(section["content"]) or ["（本节暂无内容）"]:
            lines.append((line, 10))
        for line in _evidence_summary(section["evidence"]):
            lines.append((f"证据：{line}", 8))
    return lines


def _wrap_pdf_text(text: str, size: int, max_width: float = 495.0) -> list[str]:
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    width = 0.0
    for char in text:
        if ord(char) > 127:
            char_width = float(size)
        else:
            char_width = size * 0.55
        if current and width + char_width > max_width:
            lines.append(current)
            current = char
            width = char_width
        else:
            current += char
            width += char_width
    if current:
        lines.append(current)
    return lines


def _build_fallback_pdf(detail: dict[str, Any]) -> bytes:
    data = _normalize_detail(detail)
    display: list[tuple[str, int]] = []
    for text, size in _fallback_lines(data):
        for line in _wrap_pdf_text(text.replace("•", "·"), size):
            display.append((line, size))

    page_height = 841.89
    top_y = 792.0
    bottom_y = 48.0
    pages: list[list[tuple[str, int, float]]] = []
    current_page: list[tuple[str, int, float]] = []
    y = top_y
    for text, size in display:
        leading = size * 1.55
        if y - leading < bottom_y and current_page:
            pages.append(current_page)
            current_page = []
            y = top_y
        current_page.append((text, size, y))
        y -= leading
    if current_page:
        pages.append(current_page)
    if not pages:
        pages = [[("", 10, top_y)]]

    # 1 Catalog, 2 Pages, 3 Type0 font, 4 CIDFont, 5 FontDescriptor
    objects: list[bytes | None] = [None] * 5
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[2] = (
        b"<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light "
        b"/Encoding /UniGB-UCS2-H /DescendantFonts [4 0 R] >>"
    )
    objects[3] = (
        b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 2 >> "
        b"/FontDescriptor 5 0 R /DW 1000 >>"
    )
    objects[4] = (
        b"<< /Type /FontDescriptor /FontName /STSong-Light /Flags 4 "
        b"/FontBBox [-25 -254 1000 880] /ItalicAngle 0 /Ascent 880 "
        b"/Descent -120 /CapHeight 880 /StemV 80 >>"
    )
    page_ids: list[int] = []
    for page in pages:
        commands = ["BT"]
        current_size = -1
        for text, size, line_y in page:
            if size != current_size:
                commands.append(f"/F1 {size} Tf")
                current_size = size
            encoded = text.encode("utf-16-be").hex().upper()
            commands.append(f"1 0 0 1 50 {line_y:.2f} Tm <{encoded}> Tj")
        commands.append("ET")
        stream = "\n".join(commands).encode("ascii")
        content_obj = b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        content_id = len(objects) + 1
        objects.append(content_obj)
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 {page_height}] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        page_id = len(objects) + 1
        page_ids.append(page_id)
        objects.append(page_obj)
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    parts: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in parts))
        parts.append(f"{index} 0 obj\n".encode("ascii"))
        parts.append(obj or b"")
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


def build_summary_pdf(detail: dict[str, Any]) -> bytes:
    pdf = _edge_pdf(build_summary_html(detail))
    if pdf is not None:
        return pdf
    return _build_fallback_pdf(detail)


def safe_json_loads(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}
