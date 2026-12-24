"""教学评价接口测试：试卷题目、自动判分、批改记录与规则重算。"""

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


def _seed_class_and_students(session_factory, teacher: User) -> tuple[str, list[str]]:
    with session_factory() as db:
        school_class = SchoolClass(grade_name="高二", name="高二4班", class_no=4)
        db.add(school_class)
        db.flush()
        students = [
            Student(
                owner_id=teacher.id,
                class_id=school_class.id,
                student_no="20260401",
                name="张一",
            ),
            Student(
                owner_id=teacher.id,
                class_id=school_class.id,
                student_no="20260402",
                name="李二",
            ),
        ]
        db.add_all(students)
        db.commit()
        return school_class.id, [student.id for student in students]


def _create_exam(client: TestClient, class_id: str) -> str:
    response = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": "10月月考",
            "exam_date": "2026-10-20",
            "full_score": 35,
            "pass_score": 21,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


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
                    "prompt": "下列函数为增函数的是",
                    "options": ["A. y=-x", "B. y=x+1"],
                    "answer": "B",
                    "score": 5,
                    "knowledge_points": ["函数单调性"],
                },
                {
                    "question_no": "2",
                    "question_type": "multi",
                    "prompt": "下列说法正确的是",
                    "answer": "A,B,D",
                    "score": 6,
                    "multi_rule": "half",
                    "knowledge_points": ["函数单调性", "集合"],
                },
                {
                    "question_no": "3",
                    "question_type": "judge",
                    "prompt": "0 是自然数",
                    "answer": "√",
                    "score": 4,
                },
                {
                    "question_no": "4",
                    "question_type": "blank",
                    "prompt": "计算两空",
                    "answer": "1/2 或 0.5；x=1 | x = 1",
                    "score": 10,
                    "blank_count": 2,
                    "sub_scores": "6+4",
                },
                {
                    "question_no": "5",
                    "question_type": "solution",
                    "prompt": "证明函数单调性",
                    "score": 10,
                    "sub_scores": "3+3+4",
                    "knowledge_points": ["函数单调性证明"],
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_create_paper_and_auto_grade_record(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, student_ids = _seed_class_and_students(session_factory, teacher)
    exam_id = _create_exam(client, class_id)
    paper = _create_paper(client, exam_id)
    assert paper["class_id"] == class_id
    assert paper["full_score"] == 35.0
    assert paper["pass_score"] == 21.0
    assert paper["question_count"] == 5
    assert paper["questions"][1]["question_type"] == "multi"
    assert paper["questions"][3]["question_type"] == "blank"
    assert paper["questions"][3]["blank_count"] == 2
    assert paper["questions"][3]["sub_scores"] == "6+4"

    record_response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_id": student_ids[0],
            "items": [
                {
                    "question_id": paper["questions"][0]["id"],
                    "student_answer": " b. ",
                },
                {
                    "question_id": paper["questions"][1]["id"],
                    "student_answer": "AB",
                },
                {
                    "question_id": paper["questions"][2]["id"],
                    "student_answer": "对",
                },
                {
                    "question_id": paper["questions"][3]["id"],
                    "student_answer": "0.5; x=1",
                },
                {
                    "question_id": paper["questions"][4]["id"],
                    "student_answer": "步骤略",
                    "awarded_parts": [3, 2, 4],
                },
            ],
        },
    )
    assert record_response.status_code == 200, record_response.text
    record = record_response.json()
    assert record["student_no"] == "20260401"
    assert record["student_name"] == "张一"
    assert record["status"] == "confirmed"
    assert record["total_score"] == 31.0
    assert record["full_score"] == 35.0
    assert record["graded_question_count"] == 5
    assert record["needs_grading_count"] == 0
    assert record["wrong_count"] == 1

    by_no = {item["question_no"]: item for item in record["items"]}
    assert by_no["1"]["score"] == 5.0
    assert by_no["1"]["normalized_answer"] == "B"
    assert by_no["2"]["score"] == 3.0
    assert by_no["2"]["is_wrong"] is True
    assert by_no["3"]["score"] == 4.0
    assert by_no["4"]["score"] == 10.0
    assert by_no["5"]["score"] == 9.0
    assert by_no["5"]["awarded_parts"] == [3.0, 2.0, 4.0]
    assert by_no["5"]["score_rate"] == 0.9

    pending = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_id": student_ids[1],
            "items": [
                {
                    "question_id": paper["questions"][4]["id"],
                    "student_answer": "只写了开头",
                }
            ],
        },
    )
    assert pending.status_code == 200, pending.text
    pending_data = pending.json()
    assert pending_data["needs_grading_count"] == 1
    assert pending_data["graded_question_count"] == 0
    assert pending_data["items"][0]["needs_grading"] is True
    assert pending_data["items"][0]["is_wrong"] is False


