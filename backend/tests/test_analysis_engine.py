"""教学评价分析引擎测试：四维聚合、常见错误答案与知识树向上汇总。"""

from __future__ import annotations

from datetime import date

from app.services.analysis_engine import (
    AttemptFact,
    KnowledgeNode,
    normalize_knowledge_label,
    summarize_attempts,
)


def _fact(
    *,
    record_id: str,
    student_id: str,
    student_no: str,
    student_name: str,
    question_id: str,
    question_no: str,
    question_type: str = "choice",
    score: float,
    full_score: float = 5,
    is_wrong: bool,
    is_blank: bool = False,
    student_answer: str = "B",
    normalized_answer: str = "B",
    knowledge_points: tuple[str, ...] = (),
    paper_date: date = date(2026, 10, 1),
    paper_id: str = "paper-1",
    subject_name: str = "数学",
) -> AttemptFact:
    return AttemptFact(
        paper_id=paper_id,
        paper_title="10月月考",
        paper_type="exam",
        subject_name=subject_name,
        paper_date=paper_date,
        exam_id="exam-1",
        exam_name="10月月考",
        class_id="class-1",
        class_name="高二4班",
        record_id=record_id,
        student_id=student_id,
        student_no=student_no,
        student_name=student_name,
        question_id=question_id,
        question_no=question_no,
        question_type=question_type,
        prompt=f"题目{question_no}",
        full_score=full_score,
        score=score,
        is_wrong=is_wrong,
        is_blank=is_blank,
        is_full_mark=not is_wrong and score >= full_score,
        student_answer=student_answer,
        normalized_answer=normalized_answer,
        knowledge_points=knowledge_points,
    )


def test_normalize_knowledge_label() -> None:
    assert normalize_knowledge_label(" 函数　单调性 ") == "函数单调性"
    assert normalize_knowledge_label("ＡＢＣ") == "abc"


