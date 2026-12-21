"""教学模块测试：备课、作业、成绩、学情、打印、调代课与今日联动。"""

from __future__ import annotations

from datetime import timedelta
from io import BytesIO
from xml.sax.saxutils import escape
import zipfile

from fastapi.testclient import TestClient

from app.core.time import local_now
from app.models import SchoolClass, TimetableSlot, User
from app.services import timetable_service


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
    assert response.status_code == 200, response.text


def _create_class(client: TestClient, name: str = "高二4班") -> dict:
    response = client.post("/api/v1/class/classes", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()


def _upload_roster(
    client: TestClient,
    class_id: str,
    rows: list[list[str]],
) -> None:
    content = _build_xlsx(
        [
            (
                "学生名册",
                [
                    ["学号", "姓名", "性别", "备注"],
                    *rows,
                ],
            )
        ]
    )
    response = client.post(
        f"/api/v1/class/roster/commit?class_id={class_id}&filename=roster.xlsx",
        content=content,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        },
    )
    assert response.status_code == 200, response.text


def _create_base_class(client: TestClient, name: str = "高二4班") -> tuple[dict, list[dict]]:
    classroom = _create_class(client, name)
    _upload_roster(
        client,
        classroom["id"],
        [
            ["20260401", "张一", "男", ""],
            ["20260402", "李二", "女", ""],
            ["20260403", "王三", "男", ""],
        ],
    )
    roster = client.get(f"/api/v1/class/roster?class_id={classroom['id']}").json()
    return classroom, roster["students"]


def _upload_scores(
    client: TestClient,
    exam_id: str,
    action: str,
    rows: list[list[str]],
):
    content = _build_xlsx([("成绩表", [["学号", "姓名", "成绩"], *rows])])
    return client.post(
        f"/api/v1/teaching/exams/{exam_id}/scores/{action}?filename=scores.xlsx",
        content=content,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        },
    )


def test_lesson_prep_term_plan_and_resource_links(client: TestClient, teacher: User) -> None:
    _login(client)
    classroom, _students = _create_base_class(client)

    resource_a = client.post(
        "/api/v1/teaching/resources",
        json={
            "title": "函数单调性课件",
            "resource_type": "courseware",
            "subject_name": "数学",
            "grade_name": "高二",
            "description": "含图像动态演示",
            "tags": ["函数", "单调性", "函数"],
            "content": "通过图像观察单调区间。",
        },
    )
    assert resource_a.status_code == 200, resource_a.text
    resource_a_data = resource_a.json()
    assert resource_a_data["tags"] == ["函数", "单调性"]

    resource_b = client.post(
        "/api/v1/teaching/resources",
        json={
            "title": "函数单调性练习",
            "resource_type": "worksheet",
            "external_url": "https://example.com/worksheet",
        },
    )
    assert resource_b.status_code == 200, resource_b.text

    used = client.post(f"/api/v1/teaching/resources/{resource_a_data['id']}/use")
    assert used.status_code == 200
    assert used.json()["use_count"] == 1
    assert used.json()["last_used_at"] is not None

    term_item = client.post(
        "/api/v1/teaching/term-plan",
        json={
            "semester_label": "2026年秋季学期",
            "week_no": 5,
            "title": "函数与导数",
            "focus": "单调性、极值与最值",
            "start_date": "2026-09-28",
            "end_date": "2026-10-02",
        },
    )
    assert term_item.status_code == 200, term_item.text
    term_data = term_item.json()
    assert term_data["status"] == "planned"
    updated_term = client.patch(
        f"/api/v1/teaching/term-plan/{term_data['id']}",
        json={"status": "in_progress", "focus": "单调性与极值"},
    )
    assert updated_term.status_code == 200
    assert updated_term.json()["status"] == "in_progress"

    lesson = client.post(
        "/api/v1/teaching/lesson-plans",
        json={
            "title": "函数的单调性",
            "class_id": classroom["id"],
            "lesson_date": "2026-09-29",
            "objectives": "理解单调性定义，会用定义证明简单函数的单调性。",
            "key_points": "单调区间与定义法证明",
            "difficulties": "作差变形与符号判断",
            "procedure": "情境导入—图像观察—定义辨析—例题—变式",
            "board_design": "定义 / 图像 / 例题 / 易错点",
            "homework": "教材第 23 页 1—4 题",
            "weak_points": "作差后因式分解不彻底",
            "resource_ids": [resource_a_data["id"], resource_b.json()["id"]],
        },
    )
    assert lesson.status_code == 200, lesson.text
    lesson_data = lesson.json()
    assert lesson_data["resource_count"] == 2
    assert lesson_data["grade_name"] == "高二"

    detail = client.get(f"/api/v1/teaching/lesson-plans/{lesson_data['id']}")
    assert detail.status_code == 200
    detail_data = detail.json()
    assert [item["title"] for item in detail_data["resources"]] == [
        "函数单调性课件",
        "函数单调性练习",
    ]

    updated_lesson = client.patch(
        f"/api/v1/teaching/lesson-plans/{lesson_data['id']}",
        json={
            "status": "ready",
            "reflection": "图像引入效果好，定义证明需要再放慢。",
            "resource_ids": [resource_a_data["id"]],
        },
    )
    assert updated_lesson.status_code == 200
    assert updated_lesson.json()["status"] == "ready"
    assert updated_lesson.json()["resource_count"] == 1

    overview = client.get("/api/v1/teaching/overview").json()
    assert overview["lesson_plan_count"] == 1
    assert overview["lesson_plan_draft_count"] == 0
    assert overview["term_plan_count"] == 1
    assert overview["term_plan_open_count"] == 1
    assert overview["resource_count"] == 2
    assert overview["classes"][0]["student_count"] == 3


