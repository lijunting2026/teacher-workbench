"""S9-5 关注规则引擎：临界带、进退步、连续退步、多次/多科不及格与偏科。"""

from __future__ import annotations

from typing import Any

from app.services.comparison_engine import EXCELLENT_RATIO, LOW_SCORE_RATIO, percent

DEFAULT_ATTENTION_RULES: dict[str, float | int] = {
    "pass_band_percent": 5.0,
    "excellent_band_percent": 5.0,
    "progress_rank_delta": 3,
    "regress_rank_delta": 5,
    "consecutive_regress_exams": 3,
    "consecutive_regress_total": 5,
    "multi_fail_window": 3,
    "multi_fail_count": 2,
    "multi_subject_fail_count": 2,
    "subject_bias_percent": 25.0,
}

FLAG_LABELS: dict[str, tuple[str, str]] = {
    "low_score": ("低分关注", "danger"),
    "pass_critical": ("及格临界", "warning"),
    "excellent_critical": ("优秀临界", "info"),
    "multi_subject_fail": ("多科不及格", "danger"),
    "subject_bias": ("偏科明显", "warning"),
    "consecutive_regress": ("连续退步", "danger"),
    "regress": ("退步明显", "danger"),
    "multiple_fail": ("多次不及格", "danger"),
    "progress": ("进步明显", "positive"),
}

FLAG_ORDER = (
    "low_score",
    "pass_critical",
    "excellent_critical",
    "multi_subject_fail",
    "subject_bias",
    "consecutive_regress",
    "regress",
    "multiple_fail",
    "progress",
)


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_rules(rules: dict[str, Any] | None) -> dict[str, float | int]:
    merged: dict[str, float | int] = dict(DEFAULT_ATTENTION_RULES)
    if rules:
        for key in DEFAULT_ATTENTION_RULES:
            if key in rules and rules[key] is not None:
                merged[key] = rules[key]
    return merged


def _make_flag(code: str, detail: str) -> dict[str, str]:
    label, level = FLAG_LABELS[code]
    return {
        "code": code,
        "label": label,
        "level": level,
        "detail": detail,
    }


