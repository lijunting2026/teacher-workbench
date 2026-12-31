"""S7 申报材料包：项目、板块、标准、材料、缺口、快照、预览与导出。"""

from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.models import User
from app.services import application_export


@pytest.fixture(autouse=True)
def _no_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(application_export, "_find_edge", lambda: None)


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert response.status_code == 200, response.text


def _create_project(client: TestClient, **overrides) -> dict:
    payload = {
        "name": "2026年高级教师职称申报",
        "project_type": "title",
        "cutoff_date": "2027-01-15",
        "applicant_name": "李老师",
        "notes": "以当年正式通知为准",
    }
    payload.update(overrides)
    response = client.post("/api/v1/application/projects", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _create_criterion(client: TestClient, project_id: str, **overrides) -> dict:
    payload = {
        "criterion_code": "C1",
        "category": "教学工作量",
        "title": "近五年年均教学工作量达标",
        "requirement_text": "近五年年均课时量达到规定要求。",
        "hard_requirement": True,
        "source_title": "桂人社规〔2025〕2号",
        "source_locator": "附件 1 第 3 页",
    }
    payload.update(overrides)
    response = client.post(
        f"/api/v1/application/projects/{project_id}/criteria",
        json=payload,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_application_project_defaults_and_overview(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    overview = client.get("/api/v1/application/overview").json()
    assert overview["project_count"] == 0
    assert overview["current_project"] is None

    detail = _create_project(client)
    assert detail["name"] == "2026年高级教师职称申报"
    assert detail["project_type_label"] == "职称申报"
    assert detail["status"] == "draft"
    assert detail["completeness_percent"] is None
    assert detail["metrics"]["criteria_count"] == 0
    assert "辅助参考" in detail["metrics"]["message"]
    assert "不自动判定" in detail["metrics"]["message"]

    section_types = [item["section_type"] for item in detail["sections"]]
    assert section_types == ["cover", "toc", "checklist", "profile", "summary", "appendix"]
    assert [item["title"] for item in detail["sections"]][:3] == ["封面", "目录", "材料清单"]
    assert all(item["enabled"] for item in detail["sections"])

    overview = client.get("/api/v1/application/overview").json()
    assert overview["project_count"] == 1
    assert overview["active_project_count"] == 1
    assert overview["current_project"]["id"] == detail["id"]

    updated = client.patch(
        f"/api/v1/application/projects/{detail['id']}",
        json={"name": "2026年高级教师职称申报（修订）", "cutoff_date": "2027-02-01"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "2026年高级教师职称申报（修订）"

    archived = client.patch(
        f"/api/v1/application/projects/{detail['id']}",
        json={"status": "archived"},
    )
    assert archived.status_code == 200
    assert archived.json()["status_label"] == "已归档"


def test_application_gap_and_completeness_flow(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    project = _create_project(client)
    project_id = project["id"]

    criterion = _create_criterion(client, project_id)
    assert criterion["source_title"] == "桂人社规〔2025〕2号"
    assert criterion["source_locator"] == "附件 1 第 3 页"
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["completeness_percent"] == 0
    assert detail["open_gap_count"] == 1
    assert detail["metrics"]["blocking_open_gap_count"] == 1
    assert len(detail["gaps"]) == 1
    gap = detail["gaps"][0]
    assert gap["gap_type"] == "missing"
    assert gap["source"] == "auto"
    assert gap["severity"] == "blocking"
    assert gap["criterion_title"] == criterion["title"]

    material_response = client.post(
        f"/api/v1/application/projects/{project_id}/materials",
        json={
            "criterion_id": criterion["id"],
            "title": "近五年教学工作量证明",
            "material_type": "certificate",
            "description": "教务处盖章",
            "evidence_date": "2026-09-01",
            "source_note": "教务处档案室",
        },
    )
    assert material_response.status_code == 200, material_response.text
    material = material_response.json()
    assert material["criterion_title"] == criterion["title"]
    assert material["material_type_label"] == "证书"

    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["completeness_percent"] == 100
    assert detail["open_gap_count"] == 0
    assert detail["metrics"]["covered_criteria_count"] == 1
    assert detail["gaps"][0]["status"] == "resolved"
    assert detail["gaps"][0]["resolved_at"] is not None

    # 取消纳入：缺口自动重新打开，完整度回落
    client.patch(f"/api/v1/application/materials/{material['id']}", json={"included": False})
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["completeness_percent"] == 0
    assert detail["open_gap_count"] == 1
    assert detail["metrics"]["included_material_count"] == 0

    # 重新纳入但缺日期：提示补日期
    client.patch(
        f"/api/v1/application/materials/{material['id']}",
        json={"included": True, "evidence_date": None},
    )
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["completeness_percent"] == 100
    gap_types = [item["gap_type"] for item in detail["gaps"] if item["status"] == "open"]
    assert gap_types == ["date_unverified"]

    # 补上日期：自动缺口关闭
    client.patch(
        f"/api/v1/application/materials/{material['id']}",
        json={"evidence_date": "2026-09-01"},
    )
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["open_gap_count"] == 0

    # 第二条标准未覆盖：完整度 50%
    criterion_two = _create_criterion(
        client,
        project_id,
        criterion_code="C2",
        title="近五年班主任年限",
        hard_requirement=False,
        source_title="",
        source_locator="",
    )
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["completeness_percent"] == 50
    assert detail["metrics"]["criteria_count"] == 2
    assert detail["metrics"]["covered_criteria_count"] == 1
    assert detail["open_gap_count"] == 1
    warning_gap = next(
        item
        for item in detail["gaps"]
        if item["status"] == "open" and item["criterion_id"] == criterion_two["id"]
    )
    assert warning_gap["severity"] == "warning"

    # 手动缺口可忽略，删除标准后其自动缺口一并清理
    manual = client.post(
        f"/api/v1/application/projects/{project_id}/gaps",
        json={
            "title": "继续教育学时证明待补",
            "gap_type": "unclear",
            "severity": "info",
            "detail": "学时尚未刷完",
            "suggested_action": "寒假前完成培训",
            "due_date": "2027-01-01",
        },
    )
    assert manual.status_code == 200, manual.text
    manual_gap = manual.json()
    assert manual_gap["source"] == "manual"
    ignored = client.patch(
        f"/api/v1/application/gaps/{manual_gap['id']}",
        json={"status": "ignored"},
    )
    assert ignored.status_code == 200
    assert ignored.json()["status_label"] == "已忽略"

    deleted = client.delete(f"/api/v1/application/criteria/{criterion_two['id']}")
    assert deleted.status_code == 200
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert all(item["criterion_id"] != criterion_two["id"] for item in detail["gaps"])
    assert detail["completeness_percent"] == 100


def test_application_sections_materials_and_duplicate(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    project = _create_project(client)
    project_id = project["id"]

    profile = next(item for item in project["sections"] if item["section_type"] == "profile")
    summary = next(item for item in project["sections"] if item["section_type"] == "summary")
    updated = client.patch(
        f"/api/v1/application/sections/{profile['id']}",
        json={"content": "李老师，高中数学一级教师，从教十二年。"},
    )
    assert updated.status_code == 200
    assert updated.json()["content"].startswith("李老师")
    client.patch(
        f"/api/v1/application/sections/{summary['id']}",
        json={"content": "- 完成高三数学教学工作\n- 主持校级课题一项"},
    )

    custom = client.post(
        f"/api/v1/application/projects/{project_id}/sections",
        json={"section_type": "custom", "title": "教研成果", "content": "发表论文一篇"},
    )
    assert custom.status_code == 200, custom.text
    custom_section = custom.json()
    assert custom_section["sort_order"] == 6

    order = [profile["id"], summary["id"]] + [
        item["id"]
        for item in project["sections"]
        if item["id"] not in {profile["id"], summary["id"]}
    ] + [custom_section["id"]]
    reordered = client.post(
        f"/api/v1/application/projects/{project_id}/sections/reorder",
        json={"section_ids": order},
    )
    assert reordered.status_code == 200
    new_order = [item["id"] for item in reordered.json()["sections"]]
    assert new_order[:2] == [profile["id"], summary["id"]]

    criterion = _create_criterion(client, project_id)
    material = client.post(
        f"/api/v1/application/projects/{project_id}/materials",
        json={
            "criterion_id": criterion["id"],
            "section_id": profile["id"],
            "title": "工作量证明",
            "material_type": "certificate",
            "evidence_date": "2026-09-01",
        },
    ).json()
    assert material["section_title"] == "个人简介"

    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["metrics"]["section_filled_count"] == 3
    assert detail["materials"][0]["section_title"] == "个人简介"

    # 复制项目：板块、标准、材料一并复制，缺口重新计算
    duplicate = client.post(f"/api/v1/application/projects/{project_id}/duplicate")
    assert duplicate.status_code == 200, duplicate.text
    copy = duplicate.json()
    assert copy["name"].endswith("（副本）")
    assert copy["id"] != project_id
    assert len(copy["criteria"]) == 1
    assert len(copy["materials"]) == 1
    assert copy["materials"][0]["criterion_id"] == copy["criteria"][0]["id"]
    assert copy["metrics"]["completeness_percent"] == 100
    assert copy["status"] == "draft"

    # 删除自定义板块：材料保留，关联板块清空
    deleted_section = client.delete(f"/api/v1/application/sections/{custom_section['id']}")
    assert deleted_section.status_code == 200
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert len(detail["sections"]) == 6

    deleted_material = client.delete(f"/api/v1/application/materials/{material['id']}")
    assert deleted_material.status_code == 200
    detail = client.get(f"/api/v1/application/projects/{project_id}").json()
    assert detail["materials"] == []
    assert detail["open_gap_count"] == 1

    deleted_project = client.delete(f"/api/v1/application/projects/{copy['id']}")
    assert deleted_project.status_code == 200
    assert client.get(f"/api/v1/application/projects/{copy['id']}").status_code == 404


def test_application_snapshot_restore_and_export(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    project = _create_project(client)
    project_id = project["id"]
    criterion = _create_criterion(client, project_id)
    client.post(
        f"/api/v1/application/projects/{project_id}/materials",
        json={
            "criterion_id": criterion["id"],
            "title": "教学工作量证明",
            "material_type": "certificate",
            "evidence_date": "2026-09-01",
        },
    )
    profile = next(item for item in project["sections"] if item["section_type"] == "profile")
    client.patch(
        f"/api/v1/application/sections/{profile['id']}",
        json={"content": "第一版个人简介"},
    )
    summary = next(item for item in project["sections"] if item["section_type"] == "summary")
    client.patch(
        f"/api/v1/application/sections/{summary['id']}",
        json={"content": "第一版工作总结"},
    )

    snapshot_response = client.post(
        f"/api/v1/application/projects/{project_id}/snapshots",
        json={"label": "第一版"},
    )
    assert snapshot_response.status_code == 200, snapshot_response.text
    snapshot = snapshot_response.json()
    assert snapshot["version"] == 1
    assert snapshot["label"] == "第一版"
    assert snapshot["completeness_percent"] == 100
    assert snapshot["trigger"] == "manual"

    # 修改项目内容后再恢复
    client.patch(
        f"/api/v1/application/projects/{project_id}",
        json={"name": "被修改后的名称"},
    )
    client.patch(
        f"/api/v1/application/sections/{profile['id']}",
        json={"content": "第二版个人简介"},
    )
    client.delete(f"/api/v1/application/materials/{client.get(f'/api/v1/application/projects/{project_id}').json()['materials'][0]['id']}")
    second = client.post(
        f"/api/v1/application/projects/{project_id}/snapshots",
        json={"label": "第二版"},
    )
    assert second.status_code == 200
    assert second.json()["version"] == 2

    restored = client.post(
        f"/api/v1/application/projects/{project_id}/snapshots/{snapshot['id']}/restore"
    )
    assert restored.status_code == 200, restored.text
    data = restored.json()
    assert data["name"] == "2026年高级教师职称申报"
    profile_after = next(item for item in data["sections"] if item["section_type"] == "profile")
    assert profile_after["content"] == "第一版个人简介"
    assert len(data["materials"]) == 1
    assert data["completeness_percent"] == 100

    # 目录页码与正文起始页一致
    preview = client.get(f"/api/v1/application/projects/{project_id}/preview")
    assert preview.status_code == 200, preview.text
    preview_data = preview.json()
    assert preview_data["page_count"] >= 4
    toc_entries = {item["title"]: item["page_no"] for item in preview_data["toc"]}
    for title in ("材料清单", "个人简介", "工作总结", "附件页"):
        assert title in toc_entries
        page_no = toc_entries[title]
        page = next(item for item in preview_data["pages"] if item["page_no"] == page_no)
        assert page["title"] == title
        assert page["section_type"] != "toc"
    toc_page = next(item for item in preview_data["pages"] if item["section_type"] == "toc")
    assert any(
        f"个人简介 …… {toc_entries['个人简介']}" == line for line in toc_page["lines"]
    )
    assert preview_data["pages"][0]["page_no"] == 1
    assert [item["page_no"] for item in preview_data["pages"]] == list(
        range(1, preview_data["page_count"] + 1)
    )

    # 导出 DOCX：包含正文、页脚页码域与目录点线
    docx_response = client.get(
        f"/api/v1/application/projects/{project_id}/export?format=docx"
    )
    assert docx_response.status_code == 200, docx_response.text
    assert docx_response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    with ZipFile(BytesIO(docx_response.content)) as archive:
        names = set(archive.namelist())
        assert "word/document.xml" in names
        assert "word/footer1.xml" in names
        document_xml = archive.read("word/document.xml").decode("utf-8")
        footer_xml = archive.read("word/footer1.xml").decode("utf-8")
    assert "第一版个人简介" in document_xml
    assert 'w:leader="dot"' in document_xml
    assert f">{toc_entries['个人简介']}<" in document_xml
    assert "PAGE" in footer_xml
    assert "NUMPAGES" in footer_xml
    assert 'w:type="page"' in document_xml

    # 导出 PDF（降级内置生成器）
    pdf_response = client.get(f"/api/v1/application/projects/{project_id}/export?format=pdf")
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-")

    # 导出时自动生成快照（同内容不重复追加）
    snapshots = client.get(f"/api/v1/application/projects/{project_id}/snapshots").json()
    export_snapshots = [item for item in snapshots if item["trigger"] == "export"]
    assert len(export_snapshots) == 1
    before_count = len(snapshots)
    client.get(f"/api/v1/application/projects/{project_id}/export?format=pdf")
    snapshots_after = client.get(f"/api/v1/application/projects/{project_id}/snapshots").json()
    assert len(snapshots_after) == before_count

    bad_format = client.get(f"/api/v1/application/projects/{project_id}/export?format=txt")
    assert bad_format.status_code == 400


def test_application_page_breaks_when_toc_entries_many(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    project = _create_project(client)
    project_id = project["id"]
    for index in range(24):
        response = client.post(
            f"/api/v1/application/projects/{project_id}/sections",
            json={
                "section_type": "custom",
                "title": f"补充板块 {index + 1}",
                "content": "内容",
            },
        )
        assert response.status_code == 200

    preview = client.get(f"/api/v1/application/projects/{project_id}/preview").json()
    toc_pages = [item for item in preview["pages"] if item["section_type"] == "toc"]
    assert len(toc_pages) == 2
    assert len(preview["toc"]) == 24 + 4
    for entry in preview["toc"]:
        page = next(item for item in preview["pages"] if item["page_no"] == entry["page_no"])
        assert page["title"] == entry["title"]
        assert page["section_type"] != "toc"
