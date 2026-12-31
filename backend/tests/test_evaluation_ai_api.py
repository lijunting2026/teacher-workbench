"""S9-7 AI 可选增强接口测试。"""

from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models import SchoolClass, Student, User
from app.services import ai_service

PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2nWQAAAAASUVORK5CYII="
)
PNG_DATA_URL = "da" + "ta:image/png;base64," + PNG_BASE64


@pytest.fixture(autouse=True)
def _clear_ai_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "DEEPSEEK_API_KEY",
        "DEEPSEEK_BASE_URL",
        "DEEPSEEK_MODEL",
        "DEEPSEEK_VISION_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)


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


def _seed_class(
    session_factory,
    teacher: User,
) -> tuple[str, dict[str, tuple[str, str]]]:
    with session_factory() as db:
        school_class = SchoolClass(grade_name="高二", name="高二4班", class_no=4)
        db.add(school_class)
        db.flush()
        students: dict[str, tuple[str, str]] = {}
        for index, name in enumerate(["张一", "李二", "王三"], start=1):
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


def _create_exam_and_paper(
    client: TestClient,
    class_id: str,
) -> tuple[dict, dict]:
    exam_response = client.post(
        "/api/v1/teaching/exams",
        json={
            "class_id": class_id,
            "name": "10月月考",
            "subject_name": "数学",
            "exam_date": "2026-10-20",
            "full_score": 100,
            "pass_score": 60,
        },
    )
    assert exam_response.status_code == 200, exam_response.text
    exam = exam_response.json()

    paper_response = client.post(
        "/api/v1/teaching/assessment-papers",
        json={
            "exam_id": exam["id"],
            "title": "10月月考数学试卷",
            "paper_type": "exam",
            "paper_date": "2026-10-20",
            "questions": [
                {
                    "question_no": "1",
                    "question_type": "choice",
                    "prompt": "判断函数单调性",
                    "options": ["A. 增大", "B. 减小", "C. 不变", "D. 无法判断"],
                    "answer": "B",
                    "score": 5,
                    "knowledge_points": ["函数的单调性"],
                },
                {
                    "question_no": "2",
                    "question_type": "solution",
                    "prompt": "证明导函数与单调性的关系",
                    "answer": "略",
                    "score": 10,
                    "sub_scores": "3+3+4",
                    "knowledge_points": ["导数"],
                },
                {
                    "question_no": "3",
                    "question_type": "blank",
                    "prompt": "写出单调递增区间",
                    "answer": "x>0",
                    "score": 4,
                    "knowledge_points": ["单调性"],
                },
            ],
        },
    )
    assert paper_response.status_code == 200, paper_response.text
    return exam, paper_response.json()


def _create_confirmed_record(
    client: TestClient,
    paper: dict,
    *,
    student_id: str,
) -> None:
    by_no = {item["question_no"]: item["id"] for item in paper["questions"]}
    response = client.post(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records",
        json={
            "student_id": student_id,
            "status": "confirmed",
            "items": [
                {"question_id": by_no["1"], "student_answer": "A"},
                {
                    "question_id": by_no["2"],
                    "student_answer": "只写了部分步骤",
                    "awarded_parts": [1, 1, 2],
                },
                {"question_id": by_no["3"], "student_answer": "x<0"},
            ],
        },
    )
    assert response.status_code == 200, response.text


class FakeResponse:
    def __init__(self, content: str) -> None:
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        payload = {"choices": [{"message": {"content": self.content}}]}
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _fake_ai(monkeypatch: pytest.MonkeyPatch, payloads: list[dict]) -> list[dict]:
    queue = list(payloads)
    captured: list[dict] = []

    def fake_urlopen(request, timeout=0):
        captured.append(json.loads(request.data.decode("utf-8")))
        return FakeResponse(json.dumps(queue.pop(0), ensure_ascii=False))

    monkeypatch.setattr(ai_service.urllib_request, "urlopen", fake_urlopen)
    return captured


