"""判分引擎单元测试：答案规范化、客观题规则、分问得分与错题口径。"""

from __future__ import annotations

import pytest

from app.services.grading_engine import (
    GradeQuestion,
    GradingError,
    allocate_part_scores,
    grade_question,
    is_wrong_score,
    normalize_answer,
    normalize_blank_parts,
    normalize_choice,
    normalize_judge,
    normalize_math_text,
    normalize_question_type,
    parse_sub_scores,
)


def test_normalize_types_and_objective_answers() -> None:
    assert normalize_question_type("fill") == "blank"
    assert normalize_question_type("多选题") == "multi"
    assert normalize_choice(" b，a ") == "AB"
    assert normalize_choice("A.") == "A"
    assert normalize_judge("√") == "对"
    assert normalize_judge("×") == "错"
    assert normalize_judge("正确") == "对"
    assert normalize_judge("false") == "错"
    assert normalize_math_text("（x－1）×２") == "(x-1)*2"
    assert normalize_answer("multi", "d、b、d") == "BD"


def test_normalize_blank_alternatives_and_separators() -> None:
    blanks = normalize_blank_parts("1/2 或 0.5；x=1 | x = 1")
    assert blanks == [["1/2", "0.5"], ["x=1"]]

    single = normalize_blank_parts(" 2 ")
    assert single == [["2"]]


def test_parse_and_allocate_sub_scores() -> None:
    assert parse_sub_scores("3+3+4") == [3.0, 3.0, 4.0]
    assert parse_sub_scores([2, 3]) == [2.0, 3.0]
    assert parse_sub_scores("") == []
    assert allocate_part_scores(10, 3) == [3.33, 3.33, 3.34]
    assert allocate_part_scores(10, 2, "2+8") == [2.0, 8.0]

    with pytest.raises(GradingError):
        parse_sub_scores("3++4")
    with pytest.raises(GradingError):
        parse_sub_scores("3+0")
    with pytest.raises(GradingError):
        allocate_part_scores(10, 2, "2+7")


def test_choice_and_judge_auto_grading() -> None:
    choice = grade_question(
        GradeQuestion("choice", 5, answer="B"),
        " b. ",
    )
    assert choice.score == 5.0
    assert choice.is_full_mark is True
    assert choice.is_wrong is False

    wrong_choice = grade_question(
        GradeQuestion("choice", 5, answer="A"),
        "B",
    )
    assert wrong_choice.score == 0.0
    assert wrong_choice.is_wrong is True
    assert wrong_choice.is_blank is False

    judge = grade_question(
        GradeQuestion("judge", 4, answer="√"),
        "正确",
    )
    assert judge.score == 4.0
    assert judge.normalized_answer == "对"


def test_multi_choice_rules() -> None:
    half = GradeQuestion("multi", 6, answer="ABD", multi_rule="half")
    assert grade_question(half, "AB").score == 3.0
    assert grade_question(half, "ABD").score == 6.0
    wrong_option = grade_question(half, "ABC")
    assert wrong_option.score == 0.0
    assert wrong_option.is_wrong is True

    fixed = GradeQuestion(
        "multi",
        6,
        answer="ABD",
        multi_rule="fixed",
        partial_score=2.5,
    )
    assert grade_question(fixed, "AD").score == 2.5

    each = GradeQuestion("multi", 6, answer="ABD", multi_rule="each")
    assert grade_question(each, "AB").score == 4.0

    zero = GradeQuestion("multi", 6, answer="ABD", multi_rule="zero")
    assert grade_question(zero, "AB").score == 0.0
    assert grade_question(zero, "ABD").score == 6.0

    with pytest.raises(GradingError):
        grade_question(
            GradeQuestion("multi", 6, answer="ABD", multi_rule="fixed"),
            "AB",
        )


def test_blank_grading_with_alternatives_and_part_scores() -> None:
    question = GradeQuestion(
        "blank",
        10,
        answer="1/2 或 0.5；x=1 | x = 1",
        blank_count=2,
        blank_rule="each",
        sub_scores="6+4",
    )
    full = grade_question(question, "0.5;x=1")
    assert full.score == 10.0
    assert full.part_scores == [6.0, 4.0]

    partial = grade_question(question, "1/2")
    assert partial.score == 6.0
    assert partial.is_wrong is True

    all_or_nothing = GradeQuestion(
        "blank",
        10,
        answer="1;2",
        blank_count=2,
        blank_rule="all",
    )
    assert grade_question(all_or_nothing, "1").score == 0.0
    assert grade_question(all_or_nothing, "1;2").score == 10.0
    assert grade_question(all_or_nothing, "1;2;3").score == 0.0


def test_zero_is_not_blank_and_blank_answer_is_wrong() -> None:
    zero = grade_question(
        GradeQuestion("blank", 5, answer="0"),
        "0",
    )
    assert zero.score == 5.0
    assert zero.is_blank is False

    empty = grade_question(
        GradeQuestion("choice", 5, answer="A"),
        "",
    )
    assert empty.score == 0.0
    assert empty.is_blank is True
    assert empty.is_wrong is True


def test_solution_part_scores_and_wrong_threshold() -> None:
    question = GradeQuestion("solution", 10, sub_scores="3+3+4")

    strong = grade_question(question, "略", awarded_parts=[3, 2, 4])
    assert strong.score == 9.0
    assert strong.part_scores == [3.0, 2.0, 4.0]
    assert strong.score_rate == 0.9
    assert strong.is_wrong is False
    assert strong.is_full_mark is False

    weak = grade_question(question, "略", awarded_parts=[3, 0, 2])
    assert weak.score == 5.0
    assert weak.is_wrong is True

    pending = grade_question(question, "略")
    assert pending.needs_grading is True
    assert pending.is_wrong is False

    with pytest.raises(GradingError):
        grade_question(question, "略", awarded_parts=[4, 0, 0])
    with pytest.raises(GradingError):
        grade_question(question, "略", awarded_parts=[3, 3])
    with pytest.raises(GradingError):
        grade_question(
            GradeQuestion("solution", 10, sub_scores="3+3+3"),
            "略",
            awarded_parts=[3, 3, 3],
        )


def test_wrong_score_rule() -> None:
    assert is_wrong_score("choice", 0, 5) is True
    assert is_wrong_score("choice", 5, 5) is False
    assert is_wrong_score("solution", 5.9, 10, wrong_threshold=0.6) is True
    assert is_wrong_score("solution", 6, 10, wrong_threshold=0.6) is False
    assert is_wrong_score("solution", 0, 10, needs_grading=True) is False
