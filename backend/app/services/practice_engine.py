"""S9-6 同类题筛选引擎：按知识点、题型、难度与使用时间排序。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import unicodedata
from typing import Iterable

from app.services.analysis_engine import (
    QUESTION_TYPE_LABELS,
    KnowledgeNode,
    normalize_knowledge_label,
)

DIFFICULTY_LABELS = {
    "easy": "容易",
    "medium": "中等",
    "hard": "较难",
}
DIFFICULTY_LEVELS = {
    "easy": 0,
    "medium": 1,
    "hard": 2,
}
DIFFICULTY_WEIGHTS = {
    0: 14,
    1: 7,
    2: 0,
}


@dataclass(frozen=True)
class PracticeQuestionSnapshot:
    question_type: str
    prompt: str
    knowledge_points: tuple[str, ...] = ()
    difficulty: str = "medium"
    score: float = 5.0


@dataclass(frozen=True)
class SimilarQuestionCandidate:
    id: str
    question_type: str
    prompt: str
    knowledge_points: tuple[str, ...] = ()
    difficulty: str = "medium"
    score: float = 5.0
    usage_count: int = 0
    last_used_at: datetime | None = None


def _normalize_prompt(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    return "".join(text.split())


def _build_knowledge_maps(
    nodes: Iterable[KnowledgeNode],
) -> tuple[dict[str, str], dict[str, KnowledgeNode], dict[str, list[str]]]:
    nodes_by_id: dict[str, KnowledgeNode] = {}
    label_lookup: dict[str, str] = {}
    for node in nodes:
        nodes_by_id[node.id] = node
        name_key = normalize_knowledge_label(node.name)
        if name_key:
            label_lookup.setdefault(name_key, node.id)
        for alias in node.aliases:
            alias_key = normalize_knowledge_label(alias)
            if alias_key:
                label_lookup.setdefault(alias_key, node.id)

    ancestors: dict[str, list[str]] = {}
    for node in nodes_by_id.values():
        chain: list[str] = []
        seen: set[str] = set()
        current = node
        while current.parent_id and current.parent_id in nodes_by_id:
            parent_id = current.parent_id
            if parent_id in seen:
                break
            seen.add(parent_id)
            chain.append(parent_id)
            current = nodes_by_id[parent_id]
        ancestors[node.id] = chain
    return label_lookup, nodes_by_id, ancestors


def _label_token_sets(
    labels: Iterable[str],
    *,
    label_lookup: dict[str, str],
    ancestors: dict[str, list[str]],
) -> tuple[set[str], set[str], set[str]]:
    exact_nodes: set[str] = set()
    expanded_nodes: set[str] = set()
    raw_labels: set[str] = set()
    for label in labels:
        normalized = normalize_knowledge_label(label)
        if not normalized:
            continue
        node_id = label_lookup.get(normalized)
        if node_id:
            exact_nodes.add(node_id)
            expanded_nodes.add(node_id)
            expanded_nodes.update(ancestors.get(node_id, []))
        else:
            raw_labels.add(normalized)
    return exact_nodes, expanded_nodes, raw_labels


def _knowledge_match(
    target: PracticeQuestionSnapshot,
    candidate: SimilarQuestionCandidate,
    *,
    label_lookup: dict[str, str],
    nodes_by_id: dict[str, KnowledgeNode],
    ancestors: dict[str, list[str]],
) -> tuple[int, list[str]]:
    target_exact, target_expanded, target_raw = _label_token_sets(
        target.knowledge_points,
        label_lookup=label_lookup,
        ancestors=ancestors,
    )
    candidate_exact, candidate_expanded, candidate_raw = _label_token_sets(
        candidate.knowledge_points,
        label_lookup=label_lookup,
        ancestors=ancestors,
    )

    exact_shared = target_exact & candidate_exact
    if exact_shared:
        node = nodes_by_id[sorted(exact_shared)[0]]
        return 45, [f"同知识点：{node.name}"]

    raw_shared = target_raw & candidate_raw
    if raw_shared:
        return 40, [f"同知识点：{sorted(raw_shared)[0]}"]

    if target_exact & candidate_expanded:
        shared = sorted(target_exact & candidate_expanded)[0]
        node = nodes_by_id[shared]
        return 24, [f"关联知识点：{node.name}"]

    if candidate_exact & target_expanded:
        shared = sorted(candidate_exact & target_expanded)[0]
        node = nodes_by_id[shared]
        return 24, [f"关联知识点：{node.name}"]

    sibling_shared = target_expanded & candidate_expanded
    if sibling_shared:
        shared = sorted(sibling_shared)[0]
        node = nodes_by_id[shared]
        return 10, [f"同属知识模块：{node.name}"]

    return 0, []


def rank_similar_candidates(
    target: PracticeQuestionSnapshot,
    candidates: Iterable[SimilarQuestionCandidate],
    *,
    knowledge_nodes: Iterable[KnowledgeNode] = (),
    exclude_ids: Iterable[str] = (),
    exclude_prompts: Iterable[str] = (),
    limit: int = 2,
    now: datetime | None = None,
) -> list[dict[str, object]]:
    """返回与目标题最相近的候选，包含匹配分与可读理由。"""

    if limit <= 0:
        return []

    excluded_ids = {str(item) for item in exclude_ids if item}
    excluded_prompts = {
        _normalize_prompt(item) for item in exclude_prompts if _normalize_prompt(item)
    }
    excluded_prompts.add(_normalize_prompt(target.prompt))

    label_lookup, nodes_by_id, ancestors = _build_knowledge_maps(knowledge_nodes)
    current_time = now or datetime.now(timezone.utc).replace(tzinfo=None)
    recent_cutoff = current_time - timedelta(days=30)

    ranked: list[tuple[float, int, datetime, str, dict[str, object]]] = []
    seen_prompts: set[str] = set()

    for candidate in candidates:
        if candidate.id in excluded_ids:
            continue
        prompt_key = _normalize_prompt(candidate.prompt)
        if not prompt_key or prompt_key in excluded_prompts or prompt_key in seen_prompts:
            continue

        knowledge_score, reasons = _knowledge_match(
            target,
            candidate,
            label_lookup=label_lookup,
            nodes_by_id=nodes_by_id,
            ancestors=ancestors,
        )
        type_match = candidate.question_type == target.question_type
        if knowledge_score <= 0 and not type_match:
            continue

        score = float(knowledge_score)
        if type_match:
            score += 20
            type_label = QUESTION_TYPE_LABELS.get(
                candidate.question_type,
                candidate.question_type,
            )
            reasons.append(f"同题型：{type_label}")

        target_level = DIFFICULTY_LEVELS.get(target.difficulty, 1)
        candidate_level = DIFFICULTY_LEVELS.get(candidate.difficulty, 1)
        difficulty_gap = abs(target_level - candidate_level)
        score += DIFFICULTY_WEIGHTS.get(difficulty_gap, 0)
        if difficulty_gap <= 1:
            difficulty_label = DIFFICULTY_LABELS.get(
                candidate.difficulty,
                candidate.difficulty,
            )
            reasons.append(f"难度接近：{difficulty_label}")

        score_gap = abs(float(candidate.score) - float(target.score))
        if score_gap <= 0.5:
            score += 5
        elif score_gap <= 2:
            score += 3

        if candidate.usage_count > 0:
            score -= min(candidate.usage_count, 6) * 2
        if candidate.last_used_at is not None and candidate.last_used_at >= recent_cutoff:
            score -= 8
        elif candidate.usage_count == 0:
            score += 2
            reasons.append("近 30 天未使用")

        if score <= 0:
            continue

        seen_prompts.add(prompt_key)
        item = {
            "candidate_id": candidate.id,
            "score": round(score, 1),
            "reasons": reasons,
            "match_reason": " · ".join(reasons),
        }
        last_used = candidate.last_used_at or datetime.min
        ranked.append((score, candidate.usage_count, last_used, candidate.id, item))

    ranked.sort(key=lambda entry: (-entry[0], entry[1], entry[2], entry[3]))
    return [entry[4] for entry in ranked[:limit]]