def test_question_rule_update_recalculates_saved_records(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, student_ids = _seed_class_and_students(session_factory, teacher)
    exam_id = _create_exam(client, class_id)
    paper = _create_paper(client, exam_id)
    questions = paper["questions"]

    created = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_id": student_ids[0],
            "items": [
                {"question_id": questions[0]["id"], "student_answer": "B"},
                {"question_id": questions[1]["id"], "student_answer": "AB"},
                {"question_id": questions[2]["id"], "student_answer": "对"},
                {"question_id": questions[3]["id"], "student_answer": "0.5;x=1"},
                {
                    "question_id": questions[4]["id"],
                    "student_answer": "答案略",
                    "awarded_parts": [2, 1, 1],
                },
            ],
        },
    ).json()
    assert created["total_score"] == 26.0
    assert created["wrong_count"] == 2

    changed_multi = client.patch(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions/{questions[1]['id']}",
        json={"multi_rule": "each"},
    )
    assert changed_multi.status_code == 200, changed_multi.text
    assert changed_multi.json()["multi_rule"] == "each"

    changed_choice = client.patch(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions/{questions[0]['id']}",
        json={"answer": "C"},
    )
    assert changed_choice.status_code == 200, changed_choice.text
    assert changed_choice.json()["answer"] == "C"

    after_question_change = client.get(
        f"/api/v1/teaching/grading-records/{created['id']}"
    ).json()
    by_no = {item["question_no"]: item for item in after_question_change["items"]}
    assert by_no["1"]["score"] == 0.0
    assert by_no["1"]["is_wrong"] is True
    assert by_no["2"]["score"] == 4.0
    assert by_no["5"]["is_wrong"] is True
    assert after_question_change["total_score"] == 22.0
    assert after_question_change["wrong_count"] == 3

    threshold = client.patch(
        f"/api/v1/teaching/assessment-papers/{paper['id']}",
        json={"wrong_threshold": 0.35},
    )
    assert threshold.status_code == 200, threshold.text
    assert threshold.json()["wrong_threshold"] == 0.35

    after_threshold = client.get(
        f"/api/v1/teaching/grading-records/{created['id']}"
    ).json()
    by_no = {item["question_no"]: item for item in after_threshold["items"]}
    assert by_no["5"]["score"] == 4.0
    assert by_no["5"]["is_wrong"] is False
    assert after_threshold["wrong_count"] == 2

    recalculated = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/recalculate"
    )
    assert recalculated.status_code == 200, recalculated.text
    assert recalculated.json()["recalculated_count"] == 5
    assert recalculated.json()["changed_count"] == 0


def test_grading_validation_and_owner_scope(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, _student_ids = _seed_class_and_students(session_factory, teacher)
    exam_id = _create_exam(client, class_id)
    paper = _create_paper(client, exam_id)

    missing_answer = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions",
        json={"question_type": "choice", "score": 5, "answer": ""},
    )
    assert missing_answer.status_code == 400
    assert "参考答案" in missing_answer.json()["detail"]

    missing_partial = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions",
        json={
            "question_type": "multi",
            "score": 6,
            "answer": "AB",
            "multi_rule": "fixed",
        },
    )
    assert missing_partial.status_code == 400

    wrong_rule = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions",
        json={
            "question_type": "blank",
            "score": 10,
            "answer": "1;2",
            "blank_count": 3,
        },
    )
    assert wrong_rule.status_code == 400

    sub_score_mismatch = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/questions",
        json={
            "question_type": "solution",
            "score": 10,
            "sub_scores": "3+3+3",
        },
    )
    assert sub_score_mismatch.status_code == 400

    objective_award = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_name": "临时学生",
            "items": [
                {
                    "question_id": paper["questions"][0]["id"],
                    "student_answer": "B",
                    "awarded_parts": [5],
                }
            ],
        },
    )
    assert objective_award.status_code == 400

    solution_overflow = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_name": "临时学生",
            "items": [
                {
                    "question_id": paper["questions"][4]["id"],
                    "awarded_parts": [4, 0, 0],
                }
            ],
        },
    )
    assert solution_overflow.status_code == 400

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
    denied = client.get(f"/api/v1/teaching/assessment-papers/{paper['id']}")
    assert denied.status_code == 404
    assert client.get("/api/v1/teaching/assessment-papers").json() == []
