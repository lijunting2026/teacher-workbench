"""S9-2 批改台与导入接口测试：待确认队列、人工复核、导入成绩与作业。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models import SchoolClass, Student, User


def _login(client: TestClient, username: str = "teacher", password: str = "teacher123") -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text


def _seed_class_and_students(
    session_factory,
    teacher: User,
) -> tuple[str, dict[str, str]]:
    with session_factory() as db:
        school_class = SchoolClass(grade_name="高二", name="高二4班", class_no=4)
        db.add(school_class)
        db.flush()
        names = [("20260401", "张一"), ("20260402", "李二"), ("20260403", "王三")]
        students = [
            Student(
                owner_id=teacher.id,
                class_id=school_class.id,
                student_no=student_no,
                name=name,
            )
            for student_no, name in names
        ]
        db.add_all(students)
        db.commit()
        return school_class.id, {student.name: student.id for student in students}


def _create_exam(client: TestClient, class_id: str, *, full_score: float = 15) -> dict:
    response = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": "10月月考",
            "exam_date": "2026-10-20",
            "full_score": full_score,
            "pass_score": full_score * 0.6,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _create_assignment(client: TestClient, class_id: str) -> dict:
    response = client.post(
        "/api/v1/teaching/assignments",
        json={
            "class_id": class_id,
            "title": "10月作业一",
            "assigned_on": "2026-10-18",
            "status": "assigned",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _create_paper(
    client: TestClient,
    *,
    class_id: str | None = None,
    exam_id: str | None = None,
    assignment_id: str | None = None,
) -> dict:
    body: dict = {
        "title": "10月月考数学试卷",
        "paper_type": "exam",
        "paper_date": "2026-10-20",
        "questions": [
            {
                "question_no": "1",
                "question_type": "choice",
                "prompt": "下列函数为增函数的是",
                "answer": "B",
                "score": 5,
            },
            {
                "question_no": "2",
                "question_type": "solution",
                "prompt": "证明函数单调性",
                "score": 10,
                "sub_scores": "5+5",
            },
        ],
    }
    if exam_id:
        body["exam_id"] = exam_id
    if assignment_id:
        body["assignment_id"] = assignment_id
    if class_id and not exam_id and not assignment_id:
        body["class_id"] = class_id
    response = client.post("/api/v1/teaching/assessment-papers", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _items(paper: dict, *, choice: str = "B", parts: list[float] | None = None) -> list[dict]:
    question_ids = {item["question_no"]: item["id"] for item in paper["questions"]}
    payload = [
        {
            "question_id": question_ids["1"],
            "student_answer": choice,
        }
    ]
    solution: dict = {
        "question_id": question_ids["2"],
        "student_answer": "证明过程",
    }
    if parts is not None:
        solution["awarded_parts"] = parts
    payload.append(solution)
    return payload


def _upsert(
    client: TestClient,
    paper: dict,
    *,
    student_id: str | None = None,
    student_name: str = "",
    items: list[dict],
    source: str = "manual",
    status: str | None = None,
) -> dict:
    body: dict = {
        "student_id": student_id,
        "student_name": student_name,
        "items": items,
        "source": source,
    }
    if status is not None:
        body["status"] = status
    response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records/upsert",
        json=body,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _create_record(client: TestClient, paper: dict, body: dict) -> dict:
    response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json=body,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _patch_record(client: TestClient, record_id: str, body: dict) -> dict:
    response = client.patch(f"/api/v1/teaching/grading-records/{record_id}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_workbench_merges_roster_and_resolves_pending_queue(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class_and_students(session_factory, teacher)
    paper = _create_paper(client, class_id=class_id)

    first = _upsert(client, paper, student_id=students["张一"], items=_items(paper, parts=[5, 5]))
    assert first["status"] == "confirmed"
    assert first["total_score"] == 15.0
    second = _upsert(client, paper, student_id=students["张一"], items=_items(paper, choice="A", parts=[5, 5]))
    assert second["id"] == first["id"]
    assert second["total_score"] == 10.0

    # 无 student_id、只有姓名时按唯一姓名匹配名册
    named = _create_record(
        client,
        paper,
        {
            "student_name": "李二",
            "items": _items(paper, parts=[5, 5]),
        },
    )

    anonymous_draft = _create_record(
        client,
        paper,
        {
            "source": "ai",
            "status": "draft",
            "items": _items(paper, parts=[5, 5]),
        },
    )
    unmatched_draft = _create_record(
        client,
        paper,
        {
            "source": "ai",
            "status": "draft",
            "student_name": "赵四",
            "items": _items(paper, parts=[5, 5]),
        },
    )

    workbench = client.get(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-workbench"
    )
    assert workbench.status_code == 200, workbench.text
    data = workbench.json()
    rows = {row["student_name"]: row for row in data["students"]}
    assert len(rows) == 3
    assert rows["张一"]["record_id"] == first["id"]
    assert rows["张一"]["total_score"] == 10.0
    assert rows["张一"]["status"] == "confirmed"
    assert rows["李二"]["record_id"] == named["id"]
    assert rows["李二"]["status"] == "confirmed"
    assert rows["王三"]["record_id"] is None
    assert rows["王三"]["status"] == "ungraded"

    pending = {item["record_id"]: item for item in data["pending_records"]}
    assert set(pending) == {anonymous_draft["id"], unmatched_draft["id"]}
    assert pending[anonymous_draft["id"]]["reason"] == "学生未识别"
    assert pending[unmatched_draft["id"]]["reason"] == "名册中未找到对应学生"
    summary = data["summary"]
    assert summary["total_students"] == 3
    assert summary["graded"] == 2
    assert summary["ungraded"] == 1
    assert summary["confirmed"] == 2
    assert summary["pending_count"] == 2
    assert summary["needs_review_count"] == 2
    assert summary["all_confirmed"] is False
    assert summary["ready_for_import"] is True

    # 待确认记录认领到王三
    resolved = _patch_record(
        client,
        anonymous_draft["id"],
        {"student_id": students["王三"], "status": "confirmed"},
    )
    assert resolved["student_id"] == students["王三"]
    assert resolved["student_name"] == "王三"
    assert resolved["student_no"] == "20260403"
    assert resolved["status"] == "confirmed"

    # 已存在的学生不能被另一条记录再次认领
    duplicate = client.patch(
        f"/api/v1/teaching/grading-records/{unmatched_draft['id']}",
        json={"student_id": students["张一"]},
    )
    assert duplicate.status_code == 400
    assert "已有批改记录" in duplicate.json()["detail"]

    # 解答题未给分时不能确认；退回草稿后可以保存
    missing_parts = _items(paper, parts=None)
    rejected = client.patch(
        f"/api/v1/teaching/grading-records/{named['id']}",
        json={"items": missing_parts, "status": "confirmed"},
    )
    assert rejected.status_code == 400
    assert "未人工评分" in rejected.json()["detail"]

    draft = _patch_record(
        client,
        named["id"],
        {"items": missing_parts, "status": "draft"},
    )
    assert draft["status"] == "draft"
    assert draft["needs_grading_count"] == 1

    # 批量确认：赵四草稿已完成全部评分，应被确认
    confirmed = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records/confirm",
        json={},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["confirmed_count"] == 1
    assert confirmed.json()["skipped_count"] == 1
    assert "待人工评分" in confirmed.json()["skipped"][0]["reason"]

    # 李二退回草稿后仍缺分，再次批量确认应被跳过
    _patch_record(client, named["id"], {"items": missing_parts, "status": "draft"})
    confirmed_again = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records/confirm",
        json={"record_ids": [named["id"]]},
    )
    assert confirmed_again.status_code == 200, confirmed_again.text
    payload = confirmed_again.json()
    assert payload["confirmed_count"] == 0
    assert payload["skipped_count"] == 1
    assert "未人工评分" in payload["skipped"][0]["reason"] or "待人工评分" in payload["skipped"][0]["reason"]

    final = client.get(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-workbench"
    ).json()
    assert final["summary"]["confirmed"] == 2
    assert final["summary"]["draft"] == 1
    assert final["summary"]["pending_count"] == 1
    assert final["summary"]["all_confirmed"] is False


def test_paper_without_class_reports_pending_reason(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    paper = _create_paper(client)
    draft = _create_record(
        client,
        paper,
        {
            "source": "ai",
            "status": "draft",
            "student_name": "赵四",
            "items": _items(paper, parts=[5, 5]),
        },
    )
    workbench = client.get(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-workbench"
    )
    assert workbench.status_code == 200, workbench.text
    data = workbench.json()
    assert data["students"] == []
    assert data["summary"]["total_students"] == 0
    assert data["summary"]["pending_count"] == 1
    assert data["pending_records"][0]["record_id"] == draft["id"]
    assert data["pending_records"][0]["reason"] == "试卷未关联班级，无法核对名册"


def test_import_confirmed_records_to_exam(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class_and_students(session_factory, teacher)
    exam = _create_exam(client, class_id)
    paper = _create_paper(client, exam_id=exam["id"])

    _upsert(client, paper, student_id=students["张一"], items=_items(paper, parts=[5, 5]))
    _upsert(client, paper, student_id=students["李二"], items=_items(paper, choice="A", parts=[0, 0]))
    draft = _upsert(
        client,
        paper,
        student_id=students["王三"],
        items=_items(paper, parts=[5, 5]),
        source="ai",
        status="draft",
    )

    imported = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-exam",
        json={},
    )
    assert imported.status_code == 200, imported.text
    summary = imported.json()
    assert summary["exam_id"] == exam["id"]
    assert summary["created_count"] == 3
    assert summary["updated_count"] == 0
    assert summary["skipped_count"] == 1
    assert summary["skipped_records"][0]["record_id"] == draft["id"]
    assert summary["recorded_count"] == 2
    assert summary["missing_count"] == 1

    detail = client.get(f"/api/v1/teaching/exams/{exam['id']}").json()
    scores = {row["student_name"]: row for row in detail["scores"]}
    assert scores["张一"]["score"] == 15.0
    assert scores["张一"]["status"] == "recorded"
    assert scores["张一"]["source"] == "grading"
    assert scores["李二"]["score"] == 0.0
    assert scores["李二"]["status"] == "recorded"
    assert scores["王三"]["score"] is None
    assert scores["王三"]["status"] == "missing"

    _patch_record(
        client,
        draft["id"],
        {"items": _items(paper, parts=[5, 5]), "status": "confirmed"},
    )
    reimported = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-exam",
        json={},
    )
    assert reimported.status_code == 200, reimported.text
    again = reimported.json()
    assert again["created_count"] == 0
    assert again["updated_count"] == 3
    assert again["recorded_count"] == 3
    assert again["missing_count"] == 0

    detail = client.get(f"/api/v1/teaching/exams/{exam['id']}").json()
    assert len(detail["scores"]) == 3
    scores = {row["student_name"]: row for row in detail["scores"]}
    assert scores["王三"]["score"] == 15.0
    assert scores["王三"]["status"] == "recorded"

    # 满分不一致时拒绝导入
    wide_exam = _create_exam(client, class_id, full_score=100)
    wide_paper = _create_paper(client, exam_id=wide_exam["id"])
    mismatch = client.post(
        f"/api/v1/teaching/assessment-papers/{wide_paper['id']}/import-to-exam",
        json={},
    )
    assert mismatch.status_code == 400
    assert "满分" in mismatch.json()["detail"]

    # 未关联考试的试卷拒绝导入
    unlinked = _create_paper(client, class_id=class_id)
    no_exam = client.post(
        f"/api/v1/teaching/assessment-papers/{unlinked['id']}/import-to-exam",
        json={},
    )
    assert no_exam.status_code == 400
    assert "未关联考试" in no_exam.json()["detail"]


def test_import_confirmed_records_to_assignment(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class_and_students(session_factory, teacher)
    assignment = _create_assignment(client, class_id)
    paper = _create_paper(client, assignment_id=assignment["id"])

    _upsert(client, paper, student_id=students["张一"], items=_items(paper, parts=[5, 5]))
    _upsert(client, paper, student_id=students["李二"], items=_items(paper, parts=[2, 2]))
    draft = _upsert(
        client,
        paper,
        student_id=students["王三"],
        items=_items(paper, parts=[5, 5]),
        source="ai",
        status="draft",
    )

    imported = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-assignment",
        json={},
    )
    assert imported.status_code == 200, imported.text
    summary = imported.json()
    assert summary["assignment_id"] == assignment["id"]
    assert summary["created_count"] == 3
    assert summary["skipped_count"] == 1
    assert summary["submitted_count"] == 2
    assert summary["graded_count"] == 2
    assert summary["unsubmitted_count"] == 1
    assert summary["unsubmitted_students"][0]["student_name"] == "王三"

    detail = client.get(
        f"/api/v1/teaching/assignments/{assignment['id']}/submissions"
    )
    assert detail.status_code == 200, detail.text
    data = detail.json()
    assert len(data["items"]) == 3
    assert data["summary"]["submitted_count"] == 2
    assert data["summary"]["graded_count"] == 2
    assert data["summary"]["unsubmitted_count"] == 1
    submissions = {item["student_name"]: item for item in data["items"]}
    assert submissions["张一"]["status"] == "graded"
    assert submissions["张一"]["score"] == 15.0
    assert submissions["李二"]["score"] == 9.0
    assert submissions["王三"]["status"] == "unsubmitted"
    assert submissions["王三"]["score"] is None

    listed = client.get("/api/v1/teaching/assignments", params={"class_id": class_id}).json()
    assert listed[0]["submitted_count"] == 2
    assert listed[0]["graded_count"] == 2
    assert listed[0]["status"] == "grading"

    # 手动调整提交状态，作业统计同步变化
    submitted = client.patch(
        f"/api/v1/teaching/assignments/{assignment['id']}/submissions/{submissions['王三']['id']}",
        json={"status": "submitted", "note": "补交"},
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "submitted"
    listed = client.get("/api/v1/teaching/assignments", params={"class_id": class_id}).json()
    assert listed[0]["submitted_count"] == 3
    assert listed[0]["graded_count"] == 2

    # 确认王三后再导入，未交清零
    _patch_record(
        client,
        draft["id"],
        {"items": _items(paper, parts=[5, 5]), "status": "confirmed"},
    )
    reimported = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-assignment",
        json={},
    )
    assert reimported.status_code == 200, reimported.text
    again = reimported.json()
    assert again["created_count"] == 0
    assert again["updated_count"] == 3
    assert again["unsubmitted_count"] == 0
    assert again["graded_count"] == 3
    listed = client.get("/api/v1/teaching/assignments", params={"class_id": class_id}).json()
    assert listed[0]["graded_count"] == 3


def test_workbench_and_import_are_scoped_to_owner(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class_and_students(session_factory, teacher)
    exam = _create_exam(client, class_id)
    paper = _create_paper(client, exam_id=exam["id"])
    record = _upsert(
        client,
        paper,
        student_id=students["张一"],
        items=_items(paper, parts=[5, 5]),
    )
    with session_factory() as db:
        db.add(
            User(
                username="other_teacher",
                display_name="其他教师",
                password_hash=hash_password("teacher123"),
            )
        )
        db.commit()

    client.post("/api/v1/auth/logout")
    _login(client, "other_teacher", "teacher123")
    assert (
        client.get(f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-workbench").status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/teaching/grading-records/{record['id']}",
            json={"status": "draft"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-exam",
            json={},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/teaching/assessment-papers/{paper['id']}/import-to-assignment",
            json={},
        ).status_code
        == 404
    )