def evaluate_attention(
    current: dict[str, Any],
    history: list[dict[str, Any]],
    subject_records: list[dict[str, Any]],
    rules: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """基于当前考试、历次考试和同次各科成绩计算关注标记。

    - score 为 None 表示未录入/缺考，不按 0 分处理，也不产生自动标记。
    - 0 分是有效成绩，会进入低分关注等规则。
    - 目标生不在此函数中判断，完全由教师手动设置。
    """

    resolved = _normalize_rules(rules)
    score = _number(current.get("score"))
    full_score = _number(current.get("full_score")) or 0.0
    pass_score = _number(current.get("pass_score")) or 0.0
    current_rank = current.get("rank")

    if score is None or full_score <= 0:
        return {
            "flags": [],
            "rank_change": None,
            "score_rate_change": None,
            "needs_attention": False,
        }

    flags: list[dict[str, str]] = []

    low_score_line = round(full_score * LOW_SCORE_RATIO, 2)
    if score < low_score_line:
        flags.append(
            _make_flag("low_score", f"低于低分线 {low_score_line:g} 分")
        )

    pass_band = full_score * float(resolved["pass_band_percent"]) / 100
    if 0 < score < pass_score and pass_score - score <= pass_band + 1e-9:
        flags.append(
            _make_flag(
                "pass_critical",
                f"距及格线 {pass_score - score:.1f} 分",
            )
        )

    excellent_line = round(full_score * EXCELLENT_RATIO, 2)
    excellent_band = full_score * float(resolved["excellent_band_percent"]) / 100
    if score < excellent_line and excellent_line - score <= excellent_band + 1e-9:
        flags.append(
            _make_flag(
                "excellent_critical",
                f"距优秀线 {excellent_line - score:.1f} 分",
            )
        )

    current_rate = percent(score, full_score)
    previous = history[-2] if len(history) >= 2 else None
    previous_score = _number(previous.get("score")) if previous else None
    previous_full = _number(previous.get("full_score")) if previous else None
    previous_rate = (
        percent(previous_score, previous_full)
        if previous_score is not None and previous_full and previous_full > 0
        else None
    )
    score_rate_change = (
        round(current_rate - previous_rate, 1) if previous_rate is not None else None
    )

    rank_change: int | None = None
    previous_rank = previous.get("rank") if previous else None
    if current_rank is not None and previous_rank is not None:
        rank_change = int(previous_rank) - int(current_rank)

    progress_delta = int(resolved["progress_rank_delta"])
    regress_delta = int(resolved["regress_rank_delta"])
    if rank_change is not None and rank_change >= progress_delta:
        flags.append(
            _make_flag("progress", f"较上次上升 {rank_change} 名")
        )
    if rank_change is not None and rank_change <= -regress_delta:
        flags.append(
            _make_flag("regress", f"较上次下降 {abs(rank_change)} 名")
        )

    consecutive_count = int(resolved["consecutive_regress_exams"])
    consecutive_total = int(resolved["consecutive_regress_total"])
    if len(history) >= consecutive_count and consecutive_count >= 2:
        window = history[-consecutive_count:]
        ranks = [item.get("rank") for item in window]
        if all(rank is not None for rank in ranks):
            numeric_ranks = [int(rank) for rank in ranks]
            strictly_worse = all(
                numeric_ranks[index + 1] > numeric_ranks[index]
                for index in range(len(numeric_ranks) - 1)
            )
            total_drop = numeric_ranks[-1] - numeric_ranks[0]
            if strictly_worse and total_drop >= consecutive_total:
                flags.append(
                    _make_flag(
                        "consecutive_regress",
                        f"最近 {consecutive_count} 次连续下降，累计下降 {total_drop} 名",
                    )
                )

    fail_window = int(resolved["multi_fail_window"])
    fail_count_threshold = int(resolved["multi_fail_count"])
    recent_window = history[-fail_window:] if fail_window > 0 else []
    recorded_recent = [
        item for item in recent_window if _number(item.get("score")) is not None
    ]
    fail_count = sum(
        1
        for item in recorded_recent
        if float(item["score"]) < float(item.get("pass_score") or 0)
    )
    if (
        len(recorded_recent) >= fail_count_threshold
        and fail_count >= fail_count_threshold
    ):
        flags.append(
            _make_flag(
                "multiple_fail",
                f"最近 {len(recorded_recent)} 次中 {fail_count} 次低于及格线",
            )
        )

    valid_subjects = [
        item
        for item in subject_records
        if _number(item.get("score")) is not None
        and (_number(item.get("full_score")) or 0) > 0
    ]
    failed_subjects = [
        item
        for item in valid_subjects
        if (_number(item.get("pass_score")) or 0) > 0
        and float(item["score"]) < float(item["pass_score"])
    ]
    multi_subject_threshold = int(resolved["multi_subject_fail_count"])
    if len(failed_subjects) >= multi_subject_threshold:
        names = "、".join(
            str(item.get("subject_name") or "未填学科") for item in failed_subjects
        )
        flags.append(
            _make_flag(
                "multi_subject_fail",
                f"同次考试 {len(failed_subjects)} 科不及格（{names}）",
            )
        )

    if len(valid_subjects) >= 3:
        rates = [
            percent(float(item["score"]), float(item["full_score"]))
            for item in valid_subjects
        ]
        average_rate = sum(rates) / len(rates)
        bias_threshold = float(resolved["subject_bias_percent"])
        if 0 < current_rate < average_rate and average_rate - current_rate >= bias_threshold - 1e-9:
            subject_name = str(current.get("subject_name") or "当前学科")
            flags.append(
                _make_flag(
                    "subject_bias",
                    f"{subject_name}得分率 {current_rate:.1f}% 低于各科平均 {average_rate:.1f}%",
                )
            )

    order = {code: index for index, code in enumerate(FLAG_ORDER)}
    flags.sort(key=lambda item: order.get(item["code"], len(order)))
    return {
        "flags": flags,
        "rank_change": rank_change,
        "score_rate_change": score_rate_change,
        "needs_attention": any(item["code"] != "progress" for item in flags),
    }
