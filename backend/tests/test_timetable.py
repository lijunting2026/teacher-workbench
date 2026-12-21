"""课表导入与视图测试：xlsx 解析、幂等导入、教师合并、特殊时段与三类视图。"""

from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
from xml.sax.saxutils import escape
import zipfile

from fastapi.testclient import TestClient

from app.models import User


def _col_letter(index: int) -> str:
    letters = ""
    value = index
    while value:
        value, remainder = divmod(value - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def _build_xlsx(sheets: list[tuple[str, list[list[str]]]]) -> bytes:
    workbook_sheets = []
    rels = []
    files: dict[str, str] = {}
    for index, (name, rows) in enumerate(sheets, start=1):
        workbook_sheets.append(
            f'<sheet name="{escape(name)}" sheetId="{index}" r:id="rId{index}"/>'
        )
        rels.append(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
        )
        row_xml = []
        for row_index, row in enumerate(rows, start=1):
            cells = []
            for col_index, value in enumerate(row, start=1):
                if value == "":
                    continue
                ref = f"{_col_letter(col_index)}{row_index}"
                cells.append(
                    f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">'
                    f"{escape(value)}</t></is></c>"
                )
            if cells:
                row_xml.append(f'<row r="{row_index}">{"".join(cells)}</row>')
        files[f"xl/worksheets/sheet{index}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )
    files["xl/workbook.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(workbook_sheets)}</sheets></workbook>'
    )
    files["xl/_rels/workbook.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'{"".join(rels)}</Relationships>'
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def _grade_sheet(class_name: str = "高三1班  课程表") -> tuple[str, list[list[str]]]:
    return (
        class_name,
        [
            [class_name],
            ["报表生成时间：2026-12-20 10:00:00"],
            ["", "星期一", "星期二", "星期三", "星期四", "星期五"],
            [
                "1节",
                "政治\n08:10-08:50",
                "英语\n07:50-08:30",
                "心理单周\n07:50-08:30",
                "地理\n教学楼-高三6班\n08:10-08:50\n生物\n教学楼-综合教室1\n08:10-08:50",
                "数学\n07:50-08:30",
            ],
            ["2节", "数学\n09:00-09:40", "语文\n09:00-09:40", "", "", ""],
            ["午休"],
        ],
    )


def _teacher_sheet_block1() -> list[list[str]]:
    return [
        ["南宁市第十三中学教师课表 测试教师"],
        ["", "星期一", "星期二", "星期三", "星期四", "星期五"],
        ["1节", "政治\n高三1班\n08:10-08:50", "数学\n高三2班\n09:00-09:40", "", "", ""],
        ["午休"],
    ]


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert response.status_code == 200


def _post_xlsx(
    client: TestClient,
    path: str,
    content: bytes,
    *,
    kind: str,
    filename: str,
    extra_query: str = "",
) -> object:
    query = f"kind={kind}&filename={filename}{extra_query}"
    return client.post(
        f"/api/v1/timetable/{path}?{query}",
        content=content,
        headers={"Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    )


def _week_start_for_semester(semester_start: str) -> str:
    start = date.fromisoformat(semester_start)
    return (start - timedelta(days=start.weekday())).isoformat()


def test_grade_import_preview_commit_and_idempotency(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    xlsx = _build_xlsx([_grade_sheet()])

    preview = _post_xlsx(
        client,
        "import/preview",
        xlsx,
        kind="grade",
        filename="grade.xlsx",
    )
    assert preview.status_code == 200
    data = preview.json()
    assert data["summary"]["slot_count"] == 8
    assert data["summary"]["regular_count"] == 8
    assert data["summary"]["class_count"] == 1
    assert data["slots"][3]["subject_name"] == "地理"
    assert data["slots"][3]["room"] == "教学楼-高三6班"
    assert data["slots"][4]["subject_name"] == "生物"
    assert data["slots"][2]["subject_name"] == "心理"
    assert data["slots"][2]["week_pattern"] == "odd"

    first = _post_xlsx(
        client,
        "import/commit",
        xlsx,
        kind="grade",
        filename="grade.xlsx",
    )
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["created_count"] == 8
    assert first_data["skipped_count"] == 0
    assert first_data["failed_count"] == 0
    assert first_data["placeholders_added"] == 11

    second = _post_xlsx(
        client,
        "import/commit",
        xlsx,
        kind="grade",
        filename="grade.xlsx",
    )
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["created_count"] == 0
    assert second_data["updated_count"] == 0
    assert second_data["skipped_count"] == 8
    assert second_data["placeholders_added"] == 0

    meta = client.get("/api/v1/timetable/meta").json()
    classroom = next(item for item in meta["classes"] if item["name"] == "高三1班")
    week_start = _week_start_for_semester(meta["active_semester"]["start_date"])
    view = client.get(
        "/api/v1/timetable/view",
        params={
            "scope": "class",
            "target_id": classroom["id"],
            "week_start": week_start,
        },
    )
    assert view.status_code == 200
    view_data = view.json()
    assert view_data["target_name"] == "高三1班"
    assert view_data["week_number"] == 1
    assert view_data["today_weekday"] is None
    assert view_data["summary"]["total_slots"] == 19
    regular_slots = [s for s in view_data["slots"] if s["period_type"] == "regular"]
    morning_slots = [s for s in view_data["slots"] if s["period_type"] == "morning_test"]
    evening_slots = [s for s in view_data["slots"] if s["period_type"] == "evening_study"]
    assert len(regular_slots) == 8
    assert {slot["weekday"] for slot in morning_slots} == {1, 2, 3, 4, 5}
    assert {slot["weekday"] for slot in evening_slots} == {1, 2, 3, 4, 5, 7}
    assert all(slot["teacher_name"] is None for slot in morning_slots + evening_slots)
    assert any(
        slot["subject_name"] == "心理" and slot["week_pattern"] == "odd"
        for slot in regular_slots
    )

    grade_view = client.get(
        "/api/v1/timetable/view",
        params={"scope": "grade", "target": "高三", "week_start": week_start},
    )
    assert grade_view.status_code == 200
    grade_data = grade_view.json()
    assert grade_data["target_name"] == "高三课表"
    assert len(grade_data["classes"]) == 1
    assert grade_data["summary"]["total_slots"] == 19

    normalized = client.get(
        "/api/v1/timetable/view",
        params={
            "scope": "class",
            "target_id": classroom["id"],
            "week_start": (date.fromisoformat(week_start) + timedelta(days=1)).isoformat(),
        },
    )
    assert normalized.status_code == 200
    assert normalized.json()["week_start"] == week_start


def test_unparseable_cell_reported_without_aborting(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    sheet = (
        "高三1班  课程表",
        [
            ["高三1班  课程表"],
            ["", "星期一", "星期二"],
            ["1节", "数学\n08:10-08:50", "坏数据"],
        ],
    )
    xlsx = _build_xlsx([sheet])
    preview = _post_xlsx(
        client,
        "import/preview",
        xlsx,
        kind="grade",
        filename="broken.xlsx",
    )
    assert preview.status_code == 200
    preview_data = preview.json()
    assert preview_data["summary"]["slot_count"] == 1
    assert preview_data["summary"]["error_count"] == 1
    assert preview_data["issues"][0]["cell"] == "C3"

    committed = _post_xlsx(
        client,
        "import/commit",
        xlsx,
        kind="grade",
        filename="broken.xlsx",
    )
    assert committed.status_code == 200
    committed_data = committed.json()
    assert committed_data["created_count"] == 1
    assert committed_data["failed_count"] == 1

    invalid = _post_xlsx(
        client,
        "import/preview",
        b"not an xlsx",
        kind="grade",
        filename="bad.xlsx",
    )
    assert invalid.status_code == 400
    assert "xlsx" in invalid.json()["detail"]


def test_teacher_import_block_selection_merge_and_conflict(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    grade_xlsx = _build_xlsx([_grade_sheet()])
    grade_commit = _post_xlsx(
        client,
        "import/commit",
        grade_xlsx,
        kind="grade",
        filename="grade.xlsx",
    )
    assert grade_commit.status_code == 200

    teacher_xlsx = _build_xlsx(
        [
            (
                "教师课表",
                _teacher_sheet_block1()
                + [
                    ["南宁市第十三中学教师课表 另一位教师"],
                    ["", "星期一", "星期二", "星期三", "星期四", "星期五"],
                    ["1节", "政治\n高三1班\n08:10-08:50", "", "", "", ""],
                ],
            )
        ]
    )
    blocks = _post_xlsx(
        client,
        "import/preview",
        teacher_xlsx,
        kind="teacher",
        filename="teachers.xlsx",
    )
    assert blocks.status_code == 200
    blocks_data = blocks.json()
    assert [item["name"] for item in blocks_data["teachers"]] == ["测试教师", "另一位教师"]
    assert blocks_data["slots"] == []

    selected = _post_xlsx(
        client,
        "import/preview",
        teacher_xlsx,
        kind="teacher",
        filename="teachers.xlsx",
        extra_query="&teacher_block=0",
    )
    assert selected.status_code == 200
    selected_data = selected.json()
    assert selected_data["selected_teacher"] == "测试教师"
    assert selected_data["summary"]["slot_count"] == 2

    committed = _post_xlsx(
        client,
        "import/commit",
        teacher_xlsx,
        kind="teacher",
        filename="teachers.xlsx",
        extra_query="&teacher_block=0",
    )
    assert committed.status_code == 200
    committed_data = committed.json()
    assert committed_data["updated_count"] == 1
    assert committed_data["created_count"] == 1
    assert committed_data["failed_count"] == 0

    repeated = _post_xlsx(
        client,
        "import/commit",
        teacher_xlsx,
        kind="teacher",
        filename="teachers.xlsx",
        extra_query="&teacher_block=0",
    )
    assert repeated.status_code == 200
    repeated_data = repeated.json()
    assert repeated_data["created_count"] == 0
    assert repeated_data["updated_count"] == 0
    assert repeated_data["skipped_count"] == 2

    meta = client.get("/api/v1/timetable/meta").json()
    classroom = next(item for item in meta["classes"] if item["name"] == "高三1班")
    week_start = _week_start_for_semester(meta["active_semester"]["start_date"])
    personal = client.get(
        "/api/v1/timetable/view",
        params={"scope": "personal", "week_start": week_start},
    )
    assert personal.status_code == 200
    personal_data = personal.json()
    assert personal_data["summary"]["my_regular_count"] == 2

    class_view = client.get(
        "/api/v1/timetable/view",
        params={"scope": "class", "target_id": classroom["id"], "week_start": week_start},
    ).json()
    monday_politics = next(
        slot
        for slot in class_view["slots"]
        if slot["weekday"] == 1
        and slot["period_no"] == 1
        and slot["subject_name"] == "政治"
    )
    assert monday_politics["is_mine"] is True
    assert monday_politics["teacher_name"] == "测试教师"

    conflict = _post_xlsx(
        client,
        "import/commit",
        teacher_xlsx,
        kind="teacher",
        filename="teachers.xlsx",
        extra_query="&teacher_block=1",
    )
    assert conflict.status_code == 200
    conflict_data = conflict.json()
    assert conflict_data["created_count"] == 0
    assert conflict_data["updated_count"] == 0
    assert conflict_data["failed_count"] == 1
    assert "已有教师" in conflict_data["issues"][0]["reason"]


def test_special_duty_claim_budget_release_and_personal_view(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    xlsx = _build_xlsx(
        [
            _grade_sheet("高三1班  课程表"),
            _grade_sheet("高三2班  课程表"),
        ]
    )
    committed = _post_xlsx(
        client,
        "import/commit",
        xlsx,
        kind="grade",
        filename="grade.xlsx",
    )
    assert committed.status_code == 200
    meta = client.get("/api/v1/timetable/meta").json()
    classes = {item["name"]: item for item in meta["classes"]}
    week_start = _week_start_for_semester(meta["active_semester"]["start_date"])

    view1 = client.get(
        "/api/v1/timetable/view",
        params={
            "scope": "class",
            "target_id": classes["高三1班"]["id"],
            "week_start": week_start,
        },
    ).json()
    morning1 = {
        slot["weekday"]: slot for slot in view1["slots"] if slot["period_type"] == "morning_test"
    }
    claim_monday = client.post(f"/api/v1/timetable/slots/{morning1[1]['id']}/claim")
    assert claim_monday.status_code == 200
    assert claim_monday.json()["is_mine"] is True
    assert claim_monday.json()["teacher_name"] == "测试教师"

    claim_tuesday = client.post(f"/api/v1/timetable/slots/{morning1[2]['id']}/claim")
    assert claim_tuesday.status_code == 409
    assert "每班每周只能安排 1 次早测" in claim_tuesday.json()["detail"]

    view2 = client.get(
        "/api/v1/timetable/view",
        params={
            "scope": "class",
            "target_id": classes["高三2班"]["id"],
            "week_start": week_start,
        },
    ).json()
    morning2 = next(slot for slot in view2["slots"] if slot["period_type"] == "morning_test")
    claim_other_class = client.post(f"/api/v1/timetable/slots/{morning2['id']}/claim")
    assert claim_other_class.status_code == 200

    release = client.post(f"/api/v1/timetable/slots/{morning1[1]['id']}/release")
    assert release.status_code == 200
    assert release.json()["is_mine"] is False
    assert release.json()["teacher_name"] is None

    claim_after_release = client.post(f"/api/v1/timetable/slots/{morning1[2]['id']}/claim")
    assert claim_after_release.status_code == 200

    personal = client.get(
        "/api/v1/timetable/view",
        params={"scope": "personal", "week_start": week_start},
    ).json()
    assert personal["summary"]["my_morning_test_count"] == 2
    assert personal["summary"]["my_regular_count"] == 0


def test_semester_update_validation_and_today(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    meta = client.get("/api/v1/timetable/meta")
    assert meta.status_code == 200
    semester = meta.json()["active_semester"]

    invalid = client.patch(
        f"/api/v1/timetable/semesters/{semester['id']}",
        json={"start_date": "2027-02-01", "end_date": "2027-01-01"},
    )
    assert invalid.status_code == 400

    updated = client.patch(
        f"/api/v1/timetable/semesters/{semester['id']}",
        json={
            "name": "测试学期",
            "start_date": "2026-09-01",
            "end_date": "2027-01-31",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "测试学期"

    today = client.get("/api/v1/timetable/today")
    assert today.status_code == 200
    today_data = today.json()
    assert today_data["weekday"] in range(1, 8)
    assert "message" in today_data
