"""教学判分引擎：答案规范化、客观题判分、分问给分与错题判定。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
import unicodedata
from typing import Any


class GradingError(ValueError):
    """判分配置或数据不合法。"""


QUESTION_TYPES = {"choice", "multi", "judge", "blank", "solution"}
MULTI_RULES = {"half", "fixed", "each", "zero"}
BLANK_RULES = {"each", "all"}

TYPE_ALIASES = {
    "fill": "blank",
    "single": "choice",
    "单选": "choice",
    "单选题": "choice",
    "多选": "multi",
    "多选题": "multi",
    "判断": "judge",
    "判断题": "judge",
    "填空": "blank",
    "填空题": "blank",
    "解答": "solution",
    "解答题": "solution",
    "主观题": "solution",
}

JUDGE_TRUE = {
    "对",
    "正确",
    "是",
    "真",
    "√",
    "✓",
    "✔",
    "☑",
    "T",
    "TRUE",
    "Y",
    "YES",
    "1",
}
JUDGE_FALSE = {
    "错",
    "错误",
    "否",
    "假",
    "×",
    "✗",
    "✘",
    "☒",
    "X",
    "F",
    "FALSE",
    "N",
    "NO",
    "0",
}

_SYMBOL_TRANSLATION = str.maketrans(
    {
        "×": "*",
        "✕": "*",
        "✖": "*",
        "·": "*",
        "⋅": "*",
        "−": "-",
        "–": "-",
        "—": "-",
        "﹣": "-",
        "÷": "/",
        "／": "/",
        "、": ",",
    }
)
_BLANK_SPLIT_RE = re.compile(r"\s*(?:;|\n|\t|\u3000\u3000|[ ]{2,})\s*")
_ALTERNATIVE_SPLIT_RE = re.compile(r"\s*(?:\||或| / )\s*")

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")
CENT = Decimal("0.01")
EPSILON = Decimal("0.005")


@dataclass(frozen=True)
class GradeQuestion:
    """判分所需的题目快照。"""

    question_type: str
    score: float
    answer: str = ""
    sub_scores: str | Sequence[float] = ""
    multi_rule: str = "half"
    blank_rule: str = "each"
    blank_count: int = 1
    partial_score: float | None = None
    wrong_threshold: float = 0.6


@dataclass(frozen=True)
class GradeResult:
    """单题判分结果。"""

    question_type: str
    full_score: float
    score: float
    score_rate: float
    is_full_mark: bool
    is_wrong: bool
    is_blank: bool
    needs_grading: bool
    normalized_answer: str
    part_full_scores: list[float] = field(default_factory=list)
    part_scores: list[float] = field(default_factory=list)
    detail: str = ""


def _decimal(value: Any, label: str = "分值") -> Decimal:
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError) as exc:
        raise GradingError(f"{label}格式不正确") from exc
    if not number.is_finite():
        raise GradingError(f"{label}必须是有限数字")
    return number


def _round_number(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _to_float(value: Decimal) -> float:
    return float(_round_number(value))


def _approx_equal(left: Decimal, right: Decimal) -> bool:
    return abs(left - right) <= EPSILON


def normalize_question_type(value: str | None) -> str:
    key = str(value or "").strip().lower()
    key = TYPE_ALIASES.get(key, key)
    if key not in QUESTION_TYPES:
        raise GradingError(f"不支持的题型：{value}")
    return key


def normalize_math_text(value: Any) -> str:
    """统一数学文本符号，保留必要的空格。"""

    text = unicodedata.normalize("NFKC", str(value or ""))
    return text.translate(_SYMBOL_TRANSLATION).strip()


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def normalize_choice(value: Any, *, multiple: bool = False) -> str:
    text = normalize_math_text(value).upper()
    letters = re.findall(r"[A-Z]", text)
    if not letters:
        return ""
    unique = sorted(set(letters))
    return "".join(unique)


def normalize_judge(value: Any) -> str:
    text = _compact(unicodedata.normalize("NFKC", str(value or ""))).upper()
    if text in JUDGE_TRUE:
        return "对"
    if text in JUDGE_FALSE:
        return "错"
    return text


def split_blank_parts(value: Any) -> list[str]:
    """按分号、换行或双空格拆分多个空。"""

    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("；", ";")
    raw_parts = _BLANK_SPLIT_RE.split(text.strip())
    return [part.strip() for part in raw_parts if part.strip()]


def split_alternatives(value: Any) -> list[str]:
    """按「或 / ｜」拆分同一空的多种写法。"""

    text = normalize_math_text(value)
    raw_parts = _ALTERNATIVE_SPLIT_RE.split(text)
    result: list[str] = []
    seen: set[str] = set()
    for part in raw_parts:
        candidate = _compact(normalize_math_text(part))
        if candidate and candidate not in seen:
            seen.add(candidate)
            result.append(candidate)
    return result


def normalize_blank_parts(value: Any) -> list[list[str]]:
    """返回每个空的规范化候选答案集合。"""

    return [split_alternatives(part) for part in split_blank_parts(value)]


def normalize_answer(question_type: str, value: Any) -> str:
    """将答案规范化为便于展示和比对的文本。"""

    canonical_type = normalize_question_type(question_type)
    if canonical_type in {"choice", "multi"}:
        return normalize_choice(value, multiple=canonical_type == "multi")
    if canonical_type == "judge":
        return normalize_judge(value)
    if canonical_type == "blank":
        blanks = normalize_blank_parts(value)
        return "; ".join("|".join(blank) for blank in blanks)
    return normalize_math_text(value)


def parse_sub_scores(value: str | Sequence[float] | None) -> list[float]:
    """解析 `3+3+4` 或数值列表形式的分问/分空分值。"""

    if value is None:
        return []
    if isinstance(value, str):
        text = unicodedata.normalize("NFKC", value).strip()
        if not text:
            return []
        raw_parts = [part.strip() for part in re.split(r"[+,，]", text)]
    else:
        raw_parts = list(value)
    if not raw_parts or any(part == "" for part in raw_parts):
        raise GradingError("分项分值格式不正确")
    if len(raw_parts) > 30:
        raise GradingError("分项数量不能超过 30")

    result: list[float] = []
    for part in raw_parts:
        number = _decimal(part, "分项分值")
        if number <= ZERO:
            raise GradingError("分项分值必须大于 0")
        result.append(_to_float(number))
    return result


def allocate_part_scores(
    full_score: float,
    count: int,
    sub_scores: str | Sequence[float] | None = None,
) -> list[float]:
    """把题目总分分配到分问或分空。"""

    if count <= 0:
        raise GradingError("分项数量必须大于 0")
    full = _decimal(full_score, "题目分值")
    if full <= ZERO:
        raise GradingError("题目分值必须大于 0")
    parts = [Decimal(str(part)) for part in parse_sub_scores(sub_scores)]
    if parts:
        if len(parts) != count:
            raise GradingError("分项数量与分项分值数量不一致")
        if not _approx_equal(sum(parts, ZERO), full):
            raise GradingError("分项分值合计与题目分值不一致")
        return [_to_float(part) for part in parts]

    base = full / Decimal(count)
    rounded = [_round_number(base) for _ in range(count)]
    drift = _round_number(full - sum(rounded[:-1], ZERO))
    rounded[-1] = drift
    return [_to_float(part) for part in rounded]


def is_wrong_score(
    question_type: str,
    score: float,
    full_score: float,
    *,
    wrong_threshold: float = 0.6,
    needs_grading: bool = False,
) -> bool:
    """按统一口径判断是否进入错题统计。"""

    if needs_grading:
        return False
    canonical_type = normalize_question_type(question_type)
    full = _decimal(full_score, "满分")
    if full <= ZERO:
        return False
    got = _decimal(score, "得分")
    if canonical_type == "solution":
        threshold = _decimal(wrong_threshold, "主观题错题阈值")
        if threshold < ZERO or threshold > ONE:
            raise GradingError("主观题错题阈值需在 0 到 1 之间")
        return got < full * threshold - EPSILON
    return got < full - EPSILON


def _base_result(
    question_type: str,
    full: Decimal,
    *,
    score: Decimal = ZERO,
    is_blank: bool = False,
    needs_grading: bool = False,
    normalized_answer: str = "",
    part_full_scores: list[float] | None = None,
    part_scores: list[float] | None = None,
    detail: str = "",
    wrong_threshold: float = 0.6,
) -> GradeResult:
    rounded_score = _round_number(score)
    rounded_full = _round_number(full)
    rate = rounded_score / rounded_full if rounded_full > ZERO else ZERO
    is_full_mark = (not needs_grading) and _approx_equal(rounded_score, rounded_full)
    is_wrong = is_wrong_score(
        question_type,
        float(rounded_score),
        float(rounded_full),
        wrong_threshold=wrong_threshold,
        needs_grading=needs_grading,
    )
    return GradeResult(
        question_type=question_type,
        full_score=_to_float(rounded_full),
        score=_to_float(rounded_score),
        score_rate=float(rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
        is_full_mark=is_full_mark,
        is_wrong=is_wrong,
        is_blank=is_blank,
        needs_grading=needs_grading,
        normalized_answer=normalized_answer,
        part_full_scores=part_full_scores or [],
        part_scores=part_scores or [],
        detail=detail,
    )


def _grade_objective(
    question: GradeQuestion,
    question_type: str,
    student_answer: str | None,
    full: Decimal,
) -> GradeResult:
    reference = question.answer or ""
    student_text = normalize_math_text(student_answer or "")
    is_blank = not student_text
    part_full = [_to_float(full)]

    if question_type in {"choice", "multi"}:
        reference_set = set(normalize_choice(reference, multiple=question_type == "multi"))
        selected_set = set(normalize_choice(student_text, multiple=question_type == "multi"))
        response_text = "".join(sorted(selected_set))
        if not reference_set:
            return _base_result(
                question_type,
                full,
                is_blank=is_blank,
                needs_grading=True,
                normalized_answer=response_text,
                part_full_scores=part_full,
                part_scores=[0.0],
                detail="未设置参考答案",
                wrong_threshold=question.wrong_threshold,
            )
        if is_blank:
            return _base_result(
                question_type,
                full,
                is_blank=True,
                normalized_answer="",
                part_full_scores=part_full,
                part_scores=[0.0],
                detail="未作答",
                wrong_threshold=question.wrong_threshold,
            )
        if question_type == "choice":
            correct = selected_set == reference_set
            score = full if correct else ZERO
            return _base_result(
                question_type,
                full,
                score=score,
                normalized_answer=response_text,
                part_full_scores=part_full,
                part_scores=[_to_float(score)],
                detail="答案正确" if correct else f"答案错误，正确选项：{''.join(sorted(reference_set))}",
                wrong_threshold=question.wrong_threshold,
            )

        if question.multi_rule not in MULTI_RULES:
            raise GradingError("多选题评分规则不正确")
        wrong_selected = selected_set - reference_set
        if wrong_selected:
            return _base_result(
                question_type,
                full,
                normalized_answer=response_text,
                part_full_scores=part_full,
                part_scores=[0.0],
                detail="存在错选，不得分",
                wrong_threshold=question.wrong_threshold,
            )
        if selected_set == reference_set:
            score = full
            detail = "答案正确"
        elif not selected_set:
            score = ZERO
            detail = "未作答"
        elif question.multi_rule == "zero":
            score = ZERO
            detail = "必须全对才得分"
        elif question.multi_rule == "half":
            score = full / Decimal("2")
            detail = "少选得一半分"
        elif question.multi_rule == "each":
            score = full * Decimal(len(selected_set)) / Decimal(len(reference_set))
            detail = "按选对个数比例给分"
        else:
            if question.partial_score is None:
                raise GradingError("固定部分分规则必须设置部分分")
            partial = _decimal(question.partial_score, "部分分")
            if partial < ZERO or partial > full:
                raise GradingError("部分分必须在 0 与满分之间")
            score = partial
            detail = "少选得固定分"
        rounded = _round_number(score)
        return _base_result(
            question_type,
            full,
            score=rounded,
            normalized_answer=response_text,
            part_full_scores=part_full,
            part_scores=[_to_float(rounded)],
            detail=detail,
            wrong_threshold=question.wrong_threshold,
        )

    if question_type == "judge":
        reference_value = normalize_judge(reference)
        student_value = normalize_judge(student_text)
        if not reference_value:
            return _base_result(
                question_type,
                full,
                is_blank=is_blank,
                needs_grading=True,
                normalized_answer=student_value,
                part_full_scores=part_full,
                part_scores=[0.0],
                detail="未设置参考答案",
                wrong_threshold=question.wrong_threshold,
            )
        if is_blank:
            return _base_result(
                question_type,
                full,
                is_blank=True,
                normalized_answer="",
                part_full_scores=part_full,
                part_scores=[0.0],
                detail="未作答",
                wrong_threshold=question.wrong_threshold,
            )
        correct = reference_value == student_value
        score = full if correct else ZERO
        return _base_result(
            question_type,
            full,
            score=score,
            normalized_answer=student_value,
            part_full_scores=part_full,
            part_scores=[_to_float(score)],
            detail="答案正确" if correct else f"答案错误，正确答案：{reference_value}",
            wrong_threshold=question.wrong_threshold,
        )

    return _grade_blank(question, student_text, full, is_blank=is_blank)


def _grade_blank(
    question: GradeQuestion,
    student_text: str,
    full: Decimal,
    *,
    is_blank: bool,
) -> GradeResult:
    if question.blank_rule not in BLANK_RULES:
        raise GradingError("填空题评分规则不正确")
    expected_parts = normalize_blank_parts(question.answer or "")
    if not expected_parts:
        return _base_result(
            "blank",
            full,
            is_blank=is_blank,
            needs_grading=True,
            part_full_scores=[_to_float(full)],
            part_scores=[0.0],
            detail="未设置参考答案",
            wrong_threshold=question.wrong_threshold,
        )

    configured_count = int(question.blank_count or 0)
    count = max(1, configured_count, len(expected_parts))
    part_full = [Decimal(str(value)) for value in allocate_part_scores(float(full), count, question.sub_scores)]
    student_parts = [normalize_math_text(part) for part in split_blank_parts(student_text)]
    student_parts = [_compact(part) for part in student_parts]

    matched_parts: list[bool] = []
    part_scores: list[Decimal] = []
    for index in range(count):
        alternatives = expected_parts[index] if index < len(expected_parts) else []
        response = student_parts[index] if index < len(student_parts) else ""
        matched = bool(response) and response in alternatives
        matched_parts.append(matched)
        part_scores.append(part_full[index] if matched else ZERO)

    if question.blank_rule == "all":
        extra_answers = len(student_parts) > count
        all_matched = all(matched_parts) and not extra_answers
        score = full if all_matched else ZERO
        message = "全部正确" if all_matched else "存在错误空或漏答，不得分"
    else:
        score = sum(part_scores, ZERO)
        matched_count = sum(1 for matched in matched_parts if matched)
        message = f"答对 {matched_count}/{count} 空"
        if len(student_parts) > count:
            message += "，多出的作答未计分"

    if is_blank:
        message = "未作答"

    return _base_result(
        "blank",
        full,
        score=_round_number(score),
        is_blank=is_blank,
        normalized_answer="; ".join(student_parts),
        part_full_scores=[_to_float(part) for part in part_full],
        part_scores=[_to_float(part) for part in part_scores],
        detail=message,
        wrong_threshold=question.wrong_threshold,
    )


def _grade_solution(
    question: GradeQuestion,
    student_answer: str | None,
    full: Decimal,
    awarded_parts: Sequence[float] | None,
) -> GradeResult:
    student_text = normalize_math_text(student_answer or "")
    is_blank = not student_text
    sub_parts = parse_sub_scores(question.sub_scores)
    if sub_parts:
        if not _approx_equal(sum((Decimal(str(part)) for part in sub_parts), ZERO), full):
            raise GradingError("分问分值合计与题目分值不一致")
        required_count = len(sub_parts)
        part_full = [Decimal(str(part)) for part in allocate_part_scores(float(full), required_count, sub_parts)]
    else:
        required_count = 1
        part_full = [full]

    if not awarded_parts:
        return _base_result(
            "solution",
            full,
            is_blank=is_blank,
            needs_grading=True,
            normalized_answer=student_text,
            part_full_scores=[_to_float(part) for part in part_full],
            part_scores=[0.0 for _ in part_full],
            detail="待人工评分",
            wrong_threshold=question.wrong_threshold,
        )

    if len(awarded_parts) != required_count:
        if required_count == 1:
            raise GradingError("解答题得分必须是 0 到满分之间的一个数")
        raise GradingError(f"解答题需要填写 {required_count} 个分问得分")

    part_scores: list[Decimal] = []
    for index, raw in enumerate(awarded_parts, start=1):
        awarded = _decimal(raw, f"第 {index} 问得分")
        if awarded < ZERO or awarded > part_full[index - 1] + EPSILON:
            raise GradingError(f"第 {index} 问得分必须在 0 与 {_to_float(part_full[index - 1])} 之间")
        part_scores.append(_round_number(awarded))

    total = sum(part_scores, ZERO)
    detail = " + ".join(
        f"{_to_float(got)}/{_to_float(maximum)}"
        for got, maximum in zip(part_scores, part_full, strict=True)
    )
    return _base_result(
        "solution",
        full,
        score=total,
        is_blank=is_blank,
        normalized_answer=student_text,
        part_full_scores=[_to_float(part) for part in part_full],
        part_scores=[_to_float(part) for part in part_scores],
        detail=f"分问得分：{detail}" if required_count > 1 else "已人工评分",
        wrong_threshold=question.wrong_threshold,
    )


def grade_question(
    question: GradeQuestion,
    student_answer: str | None = None,
    *,
    awarded_parts: Sequence[float] | None = None,
) -> GradeResult:
    """对单题判分。

    客观题按参考答案自动判分；解答题依据 `awarded_parts` 汇总分问得分。
    解答题未提供分问得分时返回 `needs_grading=True`，不进入错题统计。
    """

    question_type = normalize_question_type(question.question_type)
    full = _decimal(question.score, "题目分值")
    if full <= ZERO:
        raise GradingError("题目分值必须大于 0")
    threshold = _decimal(question.wrong_threshold, "主观题错题阈值")
    if threshold < ZERO or threshold > ONE:
        raise GradingError("主观题错题阈值需在 0 到 1 之间")

    if question_type == "solution":
        return _grade_solution(question, student_answer, full, awarded_parts)

    if awarded_parts:
        raise GradingError("客观题不支持手工分问得分")
    return _grade_objective(question, question_type, student_answer, full)