def test_assignments_validate_counts_and_layered_plan(client: TestClient, teacher: User) -> None:
    _login(client)
    classroom, _students = _create_base_class(client, "高二5班")

    created = client.post(
        "/api/v1/teaching/assignments",
        json={
            "class_id": classroom["id"],
            "title": "函数单调性分层练习",
            "description": "基础、提升、拓展三层",
            "assigned_on": "2026-09-29",
            "due_on": "2026-09-30",
            "submitted_count": 2,
            "graded_count": 1,
            "review_points": "重点讲评第 6 题",
            "layered_plan": "基础：教材 1—3；提升：变式 1—2；拓展：含参讨论",
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["total_students"] == 3
    assert data["submitted_rate"] == 66.7
    assert data["graded_rate"] == 33.3

    bad_grade = client.patch(
        f"/api/v1/teaching/assignments/{data['id']}",
        json={"graded_count": 3},
    )
    assert bad_grade.status_code == 400
    assert "已批改数量不能超过已提交数量" in bad_grade.json()["detail"]

    bad_submit = client.patch(
        f"/api/v1/teaching/assignments/{data['id']}",
        json={"submitted_count": 4},
    )
    assert bad_submit.status_code == 400
    assert "班级人数 3" in bad_submit.json()["detail"]

    updated = client.patch(
        f"/api/v1/teaching/assignments/{data['id']}",
        json={"submitted_count": 3, "graded_count": 3, "status": "reviewed"},
    )
    assert updated.status_code == 200
    assert updated.json()["submitted_rate"] == 100.0
    assert updated.json()["status"] == "reviewed"

    listing = client.get(
        f"/api/v1/teaching/assignments?class_id={classroom['id']}&status=reviewed"
    ).json()
    assert len(listing) == 1

    exam = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": classroom["id"],
            "name": "函数周测",
            "exam_date": "2026-09-29",
            "full_score": 100,
            "pass_score": 60,
        },
    )
    assert exam.status_code == 200
    weekly = client.get(
        f"/api/v1/class/weekly-report?class_id={classroom['id']}&week_start=2026-09-28"
    )
    assert weekly.status_code == 200, weekly.text
    sections = {item["key"]: item for item in weekly.json()["sections"]}
    assert sections["assignments_exams"]["count"] >= 2
    assert any("作业：函数单调性分层练习" in item for item in sections["assignments_exams"]["items"])
    assert any("考试：函数周测" in item for item in sections["assignments_exams"]["items"])
    assert "教学模块接入后" not in sections["assignments_exams"]["summary"]


