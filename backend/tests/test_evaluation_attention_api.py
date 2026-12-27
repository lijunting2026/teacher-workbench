"""S9-5 关注与目标生接口测试：规则配置、关注名单与目标生增删改查。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import ExamScore, SchoolClass, Student, User


def _login(client: TestClient, username: str = "teacher", password: str = "teacher123") -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text


def _seed_class(session_factory, teacher: User) -> tuple[str, dict[str, tuple[str, str]]]:
    with session_factory() as db:
        school_class = SchoolClass(grade_name="高二", name="高二4班", class_no=4)
        db.add(school_class)
        db.flush()
        students: dict[str, tuple[str, str]] = {}
        for index, name in enumerate(["张一", "李二", "王三", "赵四", "钱五", "孙六", "吴七"], start=1):
            student_no = f"202604{index:02d}"
            student = Student(
                owner_id=teacher.id,
                class_id=school_class.id,
                student_no=student_no,
                name=name,
            )
            db.add(student)
            db.flush()
            students[name] = (student.id, student_no)
        db.commit()
        return school_class.id, students


def _create_exam(
    client: TestClient,
    class_id: str,
    *,
    name: str,
    subject_name: str,
    exam_date: str,
) -> dict:
    response = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": name,
            "subject_name": subject_name,
            "exam_date": exam_date,
            "full_score": 100,
            "pass_score": 60,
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


def _attention_students(data: dict) -> dict[str, dict]:
    return {item["student_name"]: item for item in data["students"]}


def _flag_codes(student: dict) -> list[str]:
    return [item["code"] for item in student["flags"]]


def test_attention_rules_targets_and_view(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)

    math_sep = _create_exam(
        client,
        class_id,
        name="9月月考",
        subject_name="数学",
        exam_date="2026-09-20",
    )
    math_oct = _create_exam(
        client,
        class_id,
        name="10月月考",
        subject_name="数学",
        exam_date="2026-10-20",
    )
    math_nov = _create_exam(
        client,
        class_id,
        name="11月月考",
        subject_name="数学",
        exam_date="2026-11-20",
    )
    physics_nov = _create_exam(
        client,
        class_id,
        name="11月月考",
        subject_name="物理",
        exam_date="2026-11-20",
    )
    english_nov = _create_exam(
        client,
        class_id,
        name="11月月考",
        subject_name="英语",
        exam_date="2026-11-20",
    )

    _insert_scores(
        session_factory,
        teacher,
        students,
        math_sep["id"],
        {"张一": 65, "李二": 75, "王三": 55, "赵四": 90, "钱五": 85, "孙六": 80},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        math_oct["id"],
        {"张一": 70, "李二": 80, "王三": 56, "赵四": 75, "钱五": 90, "孙六": 85},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        math_nov["id"],
        {"张一": 86, "李二": 58, "王三": 50, "赵四": 48, "钱五": 78, "孙六": 70},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        physics_nov["id"],
        {"张一": 95, "李二": 90, "王三": 55, "赵四": 95, "钱五": 80, "孙六": 60},
    )
    _insert_scores(
        session_factory,
        teacher,
        students,
        english_nov["id"],
        {"张一": 90, "李二": 88, "王三": 85, "赵四": 95, "钱五": 82, "孙六": 65},
    )

    rules_response = client.get("/api/v1/teaching/evaluation/attention/rules")
    assert rules_response.status_code == 200, rules_response.text
    assert rules_response.json()["pass_band_percent"] == 5
    assert rules_response.json()["progress_rank_delta"] == 3

    target_response = client.post(
        "/api/v1/teaching/evaluation/targets",
        json={
            "student_id": students["李二"][0],
            "subject_name": "数学",
            "category": "稳定及格",
            "target_exam_id": math_nov["id"],
            "target_score": 62,
            "focus_subjects": ["数学", "函数"],
            "focus_points": "函数单调性",
            "follow_up_cycle": "每周跟进",
            "owner_name": "数学老师",
            "note": "课堂练习需跟进",
        },
    )
    assert target_response.status_code == 200, target_response.text
    target = target_response.json()
    assert target["student_name"] == "李二"
    assert target["target_score"] == 62
    assert target["target_score_rate"] == 62.0
    assert target["target_exam_name"] == "11月月考"
    assert target["focus_subjects"] == ["数学", "函数"]

    duplicate = client.post(
        "/api/v1/teaching/evaluation/targets",
        json={
            "student_id": students["李二"][0],
            "subject_name": "数学",
            "target_score": 70,
        },
    )
    assert duplicate.status_code == 409

    view_response = client.get(
        f"/api/v1/teaching/evaluation/attention?exam_id={math_nov['id']}"
    )
    assert view_response.status_code == 200, view_response.text
    view = view_response.json()
    assert view["summary"]["student_count"] == 7
    assert view["summary"]["attention_count"] == 3
    assert view["summary"]["target_count"] == 1
    assert view["summary"]["active_target_count"] == 1
    assert view["summary"]["progress_count"] == 1
    assert len(view["class_exams"]) == 5
    assert any(item["id"] == math_nov["id"] and item["is_current"] for item in view["class_exams"])
    assert view["students"][0]["student_name"] == "李二"

    by_name = _attention_students(view)
    assert _flag_codes(by_name["张一"]) == ["progress"]
    assert by_name["张一"]["rank_change"] == 4
    assert by_name["张一"]["score_rate_change"] == 16.0
    assert by_name["张一"]["needs_attention"] is False

    assert _flag_codes(by_name["李二"]) == ["pass_critical"]
    assert by_name["李二"]["needs_attention"] is True
    assert by_name["李二"]["target"]["category"] == "稳定及格"
    assert by_name["李二"]["target"]["target_score_rate"] == 62.0

    assert _flag_codes(by_name["王三"]) == ["multi_subject_fail", "multiple_fail"]
    assert _flag_codes(by_name["赵四"]) == ["subject_bias", "consecutive_regress"]
    assert _flag_codes(by_name["钱五"]) == []
    assert _flag_codes(by_name["孙六"]) == []
    assert by_name["吴七"]["status"] == "missing"
    assert by_name["吴七"]["flags"] == []
    assert by_name["吴七"]["score"] is None

    tag_counts = {item["code"]: item["count"] for item in view["summary"]["tag_counts"]}
    assert tag_counts["pass_critical"] == 1
    assert tag_counts["multi_subject_fail"] == 1
    assert tag_counts["subject_bias"] == 1
    assert tag_counts["consecutive_regress"] == 1
    assert tag_counts["multiple_fail"] == 1
    assert tag_counts["progress"] == 1

    update_rules = client.put(
        "/api/v1/teaching/evaluation/attention/rules",
        json={
            "pass_band_percent": 15,
            "multi_fail_count": 2,
            "subject_bias_percent": 20,
        },
    )
    assert update_rules.status_code == 200, update_rules.text
    assert update_rules.json()["pass_band_percent"] == 15

    updated_view = client.get(
        f"/api/v1/teaching/evaluation/attention?exam_id={math_nov['id']}"
    ).json()
    updated_by_name = _attention_students(updated_view)
    assert "pass_critical" in _flag_codes(updated_by_name["王三"])
    assert "pass_critical" in _flag_codes(updated_by_name["赵四"])
    updated_counts = {
        item["code"]: item["count"]
        for item in updated_view["summary"]["tag_counts"]
    }
    assert updated_counts["pass_critical"] == 3

    invalid_rules = client.put(
        "/api/v1/teaching/evaluation/attention/rules",
        json={"multi_fail_count": 5, "multi_fail_window": 3},
    )
    assert invalid_rules.status_code == 400

    patched_target = client.patch(
        f"/api/v1/teaching/evaluation/targets/{target['id']}",
        json={
            "target_score_rate": 70,
            "status": "paused",
            "next_follow_up_on": "2027-01-05",
            "note": "已与家长沟通",
        },
    )
    assert patched_target.status_code == 200, patched_target.text
    patched = patched_target.json()
    assert patched["target_score_rate"] == 70.0
    assert patched["target_score"] == 70.0
    assert patched["status"] == "paused"
    assert patched["next_follow_up_on"] == "2027-01-05"

    filtered_targets = client.get(
        "/api/v1/teaching/evaluation/targets",
        params={
            "class_id": class_id,
            "subject_name": "数学",
            "status": "paused",
        },
    )
    assert filtered_targets.status_code == 200, filtered_targets.text
    assert [item["id"] for item in filtered_targets.json()] == [target["id"]]

    deleted = client.delete(f"/api/v1/teaching/evaluation/targets/{target['id']}")
    assert deleted.status_code == 204
    after_delete = client.get(
        f"/api/v1/teaching/evaluation/attention?exam_id={math_nov['id']}"
    ).json()
    assert after_delete["summary"]["target_count"] == 0
    assert _attention_students(after_delete)["李二"]["target"] is None


def test_attention_view_requires_valid_exam(client: TestClient, teacher: User) -> None:
    _login(client)
    missing = client.get("/api/v1/teaching/evaluation/attention?exam_id=missing")
    assert missing.status_code == 404
    empty = client.get("/api/v1/teaching/evaluation/attention")
    assert empty.status_code == 422
