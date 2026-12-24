"""S6 成长与总结：档案、提醒、活动图片、复盘、总结聚合与导出。"""

from __future__ import annotations

import base64
from dataclasses import replace
from datetime import date, timedelta
from io import BytesIO
import json
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import hash_password
from app.core.time import local_now
from app.models import User
from app.services import growth_service, summary_export


@pytest.fixture(autouse=True)
def _isolate_growth_files(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    settings = get_settings()
    isolated = replace(settings, data_dir=tmp_path / "growth-data")
    monkeypatch.setattr(growth_service, "get_settings", lambda: isolated)
    monkeypatch.setattr(summary_export, "_find_edge", lambda: None)


def _login(
    client: TestClient,
    username: str = "teacher",
    password: str = "teacher123",
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text


def _create_class(client: TestClient, name: str = "高二4班") -> dict:
    response = client.post(
        "/api/v1/class/classes",
        json={"name": name, "grade_name": "高二", "class_no": 4},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _png_bytes() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2nWQAAAAASUVORK5CYII="
    )


def test_growth_records_reminders_and_activity_images(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    today = local_now().date()

    issued = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "certificate",
            "title": "高中数学教师资格证",
            "issuer": "自治区教育厅",
            "issued_on": (today - timedelta(days=300)).isoformat(),
            "expires_on": (today + timedelta(days=20)).isoformat(),
            "certificate_no": "JS-2026-001",
            "verification_status": "verified",
            "evidence_summary": "证书原件保存在教师档案盒",
            "tags": ["资格证", "数学"],
        },
    )
    assert issued.status_code == 200, issued.text
    certificate = issued.json()
    assert certificate["record_type_label"] == "证书"
    assert certificate["verification_status_label"] == "已核验"
    assert certificate["days_to_expiry"] == 20
    assert certificate["is_expired"] is False

    training = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "training",
            "title": "2026 年暑期继续教育",
            "issuer": "市教师发展中心",
            "issued_on": today.isoformat(),
            "expires_on": (today + timedelta(days=75)).isoformat(),
            "credit_hours": 36,
        },
    )
    assert training.status_code == 200, training.text

    expired = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "certificate",
            "title": "普通话水平测试证书",
            "issued_on": (today - timedelta(days=400)).isoformat(),
            "expires_on": (today - timedelta(days=1)).isoformat(),
        },
    )
    assert expired.status_code == 200, expired.text

    invalid = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "honor",
            "title": "日期错误示例",
            "issued_on": today.isoformat(),
            "expires_on": (today - timedelta(days=1)).isoformat(),
        },
    )
    assert invalid.status_code == 400
    assert "到期日期不能早于取得日期" in invalid.json()["detail"]

    filtered = client.get("/api/v1/growth/records?record_type=training").json()
    assert [item["title"] for item in filtered] == ["2026 年暑期继续教育"]
    searched = client.get("/api/v1/growth/records?search=教师资格").json()
    assert [item["title"] for item in searched] == ["高中数学教师资格证"]

    patch = client.patch(
        f"/api/v1/growth/records/{certificate['id']}",
        json={"verification_status": "missing", "reminder_enabled": True},
    )
    assert patch.status_code == 200
    assert patch.json()["verification_status"] == "missing"

    reminders = client.get("/api/v1/growth/reminders")
    assert reminders.status_code == 200, reminders.text
    reminder_items = reminders.json()
    assert len(reminder_items) == 3
    by_title = {item["title"]: item for item in reminder_items}
    assert by_title["高中数学教师资格证"]["level"] == "urgent"
    assert by_title["高中数学教师资格证"]["kind"] == "certificate_expiry"
    assert by_title["2026 年暑期继续教育"]["level"] == "upcoming"
    assert by_title["2026 年暑期继续教育"]["kind"] == "continuing_education"
    assert by_title["普通话水平测试证书"]["level"] == "expired"

    notifications = client.get("/api/v1/notifications").json()["items"]
    growth_notifications = [item for item in notifications if item["source"] == "growth"]
    titles = {item["title"] for item in growth_notifications}
    assert any("高中数学教师资格证" in title for title in titles)
    assert any("普通话水平测试证书" in title for title in titles)
    assert not any("暑期继续教育" in title for title in titles)
    assert all(item["payload"].get("route") == "/growth?view=records" for item in growth_notifications)

    overview = client.get("/api/v1/growth/overview").json()
    assert overview["record_count"] == 3
    assert overview["certificate_count"] == 2
    assert overview["training_count"] == 1
    assert overview["pending_verification_count"] == 2
    assert overview["evidence_gap_count"] >= 1

    activity = client.post(
        "/api/v1/growth/activities",
        json={
            "title": "函数与生活主题班会",
            "activity_type": "theme_class",
            "role": "组织者",
            "activity_date": today.isoformat(),
            "location": "高二4班教室",
            "participant_scope": "全班学生",
            "description": "围绕函数模型在生活中的应用开展讨论。",
            "outcome": "学生完成 3 组情境建模展示。",
            "tags": ["班会", "函数"],
        },
    )
    assert activity.status_code == 200, activity.text
    activity_data = activity.json()
    assert activity_data["activity_type_label"] == "主题班会"
    assert activity_data["role"] == "组织者"

    image_content = _png_bytes()
    uploaded = client.post(
        f"/api/v1/growth/activities/{activity_data['id']}/images"
        "?filename=scene.png&caption=%E7%8F%AD%E4%BC%9A%E7%8E%B0%E5%9C%BA",
        content=image_content,
        headers={"Content-Type": "image/png"},
    )
    assert uploaded.status_code == 200, uploaded.text
    image = uploaded.json()
    assert image["filename"] == "scene.png"
    assert image["caption"] == "班会现场"
    assert image["size_bytes"] == len(image_content)
    assert image["url"].startswith("/api/v1/growth/activities/")

    detail = client.get("/api/v1/growth/activities").json()
    assert detail[0]["image_count"] == 1
    assert detail[0]["images"][0]["id"] == image["id"]

    file_response = client.get(image["url"])
    assert file_response.status_code == 200
    assert file_response.headers["content-type"].startswith("image/png")
    assert file_response.content == image_content

    deleted_image = client.delete(
        f"/api/v1/growth/activities/{activity_data['id']}/images/{image['id']}"
    )
    assert deleted_image.status_code == 200
    assert client.get(image["url"]).status_code == 404

    second = client.post(
        f"/api/v1/growth/activities/{activity_data['id']}/images?filename=after.png",
        content=image_content,
        headers={"Content-Type": "image/png"},
    )
    assert second.status_code == 200
    deleted_activity = client.delete(f"/api/v1/growth/activities/{activity_data['id']}")
    assert deleted_activity.status_code == 200
    assert client.get("/api/v1/growth/activities").json() == []
    assert client.get(second.json()["url"]).status_code == 404


