"""S9-5 关注规则引擎单元测试：临界、进退步、连续退步、多次/多科不及格与偏科。"""

from __future__ import annotations

from app.services.attention_engine import evaluate_attention


def _record(
    score: float | None,
    *,
    full_score: float = 100,
    pass_score: float = 60,
    rank: int | None = None,
) -> dict:
    return {
        "score": score,
        "full_score": full_score,
        "pass_score": pass_score,
        "rank": rank,
    }


def _codes(result: dict) -> list[str]:
    return [item["code"] for item in result["flags"]]


def test_critical_bands_and_low_score_boundaries() -> None:
    pass_critical = evaluate_attention(
        {**_record(57, rank=1), "subject_name": "数学"},
        [_record(57, rank=1)],
        [],
    )
    assert _codes(pass_critical) == ["pass_critical"]
    assert pass_critical["needs_attention"] is True

    excellent_critical = evaluate_attention(
        {**_record(82, rank=1), "subject_name": "数学"},
        [_record(82, rank=1)],
        [],
    )
    assert _codes(excellent_critical) == ["excellent_critical"]

    zero_score = evaluate_attention(
        {**_record(0, rank=1), "subject_name": "数学"},
        [_record(0, rank=1)],
        [],
    )
    assert _codes(zero_score) == ["low_score"]
    assert zero_score["needs_attention"] is True

    at_pass_line = evaluate_attention(
        {**_record(60, rank=1), "subject_name": "数学"},
        [_record(60, rank=1)],
        [],
    )
    at_excellent_line = evaluate_attention(
        {**_record(85, rank=1), "subject_name": "数学"},
        [_record(85, rank=1)],
        [],
    )
    assert _codes(at_pass_line) == []
    assert _codes(at_excellent_line) == []

    missing = evaluate_attention(
        {**_record(None), "subject_name": "数学"},
        [_record(None)],
        [],
    )
    assert missing["flags"] == []
    assert missing["needs_attention"] is False


def test_progress_regress_and_consecutive_regress() -> None:
    progress = evaluate_attention(
        {**_record(70, rank=5), "subject_name": "数学"},
        [_record(65, rank=8), _record(70, rank=5)],
        [],
    )
    assert progress["rank_change"] == 3
    assert _codes(progress) == ["progress"]
    assert progress["needs_attention"] is False

    regress = evaluate_attention(
        {**_record(70, rank=11), "subject_name": "数学"},
        [_record(75, rank=5), _record(70, rank=11)],
        [],
    )
    assert regress["rank_change"] == -6
    assert _codes(regress) == ["regress"]
    assert regress["needs_attention"] is True

    consecutive = evaluate_attention(
        {**_record(70, rank=8), "subject_name": "数学"},
        [
            _record(70, rank=1),
            _record(70, rank=4),
            _record(70, rank=8),
        ],
        [],
    )
    assert consecutive["rank_change"] == -4
    assert _codes(consecutive) == ["consecutive_regress"]
    assert "累计下降 7 名" in consecutive["flags"][0]["detail"]


def test_multiple_fail_ignores_missing_and_keeps_zero() -> None:
    three_fails = evaluate_attention(
        {**_record(50, rank=5), "subject_name": "数学"},
        [
            _record(55, rank=3),
            _record(56, rank=4),
            _record(50, rank=5),
        ],
        [],
    )
    assert _codes(three_fails) == ["multiple_fail"]

    with_missing = evaluate_attention(
        {**_record(50, rank=5), "subject_name": "数学"},
        [
            _record(55, rank=4),
            _record(None),
            _record(50, rank=5),
        ],
        [],
    )
    assert _codes(with_missing) == ["multiple_fail"]
    assert "最近 2 次中 2 次" in with_missing["flags"][0]["detail"]

    zero_is_fail = evaluate_attention(
        {**_record(0, rank=6), "subject_name": "数学"},
        [
            _record(0, rank=5),
            _record(None),
            _record(0, rank=6),
        ],
        [],
    )
    assert "low_score" in _codes(zero_is_fail)
    assert "multiple_fail" in _codes(zero_is_fail)


def test_multi_subject_fail_and_subject_bias() -> None:
    multi_fail = evaluate_attention(
        {**_record(50, rank=4), "subject_name": "数学"},
        [_record(50, rank=4)],
        [
            {"subject_name": "数学", "score": 50, "full_score": 100, "pass_score": 60},
            {"subject_name": "物理", "score": 55, "full_score": 100, "pass_score": 60},
            {"subject_name": "英语", "score": 85, "full_score": 100, "pass_score": 60},
        ],
    )
    assert _codes(multi_fail) == ["multi_subject_fail"]

    bias = evaluate_attention(
        {**_record(48, rank=5), "subject_name": "数学"},
        [_record(48, rank=5)],
        [
            {"subject_name": "数学", "score": 48, "full_score": 100, "pass_score": 60},
            {"subject_name": "物理", "score": 95, "full_score": 100, "pass_score": 60},
            {"subject_name": "英语", "score": 95, "full_score": 100, "pass_score": 60},
        ],
    )
    assert _codes(bias) == ["subject_bias"]
    assert "各科平均" in bias["flags"][0]["detail"]

    two_subjects_only = evaluate_attention(
        {**_record(30, rank=2), "subject_name": "数学"},
        [_record(30, rank=2)],
        [
            {"subject_name": "数学", "score": 30, "full_score": 100, "pass_score": 60},
            {"subject_name": "物理", "score": 95, "full_score": 100, "pass_score": 60},
        ],
    )
    assert "subject_bias" not in _codes(two_subjects_only)


def test_rules_are_configurable() -> None:
    narrow = evaluate_attention(
        {**_record(58, rank=1), "subject_name": "数学"},
        [_record(58, rank=1)],
        [],
        {"pass_band_percent": 1, "multi_fail_count": 3},
    )
    assert _codes(narrow) == []

    wide = evaluate_attention(
        {**_record(58, rank=1), "subject_name": "数学"},
        [_record(58, rank=1)],
        [],
        {"pass_band_percent": 20},
    )
    assert "pass_critical" in _codes(wide)

    stricter_fail = evaluate_attention(
        {**_record(50, rank=1), "subject_name": "数学"},
        [_record(55, rank=1), _record(50, rank=1)],
        [],
        {"multi_fail_count": 3},
    )
    assert "multiple_fail" not in _codes(stricter_fail)