def test_ai_without_key_returns_prompts_and_never_writes_formal_data(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    exam, paper = _create_exam_and_paper(client, class_id)
    student_id, _student_no = students["张一"]
    _create_confirmed_record(client, paper, student_id=student_id)
    by_no = {item["question_no"]: item for item in paper["questions"]}

    status = client.get("/api/v1/teaching/evaluation/ai/status")
    assert status.status_code == 200, status.text
    assert status.json()["available"] is False
    assert status.json()["prompt_fallback"] is True

    grading = client.post(
        "/api/v1/teaching/evaluation/ai/grading-draft",
        json={
            "paper_id": paper["id"],
            "student_id": student_id,
            "student_answer_text": "张一 13800138000 选 A，解答只写了部分步骤",
        },
    )
    assert grading.status_code == 200, grading.text
    grading_data = grading.json()
    assert grading_data["mode"] == "prompt"
    assert grading_data["draft"] is None
    assert grading_data["degraded"] is True
    assert "学生01" in grading_data["prompt"]
    assert "张一" not in grading_data["prompt"]
    assert "13800138000" not in grading_data["prompt"]

    lecture = client.post(
        "/api/v1/teaching/evaluation/ai/lecture-outline",
        json={"exam_id": exam["id"]},
    )
    assert lecture.status_code == 200, lecture.text
    assert lecture.json()["mode"] == "prompt"
    assert "张一" not in lecture.json()["prompt"]
    assert "weak_questions" in lecture.json()["prompt"]

    practice = client.post(
        "/api/v1/teaching/evaluation/ai/practice-draft",
        json={
            "question_id": by_no["1"]["id"],
            "exam_id": exam["id"],
            "count": 3,
            "layer_mode": "layered",
        },
    )
    assert practice.status_code == 200, practice.text
    assert practice.json()["mode"] == "prompt"
    assert "变式练习题" in practice.json()["prompt"]

    comment = client.post(
        "/api/v1/teaching/evaluation/ai/student-comment",
        json={"student_id": student_id, "subject_name": "数学"},
    )
    assert comment.status_code == 200, comment.text
    assert comment.json()["mode"] == "prompt"
    assert "学生01" in comment.json()["prompt"]
    assert "张一" not in comment.json()["prompt"]

    plan = client.post(
        "/api/v1/teaching/evaluation/ai/tutoring-plan",
        json={
            "student_id": student_id,
            "exam_id": exam["id"],
            "subject_name": "数学",
        },
    )
    assert plan.status_code == 200, plan.text
    assert plan.json()["mode"] == "prompt"
    assert "学生01" in plan.json()["prompt"]
    assert "张一" not in plan.json()["prompt"]

    records = client.get(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records"
    )
    assert records.status_code == 200
    assert len(records.json()) == 1


def test_ai_api_returns_drafts_restores_student_names_and_keeps_drafts_unwritten(
    client: TestClient,
    teacher: User,
    session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    exam, paper = _create_exam_and_paper(client, class_id)
    student_id, _student_no = students["张一"]
    _create_confirmed_record(client, paper, student_id=student_id)
    by_no = {item["question_no"]: item for item in paper["questions"]}
    question_id = by_no["1"]["id"]

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    monkeypatch.setenv("DEEPSEEK_VISION_MODEL", "deepseek-vl-test")
    captured = _fake_ai(
        monkeypatch,
        [
            {
                "recognized_text": "学生01 作答",
                "items": [
                    {
                        "question_id": by_no["1"]["id"],
                        "student_answer": "A",
                        "reason": "选择题作答为 A",
                        "confidence": "high",
                    },
                    {
                        "question_id": by_no["2"]["id"],
                        "student_answer": "学生01 写了部分步骤",
                        "awarded_parts": [3, 2, 2],
                        "reason": "步骤基本完整",
                        "confidence": "medium",
                    },
                    {
                        "question_no": "3",
                        "student_answer": "x>0",
                        "reason": "填空题识别",
                        "confidence": "low",
                    },
                ],
                "note": "需逐题核对",
            },
            {
                "title": "函数与导数讲评",
                "overview": "本次错误集中在单调性和导数步骤。",
                "objectives": ["厘清单调性定义", "规范导数证明步骤"],
                "key_points": ["定义域", "作差变形"],
                "common_errors": [
                    {
                        "question_no": "2",
                        "knowledge_points": ["导数"],
                        "error_pattern": "步骤不完整",
                        "teaching_strategy": "用评分量表逐问核对",
                    }
                ],
                "structure": [
                    {
                        "stage": "错因诊断",
                        "minutes": 8,
                        "content": "对比典型作答",
                        "interaction": "学生找出失分点",
                    }
                ],
                "board_design": "定义—变形—结论",
                "homework": ["完成同类变式 2 题"],
                "remediation": ["面批 3 名学生"],
                "cautions": ["需教师补充课堂观察"],
            },
            {
                "variants": [
                    {
                        "prompt": "变式一：判断函数单调性",
                        "question_type": "choice",
                        "options": ["A. 增", "B. 减"],
                        "answer": "A",
                        "explanation": "根据定义判断。",
                        "knowledge_points": ["函数的单调性"],
                        "difficulty": "easy",
                        "score": 5,
                        "layer": "基础巩固",
                    },
                    {
                        "prompt": "变式二：证明函数单调性",
                        "question_type": "solution",
                        "answer": "利用定义作差",
                        "explanation": "作差后判断符号。",
                        "knowledge_points": ["函数的单调性"],
                        "difficulty": "hard",
                        "score": 12,
                        "layer": "拓展迁移",
                    },
                ],
                "notes": ["先基础后提升"],
                "warnings": [],
            },
            {
                "comment": "学生01在函数单调性基础题上较稳定，导数证明步骤仍需规范。",
                "strengths": ["学生01 基础题得分稳定"],
                "growth_areas": ["导数证明步骤"],
                "suggestions": ["每周完成 2 道分问证明题并自评"],
                "homework_focus": "函数单调性定义与导数证明",
                "cautions": ["需教师补充课堂表现"],
            },
            {
                "goal": "帮助学生01在 4 周内稳定函数单调性与导数证明得分。",
                "current_status": "基础题较好，证明题步骤不完整。",
                "strengths": ["定义理解较扎实"],
                "weaknesses": ["分问书写不完整"],
                "weekly_plan": [
                    {
                        "week": "第1周",
                        "focus": "规范书写",
                        "tasks": ["重做 2 道错题", "口述证明思路"],
                        "check": "能独立写出完整步骤",
                    }
                ],
                "practice_strategy": ["基础题与变式题交替"],
                "follow_up": ["每两周面批一次"],
                "cautions": ["需教师补充课堂参与情况"],
            },
        ],
    )

    grading = client.post(
        "/api/v1/teaching/evaluation/ai/grading-draft",
        json={
            "paper_id": paper["id"],
            "student_id": student_id,
            "student_answer_text": "张一 13800138000 450102200801011234 选 A",
        },
    )
    assert grading.status_code == 200, grading.text
    grading_data = grading.json()
    assert grading_data["mode"] == "api"
    assert grading_data["privacy"]["restored"] is True
    assert grading_data["privacy"]["student_count"] == 3
    items = {item["question_no"]: item for item in grading_data["draft"]["items"]}
    assert items["1"]["suggested_score"] == 0
    assert items["2"]["suggested_score"] == 7
    assert items["2"]["awarded_parts"] == [3, 2, 2]
    assert "张一" in items["2"]["student_answer"]
    assert items["3"]["suggested_score"] == 4

    records = client.get(
        f"/api/v1/teaching/assessment-papers/{paper['id']}/grading-records"
    )
    assert records.status_code == 200
    assert len(records.json()) == 1

    lecture = client.post(
        "/api/v1/teaching/evaluation/ai/lecture-outline",
        json={"exam_id": exam["id"]},
    )
    assert lecture.status_code == 200, lecture.text
    lecture_data = lecture.json()
    assert lecture_data["mode"] == "api"
    assert lecture_data["draft"]["title"] == "函数与导数讲评"
    assert lecture_data["draft"]["common_errors"][0]["question_no"] == "2"

    practice = client.post(
        "/api/v1/teaching/evaluation/ai/practice-draft",
        json={
            "question_id": question_id,
            "exam_id": exam["id"],
            "count": 2,
            "layer_mode": "layered",
        },
    )
    assert practice.status_code == 200, practice.text
    practice_data = practice.json()
    assert practice_data["mode"] == "api"
    assert [item["layer"] for item in practice_data["draft"]["variants"]] == [
        "基础巩固",
        "拓展迁移",
    ]

    comment = client.post(
        "/api/v1/teaching/evaluation/ai/student-comment",
        json={
            "student_id": student_id,
            "subject_name": "数学",
            "extra_notes": "张一最近主动提问。",
        },
    )
    assert comment.status_code == 200, comment.text
    comment_data = comment.json()
    assert comment_data["mode"] == "api"
    assert "张一" in comment_data["draft"]["comment"]
    assert "学生01" not in comment_data["draft"]["comment"]
    assert "张一" in comment_data["draft"]["strengths"][0]

    plan = client.post(
        "/api/v1/teaching/evaluation/ai/tutoring-plan",
        json={
            "student_id": student_id,
            "exam_id": exam["id"],
            "subject_name": "数学",
        },
    )
    assert plan.status_code == 200, plan.text
    plan_data = plan.json()
    assert plan_data["mode"] == "api"
    assert "张一" in plan_data["draft"]["goal"]
    assert plan_data["draft"]["weekly_plan"][0]["week"] == "第1周"

    assert len(captured) == 5
    for payload in captured:
        serialized = json.dumps(payload, ensure_ascii=False)
        assert "张一" not in serialized
        assert "李二" not in serialized
        assert "13800138000" not in serialized
        assert "450102200801011234" not in serialized
        assert payload["messages"][0]["role"] == "system"

    invalid_paste = client.post(
        "/api/v1/teaching/evaluation/ai/lecture-outline",
        json={
            "exam_id": exam["id"],
            "mode": "paste",
            "pasted_result": "这不是 JSON",
        },
    )
    assert invalid_paste.status_code == 400
    assert "JSON" in invalid_paste.json()["detail"]

    prompt_mode = client.post(
        "/api/v1/teaching/evaluation/ai/lecture-outline",
        json={"exam_id": exam["id"], "mode": "prompt"},
    )
    assert prompt_mode.status_code == 200, prompt_mode.text
    assert prompt_mode.json()["mode"] == "prompt"
    assert prompt_mode.json()["draft"] is None
    assert len(captured) == 5

    paste = client.post(
        "/api/v1/teaching/evaluation/ai/student-comment",
        json={
            "student_id": student_id,
            "subject_name": "数学",
            "mode": "paste",
            "pasted_result": json.dumps(
                {
                    "comment": "学生01近期函数基础题稳定。",
                    "strengths": ["学生01 计算准确"],
                    "cautions": ["需教师补充课堂表现"],
                },
                ensure_ascii=False,
            ),
        },
    )
    assert paste.status_code == 200, paste.text
    paste_data = paste.json()
    assert paste_data["mode"] == "paste"
    assert paste_data["privacy"]["restored"] is True
    assert "张一" in paste_data["draft"]["comment"]
    assert "学生01" not in paste_data["draft"]["comment"]
    assert len(captured) == 5


def test_ai_vision_payload_and_image_validation(
    client: TestClient,
    teacher: User,
    session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    _exam, paper = _create_exam_and_paper(client, class_id)
    student_id, _student_no = students["张一"]
    by_no = {item["question_no"]: item for item in paper["questions"]}

    bad_mime = client.post(
        "/api/v1/teaching/evaluation/ai/grading-draft",
        json={
            "paper_id": paper["id"],
            "student_id": student_id,
            "image_data_url": "image/png;base64,AAAA",
        },
    )
    assert bad_mime.status_code == 400

    bad_magic = client.post(
        "/api/v1/teaching/evaluation/ai/grading-draft",
        json={
            "paper_id": paper["id"],
            "student_id": student_id,
            "image_data_url": "da" + "ta:image/png;base64,QUJD",
        },
    )
    assert bad_magic.status_code == 400
    assert "PNG" in bad_magic.json()["detail"]

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("DEEPSEEK_VISION_MODEL", "deepseek-vl-test")
    captured = _fake_ai(
        monkeypatch,
        [
            {
                "recognized_text": "图片识别完成",
                "items": [
                    {
                        "question_id": by_no["1"]["id"],
                        "student_answer": "B",
                        "confidence": "high",
                    }
                ],
            }
        ],
    )
    response = client.post(
        "/api/v1/teaching/evaluation/ai/grading-draft",
        json={
            "paper_id": paper["id"],
            "student_id": student_id,
            "image_data_url": PNG_DATA_URL,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["mode"] == "api"
    assert data["model"] == "deepseek-vl-test"
    assert data["draft"]["items"][0]["suggested_score"] == 5
    assert len(captured) == 1
    request_data = captured[0]
    assert request_data["model"] == "deepseek-vl-test"
    assert isinstance(request_data["messages"][1]["content"], list)
    assert request_data["messages"][1]["content"][1]["type"] == "image_url"
    assert "response_format" not in request_data


def test_ai_endpoints_are_scoped_to_teacher(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    exam, paper = _create_exam_and_paper(client, class_id)
    student_id, _student_no = students["张一"]
    by_no = {item["question_no"]: item for item in paper["questions"]}

    with session_factory() as db:
        db.add(
            User(
                username="other_ai_teacher",
                display_name="其他教师",
                password_hash=hash_password("teacher123"),
            )
        )
        db.commit()

    client.post("/api/v1/auth/logout")
    _login(client, "other_ai_teacher", "teacher123")

    checks = [
        (
            "/api/v1/teaching/evaluation/ai/grading-draft",
            {"paper_id": paper["id"], "student_id": student_id},
        ),
        (
            "/api/v1/teaching/evaluation/ai/lecture-outline",
            {"exam_id": exam["id"]},
        ),
        (
            "/api/v1/teaching/evaluation/ai/practice-draft",
            {"question_id": by_no["1"]["id"]},
        ),
        (
            "/api/v1/teaching/evaluation/ai/student-comment",
            {"student_id": student_id},
        ),
        (
            "/api/v1/teaching/evaluation/ai/tutoring-plan",
            {"student_id": student_id},
        ),
    ]
    for path, payload in checks:
        response = client.post(path, json=payload)
        assert response.status_code == 404, (path, response.text)