def test_reflection_is_lightweight_and_optional(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    classroom = _create_class(client, "高二5班")
    lesson = client.post(
        "/api/v1/teaching/lesson-plans",
        json={"title": "函数的单调性", "class_id": classroom["id"]},
    )
    assert lesson.status_code == 200, lesson.text
    lesson_data = lesson.json()

    empty = client.post("/api/v1/growth/reflections", json={})
    assert empty.status_code == 400
    assert "至少填写" in empty.json()["detail"]

    created = client.post(
        "/api/v1/growth/reflections",
        json={
            "class_id": classroom["id"],
            "lesson_plan_id": lesson_data["id"],
            "smooth": "图像引入后学生能主动说出单调区间。",
            "blocker": "定义证明中的作差变形仍有个别学生卡住。",
            "next_adjustment": "下节课先安排 5 分钟作差变形小练。",
        },
    )
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["class_name"] == classroom["name"]
    assert record["lesson_title"] == "函数的单调性"

    updated = client.patch(
        f"/api/v1/growth/reflections/{record['id']}",
        json={"next_adjustment": "增加一组分层变式，课后面批 3 名学生。"},
    )
    assert updated.status_code == 200
    assert "课后面批" in updated.json()["next_adjustment"]

    listing = client.get("/api/v1/growth/reflections").json()
    assert len(listing) == 1
    assert client.delete(f"/api/v1/growth/reflections/{record['id']}").status_code == 200
    assert client.get("/api/v1/growth/reflections").json() == []


def test_monthly_and_yearly_summaries_use_raw_records_and_evidence(
    client: TestClient,
    teacher: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _login(client)
    today = local_now().date()
    classroom = _create_class(client, "高二6班")

    lesson = client.post(
        "/api/v1/teaching/lesson-plans",
        json={
            "title": "函数的奇偶性",
            "class_id": classroom["id"],
            "lesson_date": today.isoformat(),
            "key_points": "定义域关于原点对称与图像特征",
            "reflection": "定义辨析需要增加反例。",
        },
    )
    assert lesson.status_code == 200, lesson.text
    assignment = client.post(
        "/api/v1/teaching/assignments",
        json={
            "class_id": classroom["id"],
            "title": "函数奇偶性分层练习",
            "assigned_on": today.isoformat(),
            "submitted_count": 2,
            "graded_count": 1,
        },
    )
    assert assignment.status_code == 200, assignment.text
    record = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "open_class",
            "title": "校级函数单元公开课",
            "issued_on": today.isoformat(),
            "issuer": "教务处",
            "evidence_summary": "公开课教案与听课记录已归档",
            "verification_status": "verified",
        },
    )
    assert record.status_code == 200, record.text
    activity = client.post(
        "/api/v1/growth/activities",
        json={
            "title": "数学文化节班级展示",
            "activity_type": "practice",
            "activity_date": today.isoformat(),
            "role": "指导教师",
            "outcome": "完成数学建模展板展示",
        },
    )
    assert activity.status_code == 200, activity.text
    reflection = client.post(
        "/api/v1/growth/reflections",
        json={
            "class_id": classroom["id"],
            "lesson_title": "函数的奇偶性",
            "reflection_date": today.isoformat(),
            "smooth": "反例讨论充分。",
            "next_adjustment": "增加奇偶性判断的分层练习。",
        },
    )
    assert reflection.status_code == 200, reflection.text

    other_month = 6 if today.month != 6 else 3
    other_date = date(today.year, other_month, 15)
    other_record = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "research",
            "title": "年度跨月课题：函数单元作业设计",
            "issued_on": other_date.isoformat(),
            "verification_status": "verified",
        },
    )
    assert other_record.status_code == 200, other_record.text

    month_response = client.post(
        "/api/v1/growth/summaries",
        json={"period_type": "month", "period_start": today.isoformat()},
    )
    assert month_response.status_code == 200, month_response.text
    month = month_response.json()
    assert len(month["sections"]) == 8
    assert [item["section_key"] for item in month["sections"]] == [
        "overview",
        "teaching",
        "classroom",
        "professional",
        "achievements",
        "statistics",
        "next_plan",
        "evidence",
    ]
    assert month["is_sufficient"] is True
    assert month["source_count"] >= 5
    assert "真实记录" in month["message"]
    assert month["status"] == "draft"
    assert month["version_no"] == 1
    assert len(month["versions"]) == 1

    all_evidence = [
        evidence
        for section in month["sections"]
        for evidence in section["evidence"]
    ]
    assert all_evidence
    assert all(item["source_type"] and item["source_id"] and item["route"] for item in all_evidence)
    assert any(item["source_type"] == "lesson_plan" for item in all_evidence)
    assert any(item["source_type"] == "assignment" for item in all_evidence)
    assert any(item["source_type"] == "growth_record" for item in all_evidence)
    assert any(item["source_type"] == "education_activity" for item in all_evidence)
    assert any(item["source_type"] == "after_class_reflection" for item in all_evidence)
    assert not any("年度跨月课题" in item["title"] for item in all_evidence)
    assert any(item["route"] == "/growth?view=activities" for item in all_evidence)

    overview_section = next(section for section in month["sections"] if section["section_key"] == "overview")
    updated = client.patch(
        f"/api/v1/growth/summaries/{month['id']}",
        json={
            "status": "final",
            "version_note": "教师审定并补充概览",
            "sections": [
                {
                    "section_key": "overview",
                    "content": overview_section["content"] + "\n手动补充：本月完成 5 项重点记录。",
                }
            ],
        },
    )
    assert updated.status_code == 200, updated.text
    updated_data = updated.json()
    assert updated_data["version_no"] == 2
    assert updated_data["status_label"] == "已定稿"
    assert len(updated_data["versions"]) == 2
    updated_overview = next(
        section for section in updated_data["sections"] if section["section_key"] == "overview"
    )
    assert updated_overview["source_kind"] == "manual"
    assert "手动补充" in updated_overview["content"]

    year_response = client.post(
        "/api/v1/growth/summaries",
        json={"period_type": "year", "period_start": date(today.year, 1, 1).isoformat()},
    )
    assert year_response.status_code == 200, year_response.text
    year = year_response.json()
    assert year["period_type_label"] == "年度"
    assert year["source_count"] >= month["source_count"] + 1
    year_titles = {
        evidence["title"]
        for section in year["sections"]
        for evidence in section["evidence"]
    }
    assert any("年度跨月课题" in title for title in year_titles)
    assert any("函数的奇偶性" in title for title in year_titles)

    empty_response = client.post(
        "/api/v1/growth/summaries",
        json={"period_type": "month", "period_start": "2020-01-01"},
    )
    assert empty_response.status_code == 200, empty_response.text
    empty = empty_response.json()
    assert empty["is_sufficient"] is False
    assert empty["source_count"] == 0
    assert "本期记录不足" in empty["message"]
    empty_overview = next(
        section for section in empty["sections"] if section["section_key"] == "overview"
    )
    assert "本期记录不足" in empty_overview["content"]
    assert "不补充推测" in empty_overview["content"]
    empty_titles = {
        evidence["title"]
        for section in empty["sections"]
        for evidence in section["evidence"]
    }
    assert not any("函数的奇偶性" in title for title in empty_titles)

    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    overview = client.get("/api/v1/growth/overview").json()
    assert overview["ai_available"] is False
    polish_disabled = client.post(f"/api/v1/growth/summaries/{month['id']}/polish")
    assert polish_disabled.status_code == 400
    assert "DeepSeek" in polish_disabled.json()["detail"]

    docx_response = client.get(
        f"/api/v1/growth/summaries/{month['id']}/export?format=docx"
    )
    assert docx_response.status_code == 200, docx_response.text
    assert docx_response.content.startswith(b"PK")
    assert "wordprocessingml" in docx_response.headers["content-type"]
    assert "filename*=" in docx_response.headers["content-disposition"].lower()
    with ZipFile(BytesIO(docx_response.content)) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    assert month["title"] in document_xml
    assert "来源与证据" in document_xml
    assert "手动补充" in document_xml

    pdf_response = client.get(
        f"/api/v1/growth/summaries/{month['id']}/export?format=pdf"
    )
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.content.startswith(b"%PDF-")
    assert len(pdf_response.content) > 1000
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert "filename*=" in pdf_response.headers["content-disposition"].lower()

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self) -> bytes:
            payload = {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"sections": {"overview": "AI 润色后的概览，仅整理既有事实。"}},
                                ensure_ascii=False,
                            )
                        }
                    }
                ]
            }
            return json.dumps(payload, ensure_ascii=False).encode("utf-8")

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setattr(
        growth_service.urllib_request,
        "urlopen",
        lambda _request, timeout=0: FakeResponse(),
    )
    ai_response = client.post(f"/api/v1/growth/summaries/{month['id']}/polish")
    assert ai_response.status_code == 200, ai_response.text
    ai_data = ai_response.json()
    assert "审定" in ai_data["message"]
    ai_detail = ai_data["detail"]
    assert ai_detail["ai_polished"] is True
    assert ai_detail["use_ai"] is True
    assert ai_detail["version_no"] == 3
    ai_overview = next(
        section for section in ai_detail["sections"] if section["section_key"] == "overview"
    )
    assert ai_overview["source_kind"] == "ai"
    assert ai_overview["ai_draft"] is True
    assert "AI 润色后的概览" in ai_overview["content"]

    summaries = client.get("/api/v1/growth/summaries").json()
    assert len(summaries) >= 3
    detail = client.get(f"/api/v1/growth/summaries/{month['id']}")
    assert detail.status_code == 200
    assert detail.json()["version_no"] == 3


