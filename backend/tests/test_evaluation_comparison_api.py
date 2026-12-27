"""S9-4 汇总对比接口测试：考试汇总、平行班、趋势、学生画像与作业记录。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import (
    AssignmentSubmission,
    ExamScore,
    SchoolClass,
    Student,
    User,
)


def _login(client: TestClient, username: str = "teacher", password: str = "teacher123") -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text


def _seed_classes(
    session_factory,
    teacher: User,
) -> tuple[str, str, dict[str, tuple[str, str]]]:
    with session_factory() as db:
        class_one = SchoolClass(grade_name="高二", name="高二4班", class_no=4)
        class_two = SchoolClass(grade_name="高二", name="高二5班", class_no=5)
        db.add_all([class_one, class_two])
        db.flush()
        students = [
            ("20260401", "张一", class_one.id),
            ("20260402", "李二", class_one.id),
            ("20260403", "王三", class_one.id),
            ("20260404", "赵四", class_one.id),
            ("20260501", "钱一", class_two.id),
            ("20260502", "孙二", class_two.id),
            ("20260503", "周三", class_two.id),
        ]
        result: dict[str, tuple[str, str]] = {}
        for student_no, name, class_id in students:
            student = Student(
                owner_id=teacher.id,
                class_id=class_id,
                student_no=student_no,
                name=name,
            )
            db.add(student)
            db.flush()
            result[name] = (student.id, student_no)
        db.commit()
        return class_one.id, class_two.id, result


def _create_exam(
    client: TestClient,
    class_id: str,
    *,
    name: str,
    exam_date: str,
    full_score: float = 100,
    pass_score: float = 60,
) -> dict:
    response = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": name,
            "subject_name": "数学",
            "exam_date": exam_date,
            "full_score": full_score,
            "pass_score": pass_score,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _insert_scores(
    session_factory,
    teacher: User,
    students: dict[str, tuple[str, str]],
    exam_id: str,
    scores: dict[str, float | None],
) -> None:
    with session_factory() as db:
        for name, score in scores.items():
            student_id, student_no = students[name]
            db.add(
                ExamScore(
                    owner_id=teacher.id,
                    exam_id=exam_id,
                    student_id=student_id,
                    student_no=student_no,
                    student_name=name,
                    score=score,
                    status="missing" if score is None else "recorded",
                    source="manual",
                )
            )
        db.commit()


def _create_paper(client: TestClient, exam_id: str, class_id: str) -> dict:
    response = client.post(
        "/api/v1/teaching/assessment-papers",
        json={
            "exam_id": exam_id,
            "class_id": class_id,
            "title": "10月月考数学试卷",
            "paper_type": "exam",
            "subject_name": "数学",
            "paper_date": "2026-10-20",
            "questions": [
                {
                    "question_no": "1",
                    "question_type": "choice",
                    "prompt": "增函数判断",
                    "answer": "A",
                    "score": 10,
                    "knowledge_points": ["函数"],
                },
                {
                    "question_no": "2",
                    "question_type": "solution",
                    "prompt": "证明单调性",
                    "score": 10,
                    "sub_scores": "5+5",
                    "knowledge_points": ["函数"],
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _create_grading_record(
    client: TestClient,
    paper: dict,
    student_id: str,
    *,
    choice: str,
    parts: list[float],
) -> None:
    question_ids = {item["question_no"]: item["id"] for item in paper["questions"]}
    response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_id": student_id,
            "items": [
                {"question_id": question_ids["1"], "student_answer": choice},
                {
                    "question_id": question_ids["2"],
                    "student_answer": "证明过程",
                    "awarded_parts": parts,
                },
            ],
        },
    )
    assert response.status_code == 200, response.text


def _create_homework_and_submission(
    client: TestClient,
    session_factory,
    teacher: User,
    students: dict[str, tuple[str, str]],
    class_id: str,
) -> None:
    response = client.post(
        "/api/v1/teaching/assignments",
        json={
            "class_id": class_id,
            "title": "10月函数作业",
            "subject_name": "数学",
            "assigned_on": "2026-10-18",
            "status": "assigned",
        },
    )
    assert response.status_code == 200, response.text
    assignment_id = response.json()["id"]
    with session_factory() as db:
        for name, status, score, note in [
            ("张一", "excellent", 9, "书写规范"),
            ("李二", "unsubmitted", None, "未交"),
        ]:
            student_id, student_no = students[name]
            db.add(
                AssignmentSubmission(
                    owner_id=teacher.id,
                    assignment_id=assignment_id,
                    student_id=student_id,
                    student_no=student_no,
                    student_name=name,
                    status=status,
                    score=score,
                    note=note,
                )
            )
        db.commit()


def test_exam_overview_and_student_profile(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_one_id, class_two_id, students = _seed_classes(session_factory, teacher)
    _create_homework_and_submission(client, session_factory, teacher, students, class_one_id)

    previous_exam = _create_exam(
        client,
        class_one_id,
        name="9月月考",
        exam_date="2026-09-20",
    )
    current_exam = _create_exam(
        client,
        class_one_id,
        name="10月月考",
        exam_date="2026-10-20",
    )
    other_class_exam = _create_exam(
        client,
        class_two_id,
        name="10月月考",
        exam_date="2026-10-20",
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        previous_exam["id"],
        {"张一": 80, "李二": 70, "王三": 50, "赵四": 90},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        current_exam["id"],
        {"张一": 95, "李二": 65, "王三": 0, "赵四": None},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        other_class_exam["id"],
        {"钱一": 88, "孙二": 58, "周三": None},
    )

    paper = _create_paper(client, current_exam["id"], class_one_id)
    _create_grading_record(
        client,
        paper,
        students["张一"][0],
        choice="A",
        parts=[5, 5],
    )
    _create_grading_record(
        client,
        paper,
        students["李二"][0],
        choice="B",
        parts=[5, 1],
    )
    _create_grading_record(
        client,
        paper,
        students["王三"][0],
        choice="A",
        parts=[0, 0],
    )
    report = client.post(
        "/api/v1/teaching/learning-reports",
        json={
            "exam_id": current_exam["id"],
            "class_id": class_one_id,
            "student_id": students["张一"][0],
            "scope": "student",
            "title": "张一 10月月考学情报告",
            "content": "函数单调性掌握较好，继续保持。",
        },
    )
    assert report.status_code == 200, report.text

    overview = client.get(
        f"/api/v1/teaching/evaluation/exam-overview?exam_id={current_exam['id']}"
    )
    assert overview.status_code == 200, overview.text
    data = overview.json()

    summary = data["summary"]
    assert summary["score_total"] == 4
    assert summary["recorded_count"] == 3
    assert summary["missing_count"] == 1
    assert summary["average"] == 53.3
    assert summary["highest"] == 95
    assert summary["lowest"] == 0
    assert summary["pass_rate"] == 66.7
    assert summary["excellent_rate"] == 33.3
    assert summary["low_rate"] == 33.3
    assert summary["std_dev"] == 39.65
    assert len(summary["distribution"]) == 10
    assert sum(band["count"] for band in summary["distribution"]) == 3
    assert summary["has_paper"] is True
    assert summary["paper_title"] == "10月月考数学试卷"
    assert summary["sample_warning"] == "样本较少（已录入 3 人），指标仅作参考"

    items = {item["question_no"]: item for item in summary["item_scores"]}
    assert items["1"]["attempts"] == 3
    assert items["1"]["score_rate"] == 66.7
    assert items["1"]["wrong_rate"] == 33.3
    assert items["2"]["attempts"] == 3
    assert items["2"]["score_rate"] == 53.3
    assert items["2"]["wrong_rate"] == 33.3

    classes = data["classes"]
    assert classes["class_count"] == 2
    assert "样本较少" in classes["sample_warning"]
    rows = {row["class_id"]: row for row in classes["rows"]}
    assert rows[class_two_id]["rank"] == 1
    assert rows[class_one_id]["rank"] == 2
    assert rows[class_one_id]["is_current"] is True
    assert rows[class_two_id]["is_current"] is False
    assert rows[class_two_id]["average"] == 73.0
    assert rows[class_two_id]["recorded_count"] == 2
    assert rows[class_two_id]["missing_count"] == 1

    trends = data["trends"]
    assert trends["class_id"] == class_one_id
    assert [point["exam_id"] for point in trends["points"]] == [
        previous_exam["id"],
        current_exam["id"],
    ]
    assert trends["points"][0]["average_score_rate"] == 72.5
    assert trends["points"][0]["class_rank"] == 1
    assert trends["points"][1]["average_score_rate"] == 53.3
    assert trends["points"][1]["class_rank"] == 2
    assert trends["points"][1]["class_count"] == 2

    students_overview = {item["student_name"]: item for item in data["students"]}
    assert students_overview["张一"]["rank"] == 1
    assert students_overview["张一"]["score_rate"] == 95.0
    assert students_overview["张一"]["previous_score_rate"] == 80.0
    assert students_overview["张一"]["score_rate_change"] == 15.0
    assert students_overview["张一"]["rank_change"] == 1
    assert students_overview["李二"]["rank"] == 2
    assert students_overview["李二"]["score_rate_change"] == -5.0
    assert students_overview["王三"]["rank"] == 3
    assert students_overview["赵四"]["score"] is None
    assert students_overview["赵四"]["rank"] is None
    assert students_overview["赵四"]["status"] == "missing"

    profile_response = client.get(
        "/api/v1/teaching/evaluation/student-profile",
        params={
            "student_id": students["张一"][0],
            "subject_name": "数学",
        },
    )
    assert profile_response.status_code == 200, profile_response.text
    profile = profile_response.json()
    assert profile["student_name"] == "张一"
    assert profile["class_name"] == "高二4班"
    assert len(profile["exam_history"]) == 2
    latest = profile["exam_history"][-1]
    assert latest["exam_id"] == current_exam["id"]
    assert latest["score"] == 95
    assert latest["class_average"] == 53.3
    assert latest["class_rank"] == 1
    assert latest["class_size"] == 3
    assert latest["score_rate_change"] == 15.0
    assert latest["rank_change"] == 1
    assert len(profile["latest_items"]) == 2
    assert {item["question_no"] for item in profile["latest_items"]} == {"1", "2"}
    assert profile["wrong_questions"] == []
    assert profile["summary"]["exam_count"] == 2
    assert profile["summary"]["average_score_rate"] == 87.5
    assert profile["summary"]["latest_score_rate"] == 95.0
    assert profile["summary"]["latest_class_rank"] == 1
    assert profile["summary"]["latest_class_size"] == 3
    assert profile["summary"]["trend_label"] == "进步"
    assert profile["summary"]["trend_delta"] == 15.0
    assert profile["summary"]["homework_count"] == 1
    assert profile["summary"]["unsubmitted_count"] == 0
    assert profile["homework"][0]["assignment_title"] == "10月函数作业"
    assert profile["homework"][0]["status"] == "excellent"
    assert profile["learning_report"]["title"] == "张一 10月月考学情报告"

    other_subject = client.get(
        "/api/v1/teaching/evaluation/student-profile",
        params={
            "student_id": students["张一"][0],
            "subject_name": "物理",
        },
    )
    assert other_subject.status_code == 200, other_subject.text
    assert other_subject.json()["learning_report"] is None

    second_profile = client.get(
        "/api/v1/teaching/evaluation/student-profile",
        params={
            "student_id": students["李二"][0],
            "subject_name": "数学",
        },
    )
    assert second_profile.status_code == 200, second_profile.text
    second = second_profile.json()
    assert [item["question_no"] for item in second["wrong_questions"]] == ["1"]
    assert second["summary"]["homework_count"] == 1
    assert second["summary"]["unsubmitted_count"] == 1
    assert second["summary"]["trend_label"] == "退步"


def test_exam_overview_requires_valid_exam(
    client: TestClient,
    teacher: User,
) -> None:
    _login(client)
    missing = client.get("/api/v1/teaching/evaluation/exam-overview?exam_id=missing")
    assert missing.status_code == 404
    empty = client.get("/api/v1/teaching/evaluation/exam-overview")
    assert empty.status_code == 422


def test_overview_does_not_fabricate_item_scores_before_grading(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, _class_two_id, students = _seed_classes(session_factory, teacher)
    exam = _create_exam(client, class_id, name="未批改月考", exam_date="2026-10-21")
    _insert_scores(
        session_factory,
        teacher,
        students,
        exam["id"],
        {"张一": 88, "李二": 76},
    )
    _create_paper(client, exam["id"], class_id)

    response = client.get(
        f"/api/v1/teaching/evaluation/exam-overview?exam_id={exam['id']}"
    )
    assert response.status_code == 200, response.text
    summary = response.json()["summary"]
    assert summary["has_paper"] is True
    assert summary["item_scores"] == []


def test_overview_matches_previous_exam_by_name_when_id_and_no_are_missing(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, _class_two_id, _students = _seed_classes(session_factory, teacher)
    previous = _create_exam(client, class_id, name="9月周测", exam_date="2026-09-10")
    current = _create_exam(client, class_id, name="10月周测", exam_date="2026-10-10")
    with session_factory() as db:
        db.add_all(
            [
                ExamScore(
                    owner_id=teacher.id,
                    exam_id=previous["id"],
                    student_id=None,
                    student_no="",
                    student_name="无学号学生",
                    score=70,
                    status="recorded",
                    source="manual",
                ),
                ExamScore(
                    owner_id=teacher.id,
                    exam_id=current["id"],
                    student_id=None,
                    student_no="",
                    student_name="无学号学生",
                    score=85,
                    status="recorded",
                    source="manual",
                ),
            ]
        )
        db.commit()

    response = client.get(
        f"/api/v1/teaching/evaluation/exam-overview?exam_id={current['id']}"
    )
    assert response.status_code == 200, response.text
    student = response.json()["students"][0]
    assert student["student_name"] == "无学号学生"
    assert student["previous_score_rate"] == 70.0
    assert student["score_rate_change"] == 15.0