def test_exam_score_import_keeps_missing_separate_from_zero(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom, _students = _create_base_class(client, "高二6班")
    exam = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": classroom["id"],
            "name": "10月月考",
            "exam_date": "2026-10-18",
            "full_score": 100,
            "pass_score": 60,
        },
    )
    assert exam.status_code == 200, exam.text
    exam_id = exam.json()["id"]

    preview = _upload_scores(
        client,
        exam_id,
        "preview",
        [
            ["20260401", "张一", "88"],
            ["20260402", "李二", "0"],
            ["20260403", "王三", "缺考"],
            ["20260499", "赵四", "95"],
        ],
    )
    assert preview.status_code == 200, preview.text
    preview_data = preview.json()
    assert preview_data["summary"]["total_rows"] == 4
    assert preview_data["summary"]["new_count"] == 2
    assert preview_data["summary"]["missing_count"] == 1
    assert preview_data["summary"]["error_count"] == 1
    assert preview_data["summary"]["importable_count"] == 3
    assert any("赵四" in issue and "未找到" in issue for issue in preview_data["issues"])
    missing_row = next(row for row in preview_data["rows"] if row["student_name"] == "王三")
    assert missing_row["status"] == "missing"
    assert missing_row["score"] is None
    zero_row = next(row for row in preview_data["rows"] if row["student_name"] == "李二")
    assert zero_row["score"] == 0

    committed = _upload_scores(
        client,
        exam_id,
        "commit",
        [
            ["20260401", "张一", "88"],
            ["20260402", "李二", "0"],
            ["20260403", "王三", "缺考"],
            ["20260499", "赵四", "95"],
        ],
    )
    assert committed.status_code == 200, committed.text
    commit_data = committed.json()
    assert commit_data["created_count"] == 3
    assert commit_data["failed_count"] == 1
    assert commit_data["recorded_count"] == 2
    assert commit_data["missing_count"] == 1

    detail = client.get(f"/api/v1/teaching/exams/{exam_id}")
    assert detail.status_code == 200
    detail_data = detail.json()
    assert detail_data["score_total"] == 3
    assert detail_data["recorded_count"] == 2
    assert detail_data["missing_count"] == 1
    assert detail_data["average"] == 44.0
    assert detail_data["highest"] == 88.0
    assert detail_data["lowest"] == 0.0
    assert detail_data["pass_rate"] == 50.0
    zero = next(item for item in detail_data["scores"] if item["student_name"] == "李二")
    missing = next(item for item in detail_data["scores"] if item["student_name"] == "王三")
    assert zero["score"] == 0 and zero["status"] == "recorded"
    assert missing["score"] is None and missing["status"] == "missing"

    filled = client.patch(
        f"/api/v1/teaching/exams/{exam_id}/scores/{missing['id']}",
        json={"score": 60},
    )
    assert filled.status_code == 200
    assert filled.json()["score"] == 60
    after = client.get(f"/api/v1/teaching/exams/{exam_id}").json()
    assert after["recorded_count"] == 3
    assert after["missing_count"] == 0
    assert after["average"] == 49.3

    too_high = client.patch(
        f"/api/v1/teaching/exams/{exam_id}/scores/{zero['id']}",
        json={"score": 120},
    )
    assert too_high.status_code == 400