def test_growth_data_is_scoped_to_owner(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    today = local_now().date()
    record = client.post(
        "/api/v1/growth/records",
        json={
            "record_type": "honor",
            "title": "教师私有荣誉",
            "issued_on": today.isoformat(),
        },
    )
    assert record.status_code == 200
    activity = client.post(
        "/api/v1/growth/activities",
        json={"title": "教师私有活动", "activity_date": today.isoformat()},
    )
    assert activity.status_code == 200
    image = client.post(
        f"/api/v1/growth/activities/{activity.json()['id']}/images?filename=private.png",
        content=_png_bytes(),
        headers={"Content-Type": "image/png"},
    )
    assert image.status_code == 200
    summary = client.post(
        "/api/v1/growth/summaries",
        json={"period_type": "month", "period_start": today.isoformat()},
    )
    assert summary.status_code == 200
    summary_id = summary.json()["id"]

    with session_factory() as db:
        other = User(
            username="other_growth_teacher",
            display_name="其他教师",
            password_hash=hash_password("teacher123"),
        )
        db.add(other)
        db.commit()

    assert client.post("/api/v1/auth/logout").status_code in {200, 204}
    _login(client, "other_growth_teacher", "teacher123")

    assert client.get("/api/v1/growth/records").json() == []
    assert client.get("/api/v1/growth/activities").json() == []
    assert client.get("/api/v1/growth/reflections").json() == []
    assert client.get("/api/v1/growth/summaries").json() == []
    overview = client.get("/api/v1/growth/overview").json()
    assert overview["record_count"] == 0
    assert overview["activity_count"] == 0
    assert overview["summary_count"] == 0
    assert client.get(f"/api/v1/growth/summaries/{summary_id}").status_code == 404
    assert (
        client.patch(
            f"/api/v1/growth/summaries/{summary_id}",
            json={"title": "越权修改"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/growth/summaries/{summary_id}").status_code == 404
    assert client.get(image.json()["url"]).status_code == 404
    denied_image = client.post(
        f"/api/v1/growth/activities/{activity.json()['id']}/images?filename=denied.png",
        content=_png_bytes(),
        headers={"Content-Type": "image/png"},
    )
    assert denied_image.status_code == 404
