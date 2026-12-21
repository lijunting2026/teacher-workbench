"""班级工作台测试：名册导入、软删除回收站、50 人座位表、时间轴、周报与家校沟通。"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape
import zipfile

from urllib.parse import quote

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.core.time import local_now
from app.models import User
from app.services.xlsx_reader import read_xlsx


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


def _login(client: TestClient, username: str = "teacher", password: str = "teacher123") -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200


def _create_class(client: TestClient, name: str = "高二4班") -> dict:
    response = client.post("/api/v1/class/classes", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()


def _roster_xlsx(rows: list[list[str]]) -> bytes:
    return _build_xlsx(
        [
            (
                "学生名册",
                [
                    ["学号", "姓名", "性别", "备注", "家长电话"],
                    *rows,
                ],
            )
        ]
    )


def _upload_roster(
    client: TestClient,
    action: str,
    content: bytes,
    class_id: str,
    *,
    filename: str = "roster.xlsx",
    extra: str = "",
):
    return client.post(
        f"/api/v1/class/roster/{action}?class_id={class_id}&filename={filename}{extra}",
        content=content,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        },
    )


def _grade_xlsx(class_name: str = "高二6班") -> bytes:
    sheet_name = f"{class_name}  课程表"
    return _build_xlsx(
        [
            (
                sheet_name,
                [
                    [sheet_name],
                    ["", "星期一", "星期二", "星期三", "星期四", "星期五"],
                    ["1节", "数学\n08:10-08:50", "", "", "", ""],
                    ["午休"],
                ],
            )
        ]
    )


def _upload_grade_timetable(client: TestClient, class_name: str = "高二6班") -> None:
    content = _grade_xlsx(class_name)
    response = client.post(
        "/api/v1/timetable/import/commit?kind=grade&filename=grade.xlsx",
        content=content,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        },
    )
    assert response.status_code == 200, response.text


def test_roster_import_duplicate_detection_recycle_bin_and_template(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二4班")
    class_id = classroom["id"]

    content = _roster_xlsx(
        [
            ["20260401", "张三", "男", "班长", "13800000001"],
            ["20260402", "李四", "女", "", "13800000002"],
            ["20260402", "李四四", "女", "", ""],
            ["", "", "", "", ""],
            ["", "王五", "男", "", "13800000003"],
            ["20260405", "", "男", "", ""],
        ]
    )
    preview = _upload_roster(client, "preview", content, class_id)
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["mapping"]["name"] == 2
    assert data["mapping"]["student_no"] == 1
    assert [column["label"] for column in data["columns"]] == [
        "学号",
        "姓名",
        "性别",
        "备注",
        "家长电话",
    ]
    assert data["summary"] == {
        "total_rows": 5,
        "new_count": 3,
        "duplicate_count": 1,
        "recycle_count": 0,
        "invalid_count": 1,
        "importable_count": 3,
    }
    zhang = next(row for row in data["rows"] if row["name"] == "张三")
    assert zhang["status"] == "new"
    assert zhang["extra"]["家长电话"] == "13800000001"
    duplicate_row = next(row for row in data["rows"] if row["name"] == "李四四")
    assert duplicate_row["status"] == "duplicate"
    invalid_row = next(row for row in data["rows"] if row["row_no"] == 7)
    assert invalid_row["status"] == "invalid"

    first_commit = _upload_roster(client, "commit", content, class_id)
    assert first_commit.status_code == 200, first_commit.text
    result = first_commit.json()
    assert result["created_count"] == 3
    assert result["skipped_count"] == 1
    assert result["failed_count"] == 1

    roster = client.get(f"/api/v1/class/roster?class_id={class_id}").json()
    assert roster["active_count"] == 3
    assert roster["male_count"] == 2
    assert roster["female_count"] == 1
    assert [item["name"] for item in roster["students"]] == ["王五", "张三", "李四"]
    assert roster["students"][0]["seat_label"] is not None

    second_preview = _upload_roster(client, "preview", content, class_id).json()
    assert second_preview["summary"]["new_count"] == 0
    assert second_preview["summary"]["duplicate_count"] == 4
    assert second_preview["summary"]["invalid_count"] == 1
    second_commit = _upload_roster(client, "commit", content, class_id).json()
    assert second_commit["created_count"] == 0
    assert second_commit["skipped_count"] == 4
    assert second_commit["failed_count"] == 1

    template = client.get("/api/v1/class/roster/template")
    assert template.status_code == 200
    assert "spreadsheetml" in template.headers["content-type"]
    workbook = read_xlsx(template.content)
    assert workbook.sheets[0].name == "名册模板"
    template_preview = _upload_roster(client, "preview", template.content, class_id)
    assert template_preview.status_code == 200
    assert template_preview.json()["summary"]["total_rows"] == 0

    seating_before = client.get(f"/api/v1/class/seating?class_id={class_id}").json()
    assert seating_before["student_count"] == 3
    assert seating_before["unseated_count"] == 0

    zhang_id = next(item["id"] for item in roster["students"] if item["name"] == "张三")
    denied = client.delete(f"/api/v1/class/students/{zhang_id}")
    assert denied.status_code == 400
    assert "二次确认" in denied.json()["detail"]
    deleted = client.delete(f"/api/v1/class/students/{zhang_id}?confirm=true")
    assert deleted.status_code == 200
    assert deleted.json()["recycle_count"] == 1

    active_after = client.get(f"/api/v1/class/roster?class_id={class_id}").json()
    assert active_after["active_count"] == 2
    assert active_after["recycle_count"] == 1
    recycle = client.get(f"/api/v1/class/roster/recycle?class_id={class_id}").json()
    assert recycle["count"] == 1
    assert recycle["students"][0]["name"] == "张三"
    assert recycle["students"][0]["deleted_at"] is not None

    seating_after = client.get(f"/api/v1/class/seating?class_id={class_id}").json()
    occupied = [cell for cell in seating_after["cells"] if cell["student"] is not None]
    assert len(occupied) == 2

    restored = client.post(f"/api/v1/class/students/{zhang_id}/restore")
    assert restored.status_code == 200
    assert restored.json()["seat_label"] is not None
    seating_restored = client.get(f"/api/v1/class/seating?class_id={class_id}").json()
    assert seating_restored["unseated_count"] == 0
    occupied_after_restore = [
        cell for cell in seating_restored["cells"] if cell["student"] is not None
    ]
    assert len(occupied_after_restore) == 3


def test_roster_manual_mapping_and_student_update(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二7班")
    class_id = classroom["id"]
    content = _build_xlsx(
        [
            (
                "名单",
                [
                    ["编号", "称呼", "性别", "兴趣"],
                    ["A01", "赵六", "男", "篮球"],
                ],
            )
        ]
    )
    auto_preview = _upload_roster(client, "preview", content, class_id).json()
    assert auto_preview["mapping"]["name"] is None
    assert any("姓名" in issue for issue in auto_preview["issues"])

    mapping = '{"name":2,"student_no":1,"gender":3}'
    mapped = _upload_roster(
        client,
        "preview",
        content,
        class_id,
        extra=f"&mapping={quote(mapping, safe='')}",
    ).json()
    assert mapped["mapping"]["name"] == 2
    assert mapped["summary"]["new_count"] == 1
    assert mapped["rows"][0]["extra"]["兴趣"] == "篮球"

    committed = _upload_roster(
        client,
        "commit",
        content,
        class_id,
        extra=f"&mapping={quote(mapping, safe='')}",
    )
    assert committed.status_code == 200
    assert committed.json()["created_count"] == 1
    student_id = client.get(f"/api/v1/class/roster?class_id={class_id}").json()["students"][0][
        "id"
    ]
    updated = client.patch(
        f"/api/v1/class/students/{student_id}",
        json={"name": "赵小六", "gender": "女", "note": "学习委员"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "赵小六"
    assert updated.json()["gender"] == "女"
    assert updated.json()["note"] == "学习委员"


def test_class_data_is_scoped_to_owner(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二8班")
    class_id = classroom["id"]
    roster_content = _roster_xlsx([["20260801", "甲同学", "男", "", ""]])
    assert _upload_roster(client, "commit", roster_content, class_id).status_code == 200
    teacher_student_id = client.get(f"/api/v1/class/roster?class_id={class_id}").json()[
        "students"
    ][0]["id"]

    with session_factory() as db:
        other = User(
            username="other_teacher",
            display_name="其他教师",
            password_hash=hash_password("teacher123"),
        )
        db.add(other)
        db.commit()

    client.post("/api/v1/auth/logout")
    _login(client, "other_teacher", "teacher123")
    overview = client.get("/api/v1/class/overview").json()
    assert overview["classes"][0]["student_count"] == 0
    roster = client.get(f"/api/v1/class/roster?class_id={class_id}").json()
    assert roster["active_count"] == 0
    forbid = client.delete(f"/api/v1/class/students/{teacher_student_id}?confirm=true")
    assert forbid.status_code == 404


def test_fifty_students_seating_single_page_layout_swap_and_move(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二5班")
    class_id = classroom["id"]
    rows = [
        [
            f"202605{index:02d}",
            f"学生{index:02d}",
            "男" if index % 2 else "女",
            "",
            f"1380000{index:04d}",
        ]
        for index in range(1, 51)
    ]
    committed = _upload_roster(client, "commit", _roster_xlsx(rows), class_id)
    assert committed.status_code == 200
    assert committed.json()["created_count"] == 50

    seating = client.get(f"/api/v1/class/seating?class_id={class_id}").json()
    layout = seating["layout"]
    assert layout["cols"] == 8
    assert layout["rows"] == 7
    assert seating["student_count"] == 50
    assert seating["seat_count"] == 56
    assert seating["unseated_count"] == 0
    occupied = [cell for cell in seating["cells"] if cell["student"] is not None]
    assert len(occupied) == 50
    first = next(cell for cell in seating["cells"] if cell["row"] == 1 and cell["col"] == 1)
    second = next(cell for cell in seating["cells"] if cell["row"] == 1 and cell["col"] == 2)
    assert first["student"]["name"] == "学生01"
    assert second["student"]["name"] == "学生02"
    assert first["seat_label"] == "01"
    assert second["seat_label"] == "02"

    swapped = client.post(
        f"/api/v1/class/seating/move?class_id={class_id}",
        json={"source_row": 1, "source_col": 1, "target_row": 1, "target_col": 2},
    )
    assert swapped.status_code == 200, swapped.text
    swapped_cells = swapped.json()["cells"]
    assert next(c for c in swapped_cells if c["row"] == 1 and c["col"] == 1)["student"][
        "name"
    ] == "学生02"
    assert next(c for c in swapped_cells if c["row"] == 1 and c["col"] == 2)["student"][
        "name"
    ] == "学生01"
    assert swapped.json()["logs"][0]["action"] == "swap"
    assert "学生01 ↔ 学生02" in swapped.json()["logs"][0]["note"]

    moved = client.post(
        f"/api/v1/class/seating/move?class_id={class_id}",
        json={"source_row": 1, "source_col": 1, "target_row": 7, "target_col": 6},
    )
    assert moved.status_code == 200, moved.text
    moved_cells = moved.json()["cells"]
    assert next(c for c in moved_cells if c["row"] == 1 and c["col"] == 1)["student"] is None
    assert next(c for c in moved_cells if c["row"] == 7 and c["col"] == 6)["student"][
        "name"
    ] == "学生02"
    assert moved.json()["logs"][0]["action"] == "move"

    too_small = client.patch(
        f"/api/v1/class/seating/layout?class_id={class_id}",
        json={"rows": 4, "cols": 10},
    )
    assert too_small.status_code == 400
    assert "至少需要 50 个座位" in too_small.json()["detail"]

    bad_margin = client.patch(
        f"/api/v1/class/seating/layout?class_id={class_id}",
        json={"print_margin_mm": 8},
    )
    assert bad_margin.status_code in {400, 422}

    updated = client.patch(
        f"/api/v1/class/seating/layout?class_id={class_id}",
        json={
            "rows": 5,
            "cols": 10,
            "aisle_every": 3,
            "podium_position": "back",
            "show_student_no": True,
            "show_seat_no": False,
            "print_orientation": "portrait",
            "print_margin_mm": 12,
        },
    )
    assert updated.status_code == 200, updated.text
    updated_data = updated.json()
    assert updated_data["layout"] == {
        "rows": 5,
        "cols": 10,
        "aisle_every": 3,
        "podium_position": "back",
        "show_student_no": True,
        "show_seat_no": False,
        "print_orientation": "portrait",
        "print_margin_mm": 12,
    }
    assert updated_data["unseated_count"] == 0
    assert len([cell for cell in updated_data["cells"] if cell["student"] is not None]) == 50

    empty_source = client.post(
        f"/api/v1/class/seating/move?class_id={class_id}",
        json={"source_row": 6, "source_col": 1, "target_row": 1, "target_col": 1},
    )
    assert empty_source.status_code == 400
    assert "超出" in empty_source.json()["detail"]


def test_timeline_family_contacts_and_weekly_report(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二6班")
    class_id = classroom["id"]
    roster_content = _roster_xlsx(
        [
            ["20260601", "陈晨", "女", "", ""],
            ["20260602", "林溪", "男", "", ""],
        ]
    )
    assert _upload_roster(client, "commit", roster_content, class_id).status_code == 200
    students = client.get(f"/api/v1/class/roster?class_id={class_id}").json()["students"]
    chen = next(item for item in students if item["name"] == "陈晨")
    lin = next(item for item in students if item["name"] == "林溪")
    today = local_now().date()

    score_record = client.post(
        f"/api/v1/class/students/{chen['id']}/timeline",
        json={
            "record_type": "score",
            "occurred_on": today.isoformat(),
            "title": "数学月考",
            "content": "选择题稳定，解答题需注意步骤",
            "subject_name": "数学",
            "score": 92.5,
        },
    )
    assert score_record.status_code == 200, score_record.text
    score_id = score_record.json()["id"]
    behavior_record = client.post(
        f"/api/v1/class/students/{chen['id']}/timeline",
        json={
            "record_type": "behavior",
            "occurred_on": today.isoformat(),
            "title": "主动帮助同学讲题",
        },
    )
    assert behavior_record.status_code == 200

    timeline = client.get(f"/api/v1/class/students/{chen['id']}/timeline").json()
    assert timeline["student"]["seat_label"] is not None
    assert timeline["counts"] == {"score": 1, "behavior": 1}
    assert [item["title"] for item in timeline["items"]][0] == "主动帮助同学讲题"

    denied = client.delete(f"/api/v1/class/timeline/{score_id}")
    assert denied.status_code == 400
    deleted = client.delete(f"/api/v1/class/timeline/{score_id}?confirm=true")
    assert deleted.status_code == 200

    draft = client.post(
        f"/api/v1/class/family-contacts/draft?class_id={class_id}",
        json={
            "student_id": chen["id"],
            "channel": "phone",
            "topic": "期中备考",
            "content": "最近数学作业完成较好",
        },
    )
    assert draft.status_code == 200, draft.text
    draft_text = draft.json()["draft"]
    assert "陈晨家长您好" in draft_text
    assert "电话" in draft_text
    assert "期中备考" in draft_text
    assert "最近数学作业完成较好" in draft_text

    created_contact = client.post(
        f"/api/v1/class/family-contacts?class_id={class_id}",
        json={
            "student_id": chen["id"],
            "channel": "phone",
            "contact_date": today.isoformat(),
            "contact_person": "陈晨妈妈",
            "topic": "期中备考",
            "content": "沟通了数学复习安排",
            "draft": draft_text,
            "follow_up": "周五前反馈复习计划",
            "status": "recorded",
        },
    )
    assert created_contact.status_code == 200, created_contact.text
    contact_id = created_contact.json()["id"]

    updated_contact = client.patch(
        f"/api/v1/class/family-contacts/{contact_id}",
        json={"status": "recorded", "topic": "期中备考跟进"},
    )
    assert updated_contact.status_code == 200
    assert updated_contact.json()["topic"] == "期中备考跟进"

    contacts = client.get(f"/api/v1/class/family-contacts?class_id={class_id}").json()
    assert contacts["count"] == 1
    assert contacts["contacts"][0]["student_name"] == "陈晨"
    timeline_with_contact = client.get(
        f"/api/v1/class/students/{chen['id']}/timeline"
    ).json()
    assert any(
        item["source"] == "family_contact" and item["record_type"] == "communication"
        for item in timeline_with_contact["items"]
    )

    empty_report = client.get(
        f"/api/v1/class/weekly-report?class_id={class_id}&week_start={today.isoformat()}"
    ).json()
    assert empty_report["sections"][0]["summary"] == "本周暂无课表数据"

    _upload_grade_timetable(client, "高二6班")

    assignment_record = client.post(
        f"/api/v1/class/students/{lin['id']}/timeline",
        json={
            "record_type": "assignment",
            "occurred_on": today.isoformat(),
            "title": "函数专题练习",
            "content": "完成第 1-12 题",
        },
    )
    assert assignment_record.status_code == 200
    exam_record = client.post(
        f"/api/v1/class/students/{lin['id']}/timeline",
        json={
            "record_type": "exam",
            "occurred_on": today.isoformat(),
            "title": "周测",
            "content": "集合与函数",
            "score": 88,
        },
    )
    assert exam_record.status_code == 200

    report = client.get(
        f"/api/v1/class/weekly-report?class_id={class_id}&week_start={today.isoformat()}"
    )
    assert report.status_code == 200, report.text
    report_data = report.json()
    assert report_data["is_sufficient"] is True
    sections = {section["key"]: section for section in report_data["sections"]}
    assert sections["courses"]["count"] >= 12
    assert any("数学" in item for item in sections["courses"]["items"])
    assert sections["assignments_exams"]["count"] >= 2
    assert sections["contacts"]["count"] == 1
    assert "本周暂无" not in sections["assignments_exams"]["summary"]
    assert "本周记录不足" not in report_data["message"]

    saved = client.put(
        "/api/v1/class/weekly-report",
        json={
            "class_id": class_id,
            "week_start": report_data["week_start"],
            "title": "高二6班 本周班级周报（已编辑）",
            "content": report_data["default_content"] + "\n补充：下周进行函数单元测验。",
            "status": "final",
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["status"] == "final"
    saved_again = client.get(
        f"/api/v1/class/weekly-report?class_id={class_id}&week_start={report_data['week_start']}"
    ).json()
    assert saved_again["saved"]["title"] == "高二6班 本周班级周报（已编辑）"
    assert "补充：下周进行函数单元测验。" in saved_again["saved"]["content"]

    exported = client.get(
        f"/api/v1/class/weekly-report/export?class_id={class_id}&week_start={report_data['week_start']}"
    )
    assert exported.status_code == 200
    assert "text/plain" in exported.headers["content-type"]
    assert "attachment" in exported.headers["content-disposition"]
    assert "高二6班 本周班级周报（已编辑）" in exported.content.decode("utf-8")
    assert "补充：下周进行函数单元测验。" in exported.content.decode("utf-8")

    denied_contact = client.delete(f"/api/v1/class/family-contacts/{contact_id}")
    assert denied_contact.status_code == 400
    deleted_contact = client.delete(
        f"/api/v1/class/family-contacts/{contact_id}?confirm=true"
    )
    assert deleted_contact.status_code == 200
    assert client.get(f"/api/v1/class/family-contacts?class_id={class_id}").json()["count"] == 0