def test_wrong_questions_and_class_student_learning_reports(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom, students = _create_base_class(client, "高二7班")
    exam = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": classroom["id"],
            "name": "函数单元测",
            "exam_date": "2026-10-20",
            "full_score": 100,
            "pass_score": 60,
        },
    ).json()
    exam_id = exam["id"]
    _upload_scores(
        client,
        exam_id,
        "commit",
        [
            ["20260401", "张一", "88"],
            ["20260402", "李二", "0"],
            ["20260403", "王三", "缺考"],
        ],
    )
    lesson = client.post(
        "/api/v1/teaching/lesson-plans",
        json={"title": "函数单调性", "class_id": classroom["id"]},
    ).json()

    wrong = client.post(
        "/api/v1/teaching/wrong-questions",
        json={
            "exam_id": exam_id,
            "class_id": classroom["id"],
            "lesson_plan_id": lesson["id"],
            "question_no": "18",
            "knowledge_point": "函数单调性证明",
            "question_type": "解答题",
            "wrong_count": 2,
            "total_count": 3,
            "difficulty": "hard",
            "note": "作差变形后未判断符号",
        },
    )
    assert wrong.status_code == 200, wrong.text
    wrong_data = wrong.json()
    assert wrong_data["wrong_rate"] == 66.7
    assert wrong_data["lesson_plan_title"] == "函数单调性"

    invalid_wrong = client.patch(
        f"/api/v1/teaching/wrong-questions/{wrong_data['id']}",
        json={"wrong_count": 4, "total_count": 3},
    )
    assert invalid_wrong.status_code == 400

    class_draft = client.post(
        "/api/v1/teaching/learning-reports/draft",
        json={"exam_id": exam_id, "scope": "class"},
    )
    assert class_draft.status_code == 200, class_draft.text
    class_text = class_draft.json()["content"]
    assert "未录入与 0 分分开统计" in class_text
    assert "函数单调性证明" in class_text
    assert "平均分 44.0 分" in class_text

    saved_class = client.post(
        "/api/v1/teaching/learning-reports",
        json={
            "exam_id": exam_id,
            "class_id": classroom["id"],
            "scope": "class",
            "title": class_draft.json()["title"],
            "content": class_text + "\n补充：周五进行错题重测。",
        },
    )
    assert saved_class.status_code == 200, saved_class.text
    assert saved_class.json()["scope"] == "class"

    zero_student = next(item for item in students if item["name"] == "李二")
    zero_draft = client.post(
        "/api/v1/teaching/learning-reports/draft",
        json={"exam_id": exam_id, "scope": "student", "student_id": zero_student["id"]},
    )
    assert zero_draft.status_code == 200
    assert "得分 0 分" in zero_draft.json()["content"]
    assert "尚未录入成绩" not in zero_draft.json()["content"]

    missing_student = next(item for item in students if item["name"] == "王三")
    missing_draft = client.post(
        "/api/v1/teaching/learning-reports/draft",
        json={
            "exam_id": exam_id,
            "scope": "student",
            "student_id": missing_student["id"],
        },
    )
    assert missing_draft.status_code == 200
    assert "尚未录入成绩" in missing_draft.json()["content"]
    saved_student = client.post(
        "/api/v1/teaching/learning-reports",
        json={
            "exam_id": exam_id,
            "class_id": classroom["id"],
            "student_id": missing_student["id"],
            "scope": "student",
            "title": missing_draft.json()["title"],
            "content": missing_draft.json()["content"],
        },
    )
    assert saved_student.status_code == 200
    reports = client.get(f"/api/v1/teaching/learning-reports?exam_id={exam_id}").json()
    assert len(reports) == 2

    lesson_detail = client.get(f"/api/v1/teaching/lesson-plans/{lesson['id']}").json()
    assert [item["knowledge_point"] for item in lesson_detail["wrong_questions"]] == [
        "函数单调性证明"
    ]


