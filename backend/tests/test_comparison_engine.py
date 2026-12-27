"""S9-4 汇总对比引擎单元测试：分布、标准差、低分率与样本量提示。"""

from __future__ import annotations

from app.services.comparison_engine import (
    assign_ranks,
    build_sample_warning,
    build_score_distribution,
    compute_score_stats,
)


def test_score_stats_distinguishes_zero_and_missing() -> None:
    stats = compute_score_stats(
        [100, 90, 60, 0, None, None],
        full_score=100,
        pass_score=60,
    )
    assert stats["score_total"] == 6
    assert stats["recorded_count"] == 4
    assert stats["missing_count"] == 2
    assert stats["average"] == 62.5
    assert stats["average_score_rate"] == 62.5
    assert stats["highest"] == 100
    assert stats["lowest"] == 0
    assert stats["std_dev"] == 38.97
    assert stats["pass_rate"] == 75.0
    assert stats["excellent_rate"] == 50.0
    assert stats["low_rate"] == 25.0
    assert stats["sample_warning"] == "样本较少（已录入 4 人），指标仅作参考"


def test_empty_score_stats_returns_no_fabricated_average() -> None:
    stats = compute_score_stats([None, None], full_score=120, pass_score=72)
    assert stats["recorded_count"] == 0
    assert stats["missing_count"] == 2
    assert stats["average"] is None
    assert stats["average_score_rate"] is None
    assert stats["pass_rate"] is None
    assert "暂无已录入成绩" in stats["sample_warning"]


def test_distribution_uses_ten_equal_bands_and_includes_full_score() -> None:
    scores = [0, 60, 89, 90, 100]
    bands = build_score_distribution(scores, full_score=100)
    assert len(bands) == 10
    assert bands[0]["label"] == "0–10%"
    assert bands[0]["count"] == 1
    assert bands[0]["rate"] == 20.0
    assert bands[6]["count"] == 1
    assert bands[8]["count"] == 1
    assert bands[9]["label"] == "90–100%"
    assert bands[9]["count"] == 2
    assert bands[9]["rate"] == 40.0
    assert bands[9]["upper_inclusive"] is True


def test_sample_warning_reports_large_missing_group() -> None:
    warning = build_sample_warning(20, 25)
    assert "未录入/缺考人数较多" in warning
    assert "25" in warning


def test_assign_ranks_uses_competition_ranking_and_skips_missing() -> None:
    rows = [
        {"exam_id": "a", "class_name": "1班", "average": 80},
        {"exam_id": "b", "class_name": "2班", "average": 90},
        {"exam_id": "c", "class_name": "3班", "average": 80},
        {"exam_id": "d", "class_name": "4班", "average": None},
    ]
    ranked = assign_ranks(rows, value_key="average")
    assert [item["exam_id"] for item in ranked] == ["b", "a", "c", "d"]
    assert [item["rank"] for item in ranked] == [1, 2, 2, None]
