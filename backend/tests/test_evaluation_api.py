"""教学评价分析接口测试：知识点树、别名映射、四维聚合与筛选。"""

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


def _seed_class_and_students(session_factory, teacher: User) -> tuple[str, dict[str, str]]:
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


def _create_knowledge_tree(client: TestClient) -> dict[str, dict]:
    root = client.post(
        "/api/v1/teaching/knowledge-points",
        json={
            "name": "函数",
            "subject_name": "数学",
            "sort_order": 1,
        },
    )
    assert root.status_code == 200, root.text
    child = client.post(
        "/api/v1/teaching/knowledge-points",
        json={
            "name": "单调性",
            "subject_name": "数学",
            "parent_id": root.json()["id"],
            "sort_order": 1,
            "aliases": ["单调性证明", "函数的单调性"],
        },
    )
    assert child.status_code == 200, child.text
    deriv = client.post(
        "/api/v1/teaching/knowledge-points",
        json={"name": "导数", "subject_name": "数学", "sort_order": 2},
    )
    assert deriv.status_code == 200, deriv.text
    return {
        "root": root.json(),
        "child": child.json(),
        "deriv": deriv.json(),
    }


def _create_paper(client: TestClient, exam_id: str) -> dict:
    response = client.post(
        "/api/v1/teaching/assessment-papers",
        json={
            "exam_id": exam_id,
            "title": "10月月考数学试卷",
            "paper_type": "exam",
            "paper_date": "2026-10-20",
            "questions": [
                {
                    "question_no": "1",
                    "question_type": "choice",
                    "prompt": "增函数判断",
                    "answer": "B",
                    "score": 5,
                    "knowledge_points": ["函数"],
                },
                {
                    "question_no": "2",
                    "question_type": "blank",
                    "prompt": "计算两空",
                    "answer": "1/2 或 0.5；x=1 | x = 1",
                    "score": 10,
                    "blank_count": 2,
                    "knowledge_points": ["函数", "单调性证明"],
                },
                {
                    "question_no": "3",
                    "question_type": "solution",
                    "prompt": "证明单调性",
                    "score": 10,
                    "sub_scores": "5+5",
                    "knowledge_points": ["未收录知识点"],
                },
                {
                    "question_no": "4",
                    "question_type": "choice",
                    "prompt": "集合判断",
                    "answer": "C",
                    "score": 5,
                    "knowledge_points": [],
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _post_record(
    client: TestClient,
    paper: dict,
    *,
    student_id: str | None,
    student_name: str = "",
    answers: dict[str, dict],
    status: str | None = None,
) -> dict:
    question_ids = {item["question_no"]: item["id"] for item in paper["questions"]}
    items = []
    for question_no, payload in answers.items():
        items.append(
            {
                "question_id": question_ids[question_no],
                "student_answer": payload.get("student_answer", ""),
                "awarded_parts": payload.get("awarded_parts", []),
            }
        )
    body = {
        "student_id": student_id,
        "student_name": student_name,
        "items": items,
    }
    if status is not None:
        body["status"] = status
    response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json=body,
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_knowledge_tree_management_and_validation(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    tree = _create_knowledge_tree(client)
    root = tree["root"]
    child = tree["child"]

    listing = client.get("/api/v1/teaching/knowledge-points?subject_name=数学")
    assert listing.status_code == 200, listing.text
    roots = listing.json()
    assert [item["name"] for item in roots] == ["函数", "导数"]
    assert roots[0]["children"][0]["name"] == "单调性"
    assert sorted(roots[0]["children"][0]["aliases"]) == sorted(
        ["单调性证明", "函数的单调性"]
    )

    duplicate_name = client.post(
        "/api/v1/teaching/knowledge-points",
        json={"name": "函数", "subject_name": "数学"},
    )
    assert duplicate_name.status_code == 400

    alias_conflict = client.post(
        "/api/v1/teaching/knowledge-points",
        json={
            "name": "集合",
            "subject_name": "数学",
            "aliases": ["单调性证明"],
        },
    )
    assert alias_conflict.status_code == 400
    assert "别名" in alias_conflict.json()["detail"]

    cycle = client.patch(
        f"/api/v1/teaching/knowledge-points/{root['id']}",
        json={"parent_id": child["id"]},
    )
    assert cycle.status_code == 400
    assert "父节点" in cycle.json()["detail"]

    subject_change = client.patch(
        f"/api/v1/teaching/knowledge-points/{root['id']}",
        json={"subject_name": "语文"},
    )
    assert subject_change.status_code == 400
    assert "子节点" in subject_change.json()["detail"]

    updated = client.patch(
        f"/api/v1/teaching/knowledge-points/{child['id']}",
        json={"name": "函数单调性", "aliases": ["单调性", "单调性证明"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "函数单调性"
    assert updated.json()["aliases"] == ["单调性", "单调性证明"]


def test_evaluation_analysis_aggregates_four_dimensions_and_tree_rollup(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class_and_students(session_factory, teacher)
    _create_knowledge_tree(client)
    exam = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": "10月月考",
            "exam_date": "2026-10-20",
            "full_score": 30,
            "pass_score": 18,
        },
    )
    assert exam.status_code == 200, exam.text
    exam_id = exam.json()["id"]
    paper = _create_paper(client, exam_id)

    _post_record(
        client,
        paper,
        student_id=students["张一"],
        answers={
            "1": {"student_answer": "A"},
            "2": {"student_answer": "0.5;x=2"},
            "3": {"student_answer": "步骤略", "awarded_parts": [3, 2]},
            "4": {"student_answer": "C"},
        },
    )
    _post_record(
        client,
        paper,
        student_id=students["李二"],
        answers={
            "1": {"student_answer": "B"},
            "2": {"student_answer": "0.5;x=1"},
            "3": {"student_answer": "步骤完整", "awarded_parts": [5, 5]},
            "4": {"student_answer": "A"},
        },
    )
    _post_record(
        client,
        paper,
        student_id=students["王三"],
        answers={
            "1": {"student_answer": "B"},
            "2": {"student_answer": ""},
            "3": {"student_answer": "只写开头"},
            "4": {"student_answer": "C"},
        },
    )
    _post_record(
        client,
        paper,
        student_id=None,
        student_name="赵四",
        status="draft",
        answers={"1": {"student_answer": "A"}},
    )

    response = client.get("/api/v1/teaching/evaluation/analysis")
    assert response.status_code == 200, response.text
    data = response.json()
    summary = data["summary"]
    assert summary["paper_count"] == 1
    assert summary["record_count"] == 3
    assert summary["student_count"] == 3
    assert summary["question_count"] == 4
    assert summary["attempts"] == 11
    assert summary["wrong_count"] == 5
    assert summary["wrong_rate"] == 45.5
    assert summary["score_rate"] == 62.5
    assert summary["knowledge_point_count"] == 3
    assert summary["unmapped_knowledge_point_count"] == 1
    assert summary["untagged_attempts"] == 3

    by_question = {item["question_no"]: item for item in data["by_question"]}
    q1 = by_question["1"]
    assert q1["attempts"] == 3
    assert q1["wrong_count"] == 1
    assert q1["wrong_rate"] == 33.3
    assert q1["common_errors"][0]["answer"] == "A"
    assert q1["common_errors"][0]["count"] == 1
    assert q1["resolved_knowledge_points"] == ["函数"]
    assert q1["wrong_students"][0]["student_name"] == "张一"

    q2 = by_question["2"]
    assert q2["attempts"] == 3
    assert q2["wrong_count"] == 2
    assert q2["wrong_rate"] == 66.7
    assert q2["resolved_knowledge_points"] == ["函数", "单调性"]
    q2_errors = {item["answer"]: item for item in q2["common_errors"]}
    assert q2_errors["0.5;x=2"]["count"] == 1
    assert q2_errors["（未作答）"]["count"] == 1
    assert q2_errors["（未作答）"]["is_blank"] is True

    q3 = by_question["3"]
    assert q3["attempts"] == 2
    assert q3["wrong_count"] == 1
    assert q3["wrong_rate"] == 50.0
    assert q3["resolved_knowledge_points"] == []

    q4 = by_question["4"]
    assert q4["attempts"] == 3
    assert q4["wrong_count"] == 1
    assert q4["resolved_knowledge_points"] == []

    by_type = {item["question_type"]: item for item in data["by_question_type"]}
    assert by_type["choice"]["attempts"] == 6
    assert by_type["choice"]["wrong_count"] == 2
    assert by_type["blank"]["wrong_count"] == 2
    assert by_type["solution"]["wrong_count"] == 1

    by_student = {item["student_name"]: item for item in data["by_student"]}
    assert by_student["张一"]["wrong_count"] == 3
    assert by_student["张一"]["wrong_rate"] == 75.0
    assert [item["question_no"] for item in by_student["张一"]["wrong_questions"]] == [
        "1",
        "2",
        "3",
    ]
    assert by_student["李二"]["wrong_count"] == 1
    assert by_student["李二"]["score_rate"] == 83.3
    assert by_student["王三"]["wrong_count"] == 1
    assert by_student["王三"]["attempts"] == 3

    by_kp = {item["name"]: item for item in data["by_knowledge_point"]}
    root = by_kp["函数"]
    child = by_kp["单调性"]
    deriv = by_kp["导数"]
    assert root["attempts"] == 6
    assert root["wrong_count"] == 3
    assert root["wrong_rate"] == 50.0
    assert root["direct_attempts"] == 6
    assert child["attempts"] == 3
    assert child["wrong_count"] == 2
    assert child["wrong_rate"] == 66.7
    assert child["full_path"] == "函数 / 单调性"
    assert sorted(child["aliases"]) == sorted(["单调性证明", "函数的单调性"])
    assert child["weak_questions"][0]["question_no"] == "2"
    assert deriv["attempts"] == 0

    assert len(data["unmapped_knowledge_points"]) == 1
    unmapped = data["unmapped_knowledge_points"][0]
    assert unmapped["name"] == "未收录知识点"
    assert unmapped["attempts"] == 2
    assert unmapped["wrong_count"] == 1

    filtered = client.get(
        "/api/v1/teaching/evaluation/analysis",
        params={
            "class_id": class_id,
            "exam_id": exam_id,
            "paper_id": paper["id"],
            "question_type": "choice",
            "paper_type": "exam",
            "date_from": "2026-10-20",
            "date_to": "2026-10-20",
            "subject_name": "数学",
        },
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["summary"]["attempts"] == 6
    assert filtered.json()["summary"]["wrong_count"] == 2

    no_data = client.get(
        "/api/v1/teaching/evaluation/analysis",
        params={"date_from": "2026-10-21"},
    )
    assert no_data.status_code == 200
    assert no_data.json()["summary"]["attempts"] == 0
    assert len(no_data.json()["by_knowledge_point"]) == 3

    bad_range = client.get(
        "/api/v1/teaching/evaluation/analysis",
        params={"date_from": "2026-10-21", "date_to": "2026-10-20"},
    )
    assert bad_range.status_code == 400

    bad_type = client.get(
        "/api/v1/teaching/evaluation/analysis",
        params={"question_type": "essay"},
    )
    assert bad_type.status_code == 400

    missing_paper = client.get(
        "/api/v1/teaching/evaluation/analysis",
        params={"paper_id": "missing"},
    )
    assert missing_paper.status_code == 404


def test_evaluation_data_is_scoped_to_owner(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    _create_knowledge_tree(client)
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
    assert client.get("/api/v1/teaching/knowledge-points").json() == []
    analysis = client.get("/api/v1/teaching/evaluation/analysis")
    assert analysis.status_code == 200
    assert analysis.json()["summary"]["attempts"] == 0
    assert analysis.json()["by_knowledge_point"] == []