def test_print_document_orientation_answer_card_and_answer_page(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    created = client.post(
        "/api/v1/teaching/print-documents",
        json={
            "title": "高二数学周末练习",
            "doc_type": "exam",
            "subject_name": "数学",
            "class_name": "高二7班",
            "exam_date": "2026-10-24",
            "duration_minutes": 90,
            "orientation": "landscape",
            "margin_mm": 12,
            "header_text": "2026年秋季学期 · 数学练习",
            "footer_text": "第 1 页 / 共 1 页",
            "show_answer_card": True,
            "answer_card_content": "请用 2B 铅笔填涂选择题。",
            "show_answer_page": False,
            "answer_content": "1. A 2. B",
            "questions": [
                {
                    "number": "1",
                    "question_type": "choice",
                    "prompt": "函数 y=x² 的单调增区间是",
                    "score": 5,
                    "answer_space_mm": 0,
                    "options": ["A. (-∞,0)", "B. (0,+∞)"],
                },
                {
                    "number": "2",
                    "question_type": "fill",
                    "prompt": "若 f(x)=2x+1，则 f(2)=____。",
                    "score": 5,
                    "answer_space_mm": 10,
                },
                {
                    "number": "3",
                    "question_type": "solution",
                    "prompt": "证明函数 f(x)=1/x 在 (0,+∞) 上单调递减。",
                    "score": 12,
                    "answer_space_mm": 45,
                },
            ],
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["orientation"] == "landscape"
    assert data["margin_mm"] == 12
    assert data["show_answer_card"] is True
    assert data["answer_card_content"] == "请用 2B 铅笔填涂选择题。"
    assert data["show_answer_page"] is False
    assert data["question_count"] == 3
    assert data["total_score"] == 22.0

    updated = client.patch(
        f"/api/v1/teaching/print-documents/{data['id']}",
        json={
            "orientation": "portrait",
            "margin_mm": 15,
            "header_text": "更新后的页眉",
            "footer_text": "更新后的页脚",
            "show_answer_card": False,
            "show_answer_page": True,
            "answer_content": "1. B 2. 5 3. 略",
        },
    )
    assert updated.status_code == 200, updated.text
    updated_data = updated.json()
    assert updated_data["orientation"] == "portrait"
    assert updated_data["margin_mm"] == 15
    assert updated_data["header_text"] == "更新后的页眉"
    assert updated_data["footer_text"] == "更新后的页脚"
    assert updated_data["show_answer_card"] is False
    assert updated_data["show_answer_page"] is True
    assert updated_data["answer_content"] == "1. B 2. 5 3. 略"

    bad_margin = client.patch(
        f"/api/v1/teaching/print-documents/{data['id']}",
        json={"margin_mm": 5},
    )
    assert bad_margin.status_code in {400, 422}
    bad_orientation = client.post(
        "/api/v1/teaching/print-documents",
        json={"title": "错误方向", "orientation": "diagonal"},
    )
    assert bad_orientation.status_code == 422


def test_adjustments_require_confirmation_and_sync_today(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    classroom, _students = _create_base_class(client, "高二8班")
    today = local_now().date()
    weekday = today.isoweekday()

    with session_factory() as db:
        semester = timetable_service.ensure_default_semester(db)
        version = timetable_service.get_or_create_active_version(db, semester)
        db.flush()
        first_slot = TimetableSlot(
            version_id=version.id,
            semester_id=semester.id,
            class_id=classroom["id"],
            weekday=weekday,
            period_no=3,
            period_type="regular",
            display_order=3,
            start_time="09:00",
            end_time="09:40",
            subject_name="数学",
            teacher_name="测试教师",
            owner_user_id=teacher.id,
            room="教学楼 201",
            week_pattern="all",
        )
        second_slot = TimetableSlot(
            version_id=version.id,
            semester_id=semester.id,
            class_id=classroom["id"],
            weekday=weekday,
            period_no=4,
            period_type="regular",
            display_order=4,
            start_time="10:00",
            end_time="10:40",
            subject_name="数学",
            teacher_name="测试教师",
            owner_user_id=teacher.id,
            room="教学楼 201",
            week_pattern="all",
        )
        db.add_all([first_slot, second_slot])
        db.commit()
        first_id = first_slot.id
        second_id = second_slot.id

    before = client.get("/api/v1/timetable/today").json()
    assert {item["id"] for item in before["today_slots"]} >= {first_id, second_id}

    denied = client.post(
        "/api/v1/teaching/adjustments",
        json={
            "base_slot_id": first_id,
            "change_date": today.isoformat(),
            "change_type": "cancel",
            "confirmed": False,
        },
    )
    assert denied.status_code == 400
    assert "人工确认" in denied.json()["detail"]

    cancelled = client.post(
        "/api/v1/teaching/adjustments",
        json={
            "base_slot_id": first_id,
            "change_date": today.isoformat(),
            "change_type": "cancel",
            "reason": "学校统一活动",
            "confirmed": True,
        },
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["change_type_label"] == "停课"

    substituted = client.post(
        "/api/v1/teaching/adjustments",
        json={
            "base_slot_id": second_id,
            "change_date": today.isoformat(),
            "change_type": "substitute",
            "start_time": "11:00",
            "end_time": "11:40",
            "room": "实验楼 302",
            "reason": "临时调至第三节后",
            "confirmed": True,
        },
    )
    assert substituted.status_code == 200, substituted.text

    extra = client.post(
        "/api/v1/teaching/adjustments",
        json={
            "change_date": today.isoformat(),
            "change_type": "extra",
            "class_id": classroom["id"],
            "class_name": "高二8班",
            "subject_name": "物理",
            "start_time": "14:00",
            "end_time": "14:40",
            "room": "录播室",
            "reason": "代课",
            "confirmed": True,
        },
    )
    assert extra.status_code == 200, extra.text

    after = client.get("/api/v1/timetable/today").json()
    slots = after["today_slots"]
    assert first_id not in {item["id"] for item in slots}
    substituted_slot = next(item for item in slots if item["id"] == second_id)
    assert substituted_slot["start_time"] == "11:00"
    assert substituted_slot["is_adjusted"] is True
    assert substituted_slot["adjustment_type"] == "substitute"
    extra_slot = next(item for item in slots if item["adjustment_type"] == "extra")
    assert extra_slot["subject_name"] == "物理"
    assert extra_slot["class_name"] == "高二8班"
    assert extra_slot["start_time"] == "14:00"

    today_overview = client.get("/api/v1/today/overview").json()
    overview_slots = today_overview["timetable"]["today_slots"]
    assert first_id not in {item["id"] for item in overview_slots}
    assert any(item["subject_name"] == "物理" for item in overview_slots)
    assert today_overview["timetable"]["message"]

    listing = client.get(f"/api/v1/teaching/adjustments?change_date={today.isoformat()}").json()
    assert len(listing) == 3
    teaching_overview = client.get("/api/v1/teaching/overview").json()
    assert teaching_overview["today_adjustment_count"] == 3


def test_teaching_resources_are_scoped_to_owner(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    created = client.post(
        "/api/v1/teaching/resources",
        json={"title": "教师私有资源", "content": "仅本人可见"},
    )
    assert created.status_code == 200
    resource_id = created.json()["id"]

    with session_factory() as db:
        other = User(
            username="other_teacher",
            display_name="其他教师",
            password_hash=teacher.password_hash,
        )
        db.add(other)
        db.commit()

    client.post("/api/v1/auth/logout")
    _login(client, "other_teacher", "teacher123")
    assert client.get("/api/v1/teaching/resources").json() == []
    denied = client.patch(
        f"/api/v1/teaching/resources/{resource_id}",
        json={"title": "尝试修改"},
    )
    assert denied.status_code == 404
