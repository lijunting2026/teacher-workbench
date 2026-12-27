"""S9-6 同类题筛选引擎测试：知识点别名、上下级、重复排除与使用惩罚。"""

from __future__ import annotations

from datetime import datetime

from app.services.analysis_engine import KnowledgeNode
from app.services.practice_engine import (
    PracticeQuestionSnapshot,
    SimilarQuestionCandidate,
    rank_similar_candidates,
)


def _nodes() -> list[KnowledgeNode]:
    return [
        KnowledgeNode(id="kp-func", name="函数", parent_id=None),
        KnowledgeNode(
            id="kp-mono",
            name="单调性",
            parent_id="kp-func",
            aliases=("函数的单调性",),
        ),
        KnowledgeNode(id="kp-deriv", name="导数", parent_id="kp-func"),
        KnowledgeNode(id="kp-set", name="集合", parent_id=None),
    ]


def test_rank_similar_prefers_knowledge_alias_type_and_fresh_usage() -> None:
    now = datetime(2026, 12, 27, 10, 0, 0)
    target = PracticeQuestionSnapshot(
        question_type="choice",
        prompt="原题：判断函数单调性",
        knowledge_points=("函数的单调性",),
        difficulty="medium",
        score=5,
    )
    candidates = [
        SimilarQuestionCandidate(
            id="same",
            question_type="choice",
            prompt="同类题：函数单调性判断",
            knowledge_points=("单调性",),
            difficulty="medium",
            score=5,
            usage_count=0,
        ),
        SimilarQuestionCandidate(
            id="used",
            question_type="choice",
            prompt="近期用过的单调性题",
            knowledge_points=("单调性",),
            difficulty="medium",
            score=5,
            usage_count=4,
            last_used_at=datetime(2026, 12, 20, 10, 0, 0),
        ),
        SimilarQuestionCandidate(
            id="different-type",
            question_type="blank",
            prompt="单调性填空题",
            knowledge_points=("函数的单调性",),
            difficulty="medium",
            score=5,
        ),
        SimilarQuestionCandidate(
            id="sibling",
            question_type="choice",
            prompt="导数选择题",
            knowledge_points=("导数",),
            difficulty="medium",
            score=5,
        ),
        SimilarQuestionCandidate(
            id="same-type-only",
            question_type="choice",
            prompt="集合选择题",
            knowledge_points=("集合",),
            difficulty="easy",
            score=10,
        ),
        SimilarQuestionCandidate(
            id="duplicate-prompt",
            question_type="choice",
            prompt="原题：判断函数单调性",
            knowledge_points=("单调性",),
            difficulty="medium",
            score=5,
        ),
        SimilarQuestionCandidate(
            id="unrelated",
            question_type="solution",
            prompt="集合解答题",
            knowledge_points=("集合",),
            difficulty="hard",
            score=12,
        ),
    ]

    ranked = rank_similar_candidates(
        target,
        candidates,
        knowledge_nodes=_nodes(),
        limit=6,
        now=now,
    )
    ids = [item["candidate_id"] for item in ranked]
    assert ids[0] == "same"
    assert ids.index("used") < ids.index("different-type")
    assert ids.index("different-type") < ids.index("sibling")
    assert ids.index("sibling") < ids.index("same-type-only")
    assert "duplicate-prompt" not in ids
    assert "unrelated" not in ids
    assert ranked[0]["match_reason"].startswith("同知识点：单调性")
    assert "同题型：单选题" in ranked[0]["match_reason"]
    assert "近 30 天未使用" in ranked[0]["match_reason"]
    assert "同属知识模块：函数" in next(
        item["match_reason"] for item in ranked if item["candidate_id"] == "sibling"
    )


def test_rank_similar_respects_exclusions_limit_and_empty_knowledge() -> None:
    target = PracticeQuestionSnapshot(
        question_type="solution",
        prompt="证明题",
        knowledge_points=(),
        difficulty="hard",
        score=10,
    )
    candidates = [
        SimilarQuestionCandidate(
            id="excluded",
            question_type="solution",
            prompt="已在篮中的解答题",
            difficulty="hard",
            score=10,
        ),
        SimilarQuestionCandidate(
            id="first",
            question_type="solution",
            prompt="另一道解答题",
            difficulty="hard",
            score=10,
        ),
        SimilarQuestionCandidate(
            id="second",
            question_type="solution",
            prompt="再一道解答题",
            difficulty="medium",
            score=12,
        ),
    ]
    ranked = rank_similar_candidates(
        target,
        candidates,
        exclude_ids={"excluded"},
        limit=1,
    )
    assert [item["candidate_id"] for item in ranked] == ["first"]
    assert ranked[0]["match_reason"].startswith("同题型：解答题")
    assert rank_similar_candidates(target, candidates, limit=0) == []
