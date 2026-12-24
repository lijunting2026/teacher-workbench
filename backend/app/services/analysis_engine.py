"""教学评价分析引擎：错题四维聚合、常见错误答案与知识点树向上汇总。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re
import unicodedata
from typing import Any, Iterable

QUESTION_TYPE_LABELS = {
    "choice": "单选题",
    "multi": "多选题",
    "judge": "判断题",
    "blank": "填空题",
    "solution": "解答题",
}
QUESTION_TYPE_ORDER = ["choice", "multi", "judge", "blank", "solution"]
BLANK_ANSWER_LABEL = "（未作答）"


@dataclass(frozen=True)
class KnowledgeNode:
    id: str
    name: str
    parent_id: str | None
    aliases: tuple[str, ...] = ()
    subject_name: str = "数学"
    sort_order: int = 0


@dataclass(frozen=True)
class AttemptFact:
    paper_id: str
    paper_title: str
    paper_type: str
    subject_name: str
    paper_date: date
    exam_id: str | None
    exam_name: str | None
    class_id: str | None
    class_name: str | None
    record_id: str
    student_id: str | None
    student_no: str
    student_name: str
    question_id: str
    question_no: str
    question_type: str
    prompt: str
    full_score: float
    score: float
    is_wrong: bool
    is_blank: bool
    is_full_mark: bool
    student_answer: str
    normalized_answer: str
    knowledge_points: tuple[str, ...]


def normalize_knowledge_label(value: Any) -> str:
    """知识点名称与别名比对前统一大小写、全半角和空白。"""

    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    return re.sub(r"\s+", "", text)


def _percent(numerator: int | float, denominator: int | float) -> float:
    if denominator <= 0:
        return 0.0
    return round(float(numerator) / float(denominator) * 100, 1)


def _score_rate(score_sum: float, full_sum: float) -> float:
    if full_sum <= 0:
        return 0.0
    return round(score_sum / full_sum * 100, 1)


def _base_stats(facts: list[AttemptFact]) -> dict[str, Any]:
    attempts = len(facts)
    wrong_count = sum(1 for fact in facts if fact.is_wrong)
    score_sum = sum(fact.score for fact in facts)
    full_sum = sum(fact.full_score for fact in facts)
    return {
        "attempts": attempts,
        "wrong_count": wrong_count,
        "wrong_rate": _percent(wrong_count, attempts),
        "score_rate": _score_rate(score_sum, full_sum),
        "question_count": len({fact.question_id for fact in facts}),
    }


def _common_errors(facts: Iterable[AttemptFact], *, limit: int = 5) -> list[dict[str, Any]]:
    wrong_facts = [fact for fact in facts if fact.is_wrong]
    if not wrong_facts:
        return []
    buckets: dict[str, dict[str, Any]] = {}
    for fact in wrong_facts:
        raw = fact.student_answer.strip()
        normalized = fact.normalized_answer.strip()
        if fact.is_blank:
            key = "__blank__"
            display = BLANK_ANSWER_LABEL
        else:
            key = f"norm:{normalized}" if normalized else f"raw:{raw}"
            display = raw or normalized or BLANK_ANSWER_LABEL
        bucket = buckets.get(key)
        if bucket is None:
            bucket = {
                "answer": display,
                "normalized_answer": normalized,
                "count": 0,
                "is_blank": fact.is_blank,
            }
            buckets[key] = bucket
        bucket["count"] += 1
    total = len(wrong_facts)
    result = []
    for bucket in buckets.values():
        bucket["rate"] = _percent(bucket["count"], total)
        result.append(bucket)
    result.sort(key=lambda item: (-item["count"], item["answer"]))
    return result[:limit]


def _student_key(fact: AttemptFact) -> str:
    return fact.student_id or f"{fact.student_no}|{fact.student_name}"


def _student_refs(facts: Iterable[AttemptFact]) -> list[dict[str, Any]]:
    refs: dict[str, dict[str, Any]] = {}
    for fact in facts:
        if not fact.is_wrong:
            continue
        key = _student_key(fact)
        ref = refs.get(key)
        if ref is None:
            refs[key] = {
                "student_id": fact.student_id,
                "student_no": fact.student_no,
                "student_name": fact.student_name,
                "score": fact.score,
                "full_score": fact.full_score,
                "is_blank": fact.is_blank,
            }
        elif fact.is_blank:
            ref["is_blank"] = True
    return sorted(
        refs.values(),
        key=lambda item: (item["student_no"] or "~", item["student_name"], item["student_id"] or ""),
    )


def _ordered_unique(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _direct_resolved_names(
    labels: Iterable[str],
    lookup: dict[str, str],
    nodes_by_id: dict[str, KnowledgeNode],
) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for label in labels:
        node_id = lookup.get(normalize_knowledge_label(label))
        if not node_id:
            continue
        node = nodes_by_id[node_id]
        if node.name not in seen:
            seen.add(node.name)
            names.append(node.name)
    return names


def _question_summary(
    facts: list[AttemptFact],
    *,
    lookup: dict[str, str],
    nodes_by_id: dict[str, KnowledgeNode],
    top_errors: int = 5,
) -> dict[str, Any]:
    first = facts[0]
    stats = _base_stats(facts)
    score_sum = sum(fact.score for fact in facts)
    return {
        "question_id": first.question_id,
        "paper_id": first.paper_id,
        "paper_title": first.paper_title,
        "paper_type": first.paper_type,
        "subject_name": first.subject_name,
        "paper_date": first.paper_date,
        "exam_id": first.exam_id,
        "exam_name": first.exam_name,
        "class_id": first.class_id,
        "class_name": first.class_name,
        "question_no": first.question_no,
        "question_type": first.question_type,
        "question_type_label": QUESTION_TYPE_LABELS.get(
            first.question_type,
            first.question_type,
        ),
        "prompt": first.prompt,
        "full_score": first.full_score,
        "knowledge_points": _ordered_unique(
            label for fact in facts for label in fact.knowledge_points
        ),
        "resolved_knowledge_points": _direct_resolved_names(
            (label for fact in facts for label in fact.knowledge_points),
            lookup,
            nodes_by_id,
        ),
        "attempts": stats["attempts"],
        "wrong_count": stats["wrong_count"],
        "wrong_rate": stats["wrong_rate"],
        "score_rate": stats["score_rate"],
        "average_score": round(score_sum / len(facts), 2),
        "full_mark_count": sum(1 for fact in facts if fact.is_full_mark),
        "blank_count": sum(1 for fact in facts if fact.is_blank),
        "common_errors": _common_errors(facts, limit=top_errors),
        "wrong_students": _student_refs(facts),
    }


def _weak_question(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "question_id": item["question_id"],
        "paper_id": item["paper_id"],
        "paper_title": item["paper_title"],
        "paper_date": item["paper_date"],
        "question_no": item["question_no"],
        "question_type": item["question_type"],
        "attempts": item["attempts"],
        "wrong_count": item["wrong_count"],
        "wrong_rate": item["wrong_rate"],
        "score_rate": item["score_rate"],
    }


def _tree_layout(
    nodes: list[KnowledgeNode],
) -> tuple[dict[str, int], dict[str, str], dict[str, int], dict[str, list[str]]]:
    nodes_by_id = {node.id: node for node in nodes}
    children: dict[str | None, list[KnowledgeNode]] = defaultdict(list)
    for node in nodes:
        parent_id = node.parent_id if node.parent_id in nodes_by_id else None
        children[parent_id].append(node)
    for values in children.values():
        values.sort(key=lambda item: (item.sort_order, item.name, item.id))

    order_index: dict[str, int] = {}
    full_paths: dict[str, str] = {}
    depths: dict[str, int] = {}
    ordered: list[str] = []

    def walk(node: KnowledgeNode, path: list[str], depth: int) -> None:
        if node.id in order_index:
            return
        order_index[node.id] = len(ordered)
        ordered.append(node.id)
        current_path = [*path, node.name]
        full_paths[node.id] = " / ".join(current_path)
        depths[node.id] = depth
        for child in children.get(node.id, []):
            walk(child, current_path, depth + 1)

    for root in children.get(None, []):
        walk(root, [], 0)
    for node in nodes:
        if node.id not in order_index:
            walk(node, [], 0)
    return order_index, full_paths, depths, {
        node_id: [parent for parent in _ancestors(node_id, nodes_by_id)]
        for node_id in nodes_by_id
    }


def _ancestors(node_id: str, nodes_by_id: dict[str, KnowledgeNode]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    current = nodes_by_id.get(node_id)
    while current is not None and current.parent_id:
        parent_id = current.parent_id
        if parent_id in seen or parent_id not in nodes_by_id:
            break
        seen.add(parent_id)
        result.append(parent_id)
        current = nodes_by_id[parent_id]
    return result


def summarize_attempts(
    facts: list[AttemptFact],
    nodes: list[KnowledgeNode],
) -> dict[str, Any]:
    """按题型、题目、学生、知识点四个维度汇总批改事实。"""

    nodes_by_id = {node.id: node for node in nodes}
    order_index, full_paths, depths, ancestors = _tree_layout(nodes)
    lookups_by_subject: dict[str, dict[str, str]] = defaultdict(dict)
    for node in nodes:
        key = normalize_knowledge_label(node.name)
        if key:
            lookups_by_subject[node.subject_name][key] = node.id
    for node in nodes:
        lookup = lookups_by_subject[node.subject_name]
        for alias in node.aliases:
            key = normalize_knowledge_label(alias)
            if key and key not in lookup:
                lookup[key] = node.id

    def lookup_for(subject_name: str) -> dict[str, str]:
        return lookups_by_subject.get(subject_name, {})

    by_type_groups: dict[str, list[AttemptFact]] = defaultdict(list)
    by_question_groups: dict[str, list[AttemptFact]] = defaultdict(list)
    by_student_groups: dict[str, list[AttemptFact]] = defaultdict(list)
    for fact in facts:
        by_type_groups[fact.question_type].append(fact)
        by_question_groups[fact.question_id].append(fact)
        by_student_groups[_student_key(fact)].append(fact)

    by_question = [
        _question_summary(
            group,
            lookup=lookup_for(group[0].subject_name),
            nodes_by_id=nodes_by_id,
        )
        for group in by_question_groups.values()
    ]
    by_question.sort(
        key=lambda item: (
            -item["wrong_rate"],
            -item["wrong_count"],
            -item["paper_date"].toordinal(),
            item["question_no"],
        )
    )
    question_map = {item["question_id"]: item for item in by_question}

    by_question_type = []
    for question_type in QUESTION_TYPE_ORDER:
        group = by_type_groups.get(question_type)
        if not group:
            continue
        stats = _base_stats(group)
        by_question_type.append(
            {
                "question_type": question_type,
                "label": QUESTION_TYPE_LABELS.get(question_type, question_type),
                **stats,
            }
        )

    by_student = []
    for group in by_student_groups.values():
        first = group[0]
        stats = _base_stats(group)
        wrong_items = []
        for fact in sorted(
            (item for item in group if item.is_wrong),
            key=lambda item: (
                -item.paper_date.toordinal(),
                item.paper_id,
                item.question_no,
            ),
        ):
            wrong_items.append(
                {
                    "question_id": fact.question_id,
                    "paper_id": fact.paper_id,
                    "paper_title": fact.paper_title,
                    "paper_date": fact.paper_date,
                    "question_no": fact.question_no,
                    "question_type": fact.question_type,
                    "prompt": fact.prompt,
                    "knowledge_points": list(fact.knowledge_points),
                    "resolved_knowledge_points": _direct_resolved_names(
                        fact.knowledge_points,
                        lookup_for(fact.subject_name),
                        nodes_by_id,
                    ),
                    "score": fact.score,
                    "full_score": fact.full_score,
                    "is_blank": fact.is_blank,
                    "student_answer": fact.student_answer,
                    "normalized_answer": fact.normalized_answer,
                }
            )
        by_student.append(
            {
                "student_id": first.student_id,
                "student_no": first.student_no,
                "student_name": first.student_name,
                "paper_count": len({fact.paper_id for fact in group}),
                **stats,
                "wrong_questions": wrong_items,
            }
        )
    by_student.sort(
        key=lambda item: (
            -item["wrong_count"],
            -item["wrong_rate"],
            item["score_rate"],
            item["student_no"] or "~",
            item["student_name"],
        )
    )

    node_facts: dict[str, list[AttemptFact]] = defaultdict(list)
    direct_node_facts: dict[str, list[AttemptFact]] = defaultdict(list)
    unmapped_facts: dict[str, list[AttemptFact]] = defaultdict(list)
    unmapped_labels: dict[str, str] = {}
    unmapped_subjects: dict[str, str] = {}
    untagged_attempts = 0

    for fact in facts:
        labels = [label for label in fact.knowledge_points if normalize_knowledge_label(label)]
        if not labels:
            untagged_attempts += 1
            continue
        attributed_ids: set[str] = set()
        direct_ids: set[str] = set()
        unmapped_seen: set[str] = set()
        fact_lookup = lookup_for(fact.subject_name)
        for label in labels:
            key = normalize_knowledge_label(label)
            node_id = fact_lookup.get(key)
            if node_id:
                attributed_ids.add(node_id)
                attributed_ids.update(ancestors.get(node_id, []))
                direct_ids.add(node_id)
            else:
                unmapped_key = f"{fact.subject_name}\0{key}"
                if unmapped_key not in unmapped_seen:
                    unmapped_seen.add(unmapped_key)
                    unmapped_labels.setdefault(unmapped_key, label.strip())
                    unmapped_subjects.setdefault(unmapped_key, fact.subject_name)
                    unmapped_facts[unmapped_key].append(fact)
        for node_id in direct_ids:
            direct_node_facts[node_id].append(fact)
        for node_id in attributed_ids:
            node_facts[node_id].append(fact)

    by_knowledge_point = []
    sorted_nodes = sorted(
        nodes,
        key=lambda node: (order_index.get(node.id, 10**6), node.name),
    )
    for node in sorted_nodes:
        group = node_facts.get(node.id, [])
        stats = _base_stats(group)
        direct_group = direct_node_facts.get(node.id, [])
        weak = sorted(
            (
                question_map[question_id]
                for question_id in {fact.question_id for fact in group}
                if question_id in question_map
            ),
            key=lambda item: (-item["wrong_rate"], -item["wrong_count"], item["question_no"]),
        )
        by_knowledge_point.append(
            {
                "knowledge_point_id": node.id,
                "name": node.name,
                "subject_name": node.subject_name,
                "parent_id": node.parent_id,
                "full_path": full_paths.get(node.id, node.name),
                "depth": depths.get(node.id, 0),
                "sort_order": node.sort_order,
                "aliases": list(node.aliases),
                "direct_attempts": len(direct_group),
                "direct_wrong_count": sum(1 for fact in direct_group if fact.is_wrong),
                **stats,
                "common_errors": _common_errors(group, limit=5),
                "weak_questions": [
                    _weak_question(item) for item in weak[:3]
                ],
            }
        )

    unmapped = []
    for key, group in unmapped_facts.items():
        stats = _base_stats(group)
        weak = sorted(
            (
                question_map[question_id]
                for question_id in {fact.question_id for fact in group}
                if question_id in question_map
            ),
            key=lambda item: (-item["wrong_rate"], -item["wrong_count"], item["question_no"]),
        )
        unmapped.append(
            {
                "name": unmapped_labels.get(key, key),
                "subject_name": unmapped_subjects.get(key, ""),
                "normalized_name": key.split("\0", 1)[-1],
                **stats,
                "common_errors": _common_errors(group, limit=5),
                "weak_questions": [
                    _weak_question(item) for item in weak[:3]
                ],
            }
        )
    unmapped.sort(
        key=lambda item: (
            -item["wrong_count"],
            -item["attempts"],
            item["subject_name"],
            item["name"],
        )
    )

    summary_stats = _base_stats(facts)
    summary = {
        "paper_count": len({fact.paper_id for fact in facts}),
        "record_count": len({fact.record_id for fact in facts}),
        "student_count": len(by_student_groups),
        **summary_stats,
        "knowledge_point_count": len(nodes),
        "unmapped_knowledge_point_count": len(unmapped),
        "untagged_attempts": untagged_attempts,
    }

    return {
        "summary": summary,
        "by_question_type": by_question_type,
        "by_question": by_question,
        "by_student": by_student,
        "by_knowledge_point": by_knowledge_point,
        "unmapped_knowledge_points": unmapped,
    }
