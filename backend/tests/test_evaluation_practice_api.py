"""S9-6 重练接口测试：题库、同类题生成、练习篮组题与 A4 打印衔接。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models import SchoolClass, Student, User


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


def _create_exam(client: TestClient, class_id: str) -> dict:
    response = client.post(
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
    assert response.status_code == 200, response.text
    return response.json()


def _create_knowledge_tree(client: TestClient) -> None:
    root = client.post(
        "/api/v1/teaching/knowledge-points",
        json={"name": "函数", "subject_name": "数学", "sort_order": 1},
    )
    assert root.status_code == 200, root.text
    child = client.post(
        "/api/v1/teaching/knowledge-points",
        json={
            "name": "单调性",
            "subject_name": "数学",
            "parent_id": root.json()["id"],
            "aliases": ["函数的单调性"],
        },
    )
    assert child.status_code == 200, child.text
    derivative = client.post(
        "/api/v1/teaching/knowledge-points",
        json={
            "name": "导数",
            "subject_name": "数学",
            "parent_id": root.json()["id"],
        },
    )
    assert derivative.status_code == 200, derivative.text


def _create_paper(
    client: TestClient,
    exam_id: str,
    *,
    prefix: str = "【S9-6测试】",
) -> dict:
    response = client.post(
        "/api/v1/teaching/assessment-papers",
        json={
            "exam_id": exam_id,
            "title": f"{prefix}10月月考数学试卷",
            "paper_type": "exam",
            "paper_date": "2026-10-20",
            "questions": [
                {
                    "question_no": "1",
                    "question_type": "choice",
                    "prompt": f"{prefix}判断函数单调性",
                    "options": ["A. 增大", "B. 减小", "C. 不变", "D. 无法判断"],
                    "answer": "B",
                    "score": 5,
                    "knowledge_points": ["函数的单调性"],
                    "difficulty": "medium",
                    "explanation": "根据定义判断单调性。",
                },
                {
                    "question_no": "2",
                    "question_type": "choice",
                    "prompt": f"{prefix}求函数单调区间",
                    "options": ["A. (0,1)", "B. (1,2)", "C. (0,+∞)", "D. R"],
                    "answer": "C",
                    "score": 5,
                    "knowledge_points": ["单调性"],
                    "difficulty": "medium",
                },
                {
                    "question_no": "3",
                    "question_type": "blank",
                    "prompt": f"{prefix}写出单调递增区间",
                    "answer": "x>0",
                    "score": 4,
                    "knowledge_points": ["单调性"],
                    "difficulty": "easy",
                },
                {
                    "question_no": "4",
                    "question_type": "solution",
                    "prompt": f"{prefix}证明导函数与单调性的关系",
                    "answer": "略",
                    "score": 10,
                    "knowledge_points": ["导数"],
                    "difficulty": "hard",
                },
            ],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _post_wrong_record(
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
                {"question_id": by_no["2"], "student_answer": "B"},
                {"question_id": by_no["3"], "student_answer": "x<0"},
            ],
        },
    )
    assert response.status_code == 200, response.text


def _create_bank_item(
    client: TestClient,
    *,
    prompt: str,
    question_type: str,
    knowledge_points: list[str],
    answer: str = "B",
    difficulty: str = "medium",
    score: float = 5,
    options: list[str] | None = None,
    explanation: str = "",
) -> dict:
    response = client.post(
        "/api/v1/teaching/evaluation/practice/bank",
        json={
            "subject_name": "数学",
            "question_type": question_type,
            "prompt": prompt,
            "options": options or [],
            "answer": answer,
            "explanation": explanation,
            "knowledge_points": knowledge_points,
            "difficulty": difficulty,
            "score": score,
            "source": "manual",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_question_bank_import_crud_and_owner_scope(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, _students = _seed_class(session_factory, teacher)
    exam = _create_exam(client, class_id)
    _create_knowledge_tree(client)
    _create_paper(client, exam["id"])

    empty = client.get("/api/v1/teaching/evaluation/practice/bank")
    assert empty.status_code == 200
    assert empty.json() == []

    manual = _create_bank_item(
        client,
        prompt="【手工题】函数单调性判断",
        question_type="choice",
        knowledge_points=["函数的单调性"],
        options=["A. 对", "B. 错"],
        answer="A",
        explanation="直接用定义判断。",
    )
    assert manual["question_type_label"] == "单选题"
    assert manual["knowledge_points"] == ["函数的单调性"]

    listing = client.get(
        "/api/v1/teaching/evaluation/practice/bank",
        params={"question_type": "choice", "keyword": "单调性"},
    )
    assert listing.status_code == 200, listing.text
    assert [item["id"] for item in listing.json()] == [manual["id"]]

    no_match = client.get(
        "/api/v1/teaching/evaluation/practice/bank",
        params={"question_type": "solution"},
    )
    assert no_match.status_code == 200
    assert no_match.json() == []

    updated = client.patch(
        f"/api/v1/teaching/evaluation/practice/bank/{manual['id']}",
        json={"score": 6, "difficulty": "hard", "explanation": "更新后的解析"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["score"] == 6
    assert updated.json()["difficulty"] == "hard"
    assert updated.json()["explanation"] == "更新后的解析"

    imported = client.post(
        "/api/v1/teaching/evaluation/practice/bank/import-exam",
        json={"exam_id": exam["id"]},
    )
    assert imported.status_code == 200, imported.text
    imported_data = imported.json()
    assert imported_data["added_count"] == 4
    assert imported_data["skipped_count"] == 0
    assert imported_data["bank_count"] == 5

    imported_again = client.post(
        "/api/v1/teaching/evaluation/practice/bank/import-exam",
        json={"exam_id": exam["id"]},
    )
    assert imported_again.status_code == 200, imported_again.text
    assert imported_again.json()["added_count"] == 0
    assert imported_again.json()["skipped_count"] == 4

    deleted = client.delete(
        f"/api/v1/teaching/evaluation/practice/bank/{manual['id']}"
    )
    assert deleted.status_code == 204
    owned_items = client.get("/api/v1/teaching/evaluation/practice/bank").json()
    assert len(owned_items) == 4
    owned_item_id = owned_items[0]["id"]

    with session_factory() as db:
        db.add(
            User(
                username="teacher2",
                display_name="另一位教师",
                password_hash=hash_password("teacher123"),
            )
        )
        db.commit()
    _login(client, "teacher2")
    other_list = client.get("/api/v1/teaching/evaluation/practice/bank")
    assert other_list.status_code == 200
    assert other_list.json() == []
    other_update = client.patch(
        f"/api/v1/teaching/evaluation/practice/bank/{owned_item_id}",
        json={"score": 9},
    )
    assert other_update.status_code == 404
    other_delete = client.delete(
        f"/api/v1/teaching/evaluation/practice/bank/{owned_item_id}"
    )
    assert other_delete.status_code == 404


def test_practice_basket_from_wrong_to_print_and_usage(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    exam = _create_exam(client, class_id)
    _create_knowledge_tree(client)
    paper = _create_paper(client, exam["id"])
    _post_wrong_record(client, paper, student_id=students["张一"][0])
    first_question = next(
        item for item in paper["questions"] if item["question_no"] == "1"
    )

    best = _create_bank_item(
        client,
        prompt="【题库】同类函数单调性选择题",
        question_type="choice",
        knowledge_points=["函数的单调性"],
        options=["A. 增", "B. 减", "C. 不变", "D. 其他"],
        answer="A",
        explanation="利用定义判断。",
    )
    _create_bank_item(
        client,
        prompt="【题库】单调性填空题",
        question_type="blank",
        knowledge_points=["单调性"],
        answer="(0,+∞)",
        score=4,
    )
    _create_bank_item(
        client,
        prompt="【题库】单调性解答题",
        question_type="solution",
        knowledge_points=["单调性"],
        answer="略",
        score=10,
    )
    _create_bank_item(
        client,
        prompt="【题库】导数选择题",
        question_type="choice",
        knowledge_points=["导数"],
        options=["A. 1", "B. 2", "C. 3", "D. 4"],
        answer="B",
    )

    generated = client.post(
        "/api/v1/teaching/evaluation/practice/basket/from-wrong-question",
        json={
            "question_id": first_question["id"],
            "exam_id": exam["id"],
            "similar_count": 2,
        },
    )
    assert generated.status_code == 200, generated.text
    data = generated.json()
    assert data["added_count"] == 3
    assert data["skipped_original"] is False
    items = data["basket"]["items"]
    assert len(items) == 3
    by_type = {item["source_type"]: item for item in items}
    assert by_type["original"]["prompt"] == first_question["prompt"]
    assert by_type["original"]["source_question_id"] == first_question["id"]
    assert "来自本次正式错题" in by_type["original"]["match_reason"]
    similar_items = [item for item in items if item["source_type"] == "similar"]
    assert len(similar_items) == 2
    assert similar_items[0]["bank_item_id"] == best["id"]
    assert "同知识点：单调性" in similar_items[0]["match_reason"]
    assert "同题型：单选题" in similar_items[0]["match_reason"]

    repeated = client.post(
        "/api/v1/teaching/evaluation/practice/basket/from-wrong-question",
        json={
            "question_id": first_question["id"],
            "exam_id": exam["id"],
            "similar_count": 2,
        },
    )
    assert repeated.status_code == 200, repeated.text
    repeated_data = repeated.json()
    assert repeated_data["added_count"] == 0
    assert repeated_data["skipped_original"] is True
    assert repeated_data["notes"]

    variant = client.post(
        "/api/v1/teaching/evaluation/practice/basket/items",
        json={
            "source_type": "variant",
            "prompt": "【变式题】判断复合函数单调性",
            "question_type": "solution",
            "answer": "先拆分内外层函数再判断。",
            "explanation": "同增异减。",
            "knowledge_points": ["单调性"],
            "difficulty": "medium",
            "score": 10,
        },
    )
    assert variant.status_code == 200, variant.text
    variant_id = variant.json()["id"]
    assert variant.json()["source_type_label"] == "变式题"

    duplicate_bank = client.post(
        "/api/v1/teaching/evaluation/practice/basket/items",
        json={"bank_item_id": best["id"]},
    )
    assert duplicate_bank.status_code == 400
    assert "已在练习篮" in duplicate_bank.json()["detail"]

    moved = client.patch(
        f"/api/v1/teaching/evaluation/practice/basket/items/{variant_id}",
        json={"position": 0},
    )
    assert moved.status_code == 200, moved.text
    basket_after_move = client.get(
        "/api/v1/teaching/evaluation/practice/basket"
    ).json()
    assert basket_after_move["items"][0]["id"] == variant_id
    assert [item["position"] for item in basket_after_move["items"]] == [0, 1, 2, 3]

    printed = client.post(
        "/api/v1/teaching/evaluation/practice/basket/to-print",
        json={
            "title": "【S9-6测试】巩固练习",
            "class_name": "高二4班",
            "orientation": "landscape",
            "margin_mm": 12,
            "show_answer_card": False,
            "show_answer_page": True,
        },
    )
    assert printed.status_code == 200, printed.text
    document = printed.json()
    assert document["doc_type"] == "practice"
    assert document["orientation"] == "landscape"
    assert document["margin_mm"] == 12
    assert document["show_answer_card"] is False
    assert document["show_answer_page"] is True
    assert document["question_count"] == 4
    assert document["total_score"] == 24.0
    print_types = [item["question_type"] for item in document["questions"]]
    assert print_types == ["solution", "choice", "choice", "fill"]
    assert "先拆分内外层函数再判断。" in document["answer_content"]
    assert "解析：同增异减。" in document["answer_content"]

    practice_docs = client.get(
        "/api/v1/teaching/print-documents",
        params={"doc_type": "practice"},
    )
    assert practice_docs.status_code == 200, practice_docs.text
    assert any(item["id"] == document["id"] for item in practice_docs.json())

    bank_after_print = client.get(
        "/api/v1/teaching/evaluation/practice/bank",
        params={"keyword": "同类函数单调性选择题"},
    ).json()
    assert bank_after_print[0]["usage_count"] == 1
    assert bank_after_print[0]["last_used_at"] is not None

    removed = client.delete(
        f"/api/v1/teaching/evaluation/practice/basket/items/{variant_id}"
    )
    assert removed.status_code == 204
    after_remove = client.get("/api/v1/teaching/evaluation/practice/basket").json()
    assert after_remove["count"] == 3
    assert [item["position"] for item in after_remove["items"]] == [0, 1, 2]

    cleared = client.post("/api/v1/teaching/evaluation/practice/basket/clear")
    assert cleared.status_code == 204
    empty_basket = client.get("/api/v1/teaching/evaluation/practice/basket").json()
    assert empty_basket["count"] == 0
    empty_print = client.post(
        "/api/v1/teaching/evaluation/practice/basket/to-print",
        json={"title": "空练习"},
    )
    assert empty_print.status_code == 400


def test_practice_without_bank_keeps_original_and_needs_no_ai(
    client: TestClient,
    teacher: User,
    session_factory,
) -> None:
    _login(client)
    class_id, students = _seed_class(session_factory, teacher)
    exam = _create_exam(client, class_id)
    paper = _create_paper(client, exam["id"])
    _post_wrong_record(client, paper, student_id=students["张一"][0])
    first_question = next(
        item for item in paper["questions"] if item["question_no"] == "1"
    )

    generated = client.post(
        "/api/v1/teaching/evaluation/practice/basket/from-wrong-question",
        json={
            "question_id": first_question["id"],
            "exam_id": exam["id"],
            "similar_count": 2,
        },
    )
    assert generated.status_code == 200, generated.text
    data = generated.json()
    assert data["added_count"] == 1
    assert data["basket"]["count"] == 1
    assert data["basket"]["items"][0]["source_type"] == "original"
    assert any("题库中暂无可用同类题" in note for note in data["notes"])

    printed = client.post(
        "/api/v1/teaching/evaluation/practice/basket/to-print",
        json={"title": "无题库巩固练习", "show_answer_page": True},
    )
    assert printed.status_code == 200, printed.text
    document = printed.json()
    assert document["doc_type"] == "practice"
    assert document["question_count"] == 1
    assert "根据定义判断单调性" in document["answer_content"]