def test_attempt_summary_four_dimensions_and_common_errors() -> None:
    nodes = [
        KnowledgeNode("root", "函数", None, subject_name="数学", sort_order=1),
        KnowledgeNode(
            "child",
            "单调性",
            "root",
            aliases=("单调性证明",),
            subject_name="数学",
            sort_order=1,
        ),
        KnowledgeNode("deriv", "导数", None, subject_name="数学", sort_order=2),
    ]
    facts = [
        _fact(
            record_id="r1",
            student_id="s1",
            student_no="01",
            student_name="张一",
            question_id="q1",
            question_no="1",
            score=0,
            is_wrong=True,
            student_answer="A",
            normalized_answer="A",
            knowledge_points=("函数",),
        ),
        _fact(
            record_id="r2",
            student_id="s2",
            student_no="02",
            student_name="李二",
            question_id="q1",
            question_no="1",
            score=5,
            is_wrong=False,
            student_answer="B",
            normalized_answer="B",
            knowledge_points=("函数",),
        ),
        _fact(
            record_id="r3",
            student_id="s3",
            student_no="03",
            student_name="王三",
            question_id="q1",
            question_no="1",
            score=0,
            is_wrong=True,
            is_blank=True,
            student_answer="",
            normalized_answer="",
            knowledge_points=("函数",),
        ),
        _fact(
            record_id="r4",
            student_id="s1",
            student_no="01",
            student_name="张一",
            question_id="q2",
            question_no="2",
            question_type="blank",
            score=6,
            full_score=10,
            is_wrong=True,
            student_answer="0.5;x=2",
            normalized_answer="0.5; x=2",
            knowledge_points=("函数", "单调性证明"),
        ),
        _fact(
            record_id="r5",
            student_id="s2",
            student_no="02",
            student_name="李二",
            question_id="q2",
            question_no="2",
            question_type="blank",
            score=10,
            full_score=10,
            is_wrong=False,
            student_answer="0.5;x=1",
            normalized_answer="0.5; x=1",
            knowledge_points=("单调性证明",),
        ),
        _fact(
            record_id="r6",
            student_id="s1",
            student_no="01",
            student_name="张一",
            question_id="q3",
            question_no="3",
            question_type="solution",
            score=5,
            full_score=10,
            is_wrong=True,
            student_answer="步骤略",
            normalized_answer="步骤略",
            knowledge_points=("未收录知识点",),
        ),
        _fact(
            record_id="r7",
            student_id="s1",
            student_no="01",
            student_name="张一",
            question_id="q4",
            question_no="4",
            score=5,
            is_wrong=False,
            student_answer="B",
            normalized_answer="B",
            knowledge_points=(),
        ),
    ]

    result = summarize_attempts(facts, nodes)
    summary = result["summary"]
    assert summary["paper_count"] == 1
    assert summary["record_count"] == 7
    assert summary["student_count"] == 3
    assert summary["question_count"] == 4
    assert summary["attempts"] == 7
    assert summary["wrong_count"] == 4
    assert summary["wrong_rate"] == 57.1
    assert summary["untagged_attempts"] == 1

    by_question = {item["question_no"]: item for item in result["by_question"]}
    q1 = by_question["1"]
    assert q1["attempts"] == 3
    assert q1["wrong_count"] == 2
    assert q1["wrong_rate"] == 66.7
    assert q1["score_rate"] == 33.3
    assert q1["average_score"] == 1.67
    errors = {item["answer"]: item for item in q1["common_errors"]}
    assert errors["A"]["count"] == 1
    assert errors["（未作答）"]["count"] == 1
    assert errors["（未作答）"]["is_blank"] is True
    assert [item["student_name"] for item in q1["wrong_students"]] == ["张一", "王三"]

    q2 = by_question["2"]
    assert q2["knowledge_points"] == ["函数", "单调性证明"]
    assert q2["resolved_knowledge_points"] == ["函数", "单调性"]

    by_type = {item["question_type"]: item for item in result["by_question_type"]}
    assert [item["question_type"] for item in result["by_question_type"]] == [
        "choice",
        "blank",
        "solution",
    ]
    assert by_type["choice"]["attempts"] == 4
    assert by_type["choice"]["wrong_rate"] == 50.0
    assert by_type["blank"]["wrong_rate"] == 50.0
    assert by_type["solution"]["wrong_rate"] == 100.0

    by_student = {item["student_id"]: item for item in result["by_student"]}
    zhang = by_student["s1"]
    assert zhang["attempts"] == 4
    assert zhang["wrong_count"] == 3
    assert zhang["wrong_rate"] == 75.0
    assert [item["question_no"] for item in zhang["wrong_questions"]] == ["1", "2", "3"]
    assert by_student["s2"]["wrong_count"] == 0

    by_kp = {item["knowledge_point_id"]: item for item in result["by_knowledge_point"]}
    root = by_kp["root"]
    child = by_kp["child"]
    deriv = by_kp["deriv"]
    assert root["attempts"] == 5
    assert root["wrong_count"] == 3
    assert root["wrong_rate"] == 60.0
    assert root["direct_attempts"] == 4
    assert root["direct_wrong_count"] == 3
    assert child["attempts"] == 2
    assert child["wrong_count"] == 1
    assert child["direct_attempts"] == 2
    assert child["full_path"] == "函数 / 单调性"
    assert child["aliases"] == ["单调性证明"]
    assert child["weak_questions"][0]["question_no"] == "2"
    assert deriv["attempts"] == 0

    assert len(result["unmapped_knowledge_points"]) == 1
    unmapped = result["unmapped_knowledge_points"][0]
    assert unmapped["name"] == "未收录知识点"
    assert unmapped["subject_name"] == "数学"
    assert unmapped["attempts"] == 1
    assert unmapped["wrong_count"] == 1


def test_knowledge_lookup_is_scoped_by_subject() -> None:
    nodes = [
        KnowledgeNode("math", "函数", None, subject_name="数学"),
        KnowledgeNode("chinese", "函数", None, subject_name="语文"),
    ]
    facts = [
        _fact(
            record_id="r1",
            student_id="s1",
            student_no="01",
            student_name="张一",
            question_id="q1",
            question_no="1",
            score=0,
            is_wrong=True,
            knowledge_points=("函数",),
            subject_name="语文",
        )
    ]
    result = summarize_attempts(facts, nodes)
    assert result["by_question"][0]["resolved_knowledge_points"] == ["函数"]
    by_kp = {item["knowledge_point_id"]: item for item in result["by_knowledge_point"]}
    assert by_kp["math"]["attempts"] == 0
    assert by_kp["chinese"]["attempts"] == 1
