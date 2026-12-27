"""S9-4 汇总对比引擎：10 段分数分布、标准差、得分率与样本量提示。"""

from __future__ import annotations

from math import sqrt
from typing import Any

DISTRIBUTION_BANDS = 10
EXCELLENT_RATIO = 0.85
LOW_SCORE_RATIO = 0.4
SMALL_SAMPLE_THRESHOLD = 10


def percent(numerator: int | float, denominator: int | float, *, digits: int = 1) -> float:
    if denominator <= 0:
        return 0.0
    return round(float(numerator) / float(denominator) * 100, digits)


def _round_number(value: float, *, digits: int = 1) -> float:
    return round(float(value), digits)


def build_score_distribution(
    scores: list[float],
    *,
    full_score: float,
) -> list[dict[str, Any]]:
    """按满分的 10 个等距区间统计人数与占比；最后一个区间包含满分。"""

    if full_score <= 0:
        return []
    counts = [0] * DISTRIBUTION_BANDS
    for score in scores:
        normalized = max(0.0, min(float(score) / float(full_score), 1.0))
        index = min(int(normalized * DISTRIBUTION_BANDS), DISTRIBUTION_BANDS - 1)
        counts[index] += 1
    total = len(scores)
    bands: list[dict[str, Any]] = []
    for index, count in enumerate(counts):
        lower_ratio = index / DISTRIBUTION_BANDS
        upper_ratio = (index + 1) / DISTRIBUTION_BANDS
        bands.append(
            {
                "label": f"{int(lower_ratio * 100)}–{int(upper_ratio * 100)}%",
                "lower": round(full_score * lower_ratio, 2),
                "upper": round(full_score * upper_ratio, 2),
                "count": count,
                "rate": percent(count, total),
                "upper_inclusive": index == DISTRIBUTION_BANDS - 1,
            }
        )
    return bands


def build_sample_warning(recorded_count: int, missing_count: int) -> str:
    """按样本人数和未录入人数给出统计口径提示，不改变原始数据。"""

    if recorded_count <= 0:
        return "暂无已录入成绩，请先录入成绩或从批改台导入"
    notes: list[str] = []
    if recorded_count < SMALL_SAMPLE_THRESHOLD:
        notes.append(f"样本较少（已录入 {recorded_count} 人），指标仅作参考")
    if missing_count > recorded_count:
        notes.append(f"未录入/缺考人数较多（{missing_count} 人），请谨慎解读")
    return "；".join(notes)


def compute_score_stats(
    scores: list[float | None],
    *,
    full_score: float,
    pass_score: float,
    excellent_ratio: float = EXCELLENT_RATIO,
    low_ratio: float = LOW_SCORE_RATIO,
) -> dict[str, Any]:
    """计算一次考试的汇总指标；None 表示未录入/缺考，0 分按有效成绩参与统计。"""

    total_count = len(scores)
    recorded = [float(value) for value in scores if value is not None]
    missing_count = total_count - len(recorded)
    excellent_line = round(full_score * excellent_ratio, 2)
    low_score_line = round(full_score * low_ratio, 2)

    if not recorded:
        return {
            "score_total": total_count,
            "recorded_count": 0,
            "missing_count": missing_count,
            "pass_score": pass_score,
            "excellent_line": excellent_line,
            "low_score_line": low_score_line,
            "average": None,
            "average_score_rate": None,
            "highest": None,
            "lowest": None,
            "std_dev": None,
            "pass_rate": None,
            "excellent_rate": None,
            "low_rate": None,
            "distribution": build_score_distribution([], full_score=full_score),
            "sample_warning": build_sample_warning(0, missing_count),
        }

    average = sum(recorded) / len(recorded)
    variance = sum((value - average) ** 2 for value in recorded) / len(recorded)
    pass_count = sum(1 for value in recorded if value >= pass_score)
    excellent_count = sum(1 for value in recorded if value >= excellent_line)
    low_count = sum(1 for value in recorded if value < low_score_line)
    return {
        "score_total": total_count,
        "recorded_count": len(recorded),
        "missing_count": missing_count,
        "pass_score": pass_score,
        "excellent_line": excellent_line,
        "low_score_line": low_score_line,
        "average": _round_number(average),
        "average_score_rate": percent(average, full_score),
        "highest": _round_number(max(recorded)),
        "lowest": _round_number(min(recorded)),
        "std_dev": _round_number(sqrt(variance), digits=2),
        "pass_rate": percent(pass_count, len(recorded)),
        "excellent_rate": percent(excellent_count, len(recorded)),
        "low_rate": percent(low_count, len(recorded)),
        "distribution": build_score_distribution(recorded, full_score=full_score),
        "sample_warning": build_sample_warning(len(recorded), missing_count),
    }


def assign_ranks(
    rows: list[dict[str, Any]],
    *,
    value_key: str = "average",
) -> list[dict[str, Any]]:
    """按指定指标降序赋班内名次；无成绩不参与排名，同分同名次。"""

    ordered = sorted(
        rows,
        key=lambda item: (
            item.get(value_key) is None,
            -(float(item.get(value_key)) if item.get(value_key) is not None else 0.0),
            str(item.get("class_name") or ""),
            str(item.get("exam_id") or ""),
        ),
    )
    last_value: float | None = None
    last_rank = 0
    for position, item in enumerate(ordered, start=1):
        value = item.get(value_key)
        if value is None:
            item["rank"] = None
            continue
        numeric = float(value)
        if last_value is not None and abs(numeric - last_value) < 0.005:
            item["rank"] = last_rank
        else:
            item["rank"] = position
            last_value = numeric
            last_rank = position
    return ordered
