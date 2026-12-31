"""教学底座 JSON 导入：预览（dry-run）与幂等提交。"""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.core.time import utcnow
from app.models import (
    CurriculumStandardNode,
    ExternalResourceLink,
    TextbookNode,
    TextbookVolume,
    User,
)
from app.services import curriculum_service as base
from app.services.errors import CurriculumError

MAX_IMPORT_ITEMS = 5000
KIND_LIST_KEYS = {
    "volume": "volumes",
    "node": "nodes",
    "standard": "standards",
    "link": "links",
}
KIND_ORDER = ("volume", "node", "standard", "link")


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------


def _auto_code(prefix: str, raw: str) -> str:
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{digest}"


def _value_differs(current: Any, desired: Any) -> bool:
    if isinstance(desired, bool):
        return bool(current) != desired
    if isinstance(desired, int) and not isinstance(desired, bool):
        return int(current or 0) != desired
    if isinstance(desired, str):
        return (current or "") != desired
    return current != desired


def _differs(existing: Any, data: dict[str, Any]) -> bool:
    return any(_value_differs(getattr(existing, key), value) for key, value in data.items())


def _apply_fields(model: Any, data: dict[str, Any]) -> None:
    for key, value in data.items():
        setattr(model, key, value)


# ---------------------------------------------------------------------------
# 规划：教材册
# ---------------------------------------------------------------------------


def _plan_volumes(
    db: Session,
    user: User,
    payload: dict[str, Any],
    plan: dict[str, Any],
) -> None:
    top_subject = base.clean_text(payload.get("subject_name"), max_len=80)
    top_edition = base.clean_text(payload.get("edition"), max_len=80)
    seen_keys: set[tuple[str, str, str]] = set()
    for index, raw in enumerate(payload.get("volumes") or [], start=1):
        subject = base.clean_text(raw.get("subject_name") or top_subject, max_len=80)
        edition = base.clean_text(
            raw.get("edition") if raw.get("edition") is not None else top_edition,
            max_len=80,
        )
        name = base.clean_text(raw.get("name"), max_len=160)
        code = base.clean_text(raw.get("code"), max_len=80)
        if not subject:
            plan["errors"].append(f"第 {index} 个教材册：缺少学科名称")
            continue
        if not name:
            plan["errors"].append(f"第 {index} 个教材册：缺少教材册名称")
            continue
        key = (subject, edition, code if code else f"name:{name}")
        if key in seen_keys:
            plan["errors"].append(
                f"教材册重复：{subject} / {edition or '未填版本'} / {name}"
            )
            continue
        seen_keys.add(key)
        query = select(TextbookVolume).where(
            TextbookVolume.owner_id == user.id,
            TextbookVolume.subject_name == subject,
            TextbookVolume.edition == edition,
        )
        if code:
            query = query.where(TextbookVolume.code == code)
        else:
            query = query.where(TextbookVolume.name == name)
        existing = db.scalar(query.limit(1))
        data = {
            "subject_name": subject,
            "edition": edition,
            "grade_name": base.clean_text(raw.get("grade_name"), max_len=40),
            "name": name,
            "code": code or (existing.code if existing else f"vol-{new_id()[:8]}"),
            "sort_order": int(raw.get("sort_order") or 0),
            "note": base.clean_text(raw.get("note")),
        }
        if existing is None:
            action_name = "create"
        elif _differs(existing, data):
            action_name = "update"
        else:
            action_name = "skip"
        plan["volumes"].append(
            {
                "kind": "volume",
                "action": action_name,
                "key": f"{subject} / {edition or '未填版本'} / {name}",
                "title": name,
                "detail": f"编码 {data['code']}",
                "data": data,
                "obj": existing,
                "raw": raw,
            }
        )
        if subject not in plan["subject_names"]:
            plan["subject_names"].append(subject)


# ---------------------------------------------------------------------------
# 规划：教材节点
# ---------------------------------------------------------------------------


def _flatten_nodes(
    nodes: list[dict[str, Any]],
    *,
    parent_code: str | None = None,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for raw in nodes or []:
        node_type = base.clean_text(raw.get("node_type"), max_len=16) or "section"
        title = base.clean_text(raw.get("title"), max_len=160)
        explicit_parent = base.clean_text(raw.get("parent_code"), max_len=80) or parent_code
        code = base.clean_text(raw.get("code"), max_len=80)
        if not code:
            code = _auto_code(
                "auto",
                f"{explicit_parent or 'root'}|{node_type}|{title}",
            )
        entries.append(
            {
                "raw": raw,
                "node_type": node_type,
                "title": title,
                "code": code,
                "parent_code": explicit_parent,
            }
        )
        entries.extend(
            _flatten_nodes(
                raw.get("children") or [],
                parent_code=code,
            )
        )
    return entries


def _resolve_parent_cycle(
    entry: dict[str, Any],
    by_code: dict[str, dict[str, Any]],
) -> bool:
    stack = [entry["code"]]
    seen: set[str] = set()
    current = entry
    while current.get("parent_code"):
        parent_code = current["parent_code"]
        if parent_code in seen or parent_code == entry["code"]:
            return True
        seen.add(parent_code)
        parent = by_code.get(parent_code)
        if parent is None:
            return False
        current = parent
    return False


def _plan_nodes(
    db: Session,
    user: User,
    volume_action: dict[str, Any],
    plan: dict[str, Any],
) -> None:
    raw_volume = volume_action["raw"]
    entries = _flatten_nodes(raw_volume.get("nodes") or [])
    if not entries:
        return
    volume_obj: TextbookVolume | None = volume_action["obj"]
    volume_label = volume_action["title"]
    existing_nodes: list[TextbookNode] = []
    if volume_obj is not None:
        existing_nodes = list(
            db.scalars(
                select(TextbookNode).where(
                    TextbookNode.owner_id == user.id,
                    TextbookNode.volume_id == volume_obj.id,
                )
            ).all()
        )
    existing_by_code = {item.code: item for item in existing_nodes}

    by_code: dict[str, dict[str, Any]] = {}
    for entry in entries:
        label = f"教材册「{volume_label}」节点「{entry['title'] or '未填标题'}」"
        if not entry["title"]:
            plan["errors"].append(f"{label}：缺少标题")
            continue
        if entry["node_type"] not in base.NODE_TYPES:
            plan["errors"].append(f"{label}：节点类型无效（{entry['node_type']}）")
            continue
        if entry["code"] in by_code:
            plan["errors"].append(f"{label}：节点编码 {entry['code']} 在教材册内重复")
            continue
        by_code[entry["code"]] = entry

    # 先确认每个节点的父节点引用
    for entry in entries:
        if entry["code"] not in by_code:
            continue
        label = f"教材册「{volume_label}」节点「{entry['title']}」"
        parent_ref: tuple[str, Any] | None = None
        parent_code = entry.get("parent_code")
        if parent_code:
            if parent_code in by_code:
                parent_ref = ("local", by_code[parent_code])
            elif parent_code in existing_by_code:
                parent_ref = ("db", existing_by_code[parent_code])
            else:
                plan["errors"].append(f"{label}：父节点编码 {parent_code} 不存在")
                continue
            if _resolve_parent_cycle(entry, by_code):
                plan["errors"].append(f"{label}：父节点引用形成循环")
                continue
        entry["parent_ref_raw"] = parent_ref

    # 计算新增/更新/跳过
    for entry in entries:
        if entry["code"] not in by_code or "parent_ref_raw" not in entry:
            continue
        label = f"教材册「{volume_label}」节点「{entry['title']}」"
        existing = existing_by_code.get(entry["code"]) if volume_obj is not None else None
        data = {
            "volume_id": volume_obj.id if volume_obj is not None else None,
            "node_type": entry["node_type"],
            "code": entry["code"],
            "title": entry["title"],
            "keywords": base.clean_text(entry["raw"].get("keywords"), max_len=300),
            "standard_code": base.clean_text(
                entry["raw"].get("standard_code"),
                max_len=80,
            ),
            "sort_order": int(entry["raw"].get("sort_order") or 0),
            "note": base.clean_text(entry["raw"].get("note")),
        }
        parent_ref_raw = entry.get("parent_ref_raw")
        parent_changed = False
        if existing is not None:
            if parent_ref_raw is None:
                parent_changed = existing.parent_id is not None
            elif parent_ref_raw[0] == "db":
                parent_changed = existing.parent_id != parent_ref_raw[1].id
            else:
                parent_entry = parent_ref_raw[1]
                parent_existing = existing_by_code.get(parent_entry["code"])
                parent_changed = (
                    parent_existing is None or existing.parent_id != parent_existing.id
                )
        if existing is None:
            action_name = "create"
        elif _differs(existing, data) or parent_changed:
            action_name = "update"
        else:
            action_name = "skip"
        plan["nodes"].append(
            {
                "kind": "node",
                "action": action_name,
                "key": f"{volume_label} / {entry['code']}",
                "title": entry["title"],
                "detail": f"类型 {entry['node_type']}",
                "data": data,
                "obj": existing,
                "volume_action": volume_action,
                "code": entry["code"],
                "parent_ref_raw": parent_ref_raw,
            }
        )
        if volume_action["data"].get("subject_name") not in plan["subject_names"]:
            plan["subject_names"].append(volume_action["data"]["subject_name"])

    # 解析父节点引用为 action 或 DB 模型
    actions_by_code = {
        action["code"]: action
        for action in plan["nodes"]
        if action["volume_action"] is volume_action
    }
    for action in plan["nodes"]:
        if action["volume_action"] is not volume_action:
            continue
        raw_ref = action["parent_ref_raw"]
        if raw_ref is None:
            action["parent_ref"] = None
        elif raw_ref[0] == "db":
            action["parent_ref"] = ("db", raw_ref[1])
        else:
            parent_entry = raw_ref[1]
            parent_action = actions_by_code.get(parent_entry["code"])
            action["parent_ref"] = (
                ("action", parent_action) if parent_action is not None else None
            )


# ---------------------------------------------------------------------------
# 规划：课标节点
# ---------------------------------------------------------------------------


def _plan_standards(
    db: Session,
    user: User,
    payload: dict[str, Any],
    plan: dict[str, Any],
) -> None:
    top_subject = base.clean_text(payload.get("subject_name"), max_len=80)
    top_edition = base.clean_text(payload.get("edition"), max_len=80)
    raw_items = payload.get("standards") or []
    if not raw_items:
        return

    entries: list[dict[str, Any]] = []
    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for index, raw in enumerate(raw_items, start=1):
        subject = base.clean_text(raw.get("subject_name") or top_subject, max_len=80)
        edition = base.clean_text(
            raw.get("edition") if raw.get("edition") is not None else top_edition,
            max_len=80,
        )
        title = base.clean_text(raw.get("title"), max_len=160)
        if not subject:
            plan["errors"].append(f"第 {index} 个课标节点：缺少学科名称")
            continue
        if not title:
            plan["errors"].append(f"第 {index} 个课标节点：缺少标题")
            continue
        code = base.clean_text(raw.get("code"), max_len=80) or _auto_code(
            "std",
            f"{subject}|{edition}|{title}",
        )
        key = (subject, edition, code)
        if key in by_key:
            plan["errors"].append(f"课标节点编码重复：{subject} / {edition or '未填版本'} / {code}")
            continue
        entry = {
            "raw": raw,
            "subject_name": subject,
            "edition": edition,
            "code": code,
            "title": title,
            "parent_code": base.clean_text(raw.get("parent_code"), max_len=80) or None,
        }
        entries.append(entry)
        by_key[key] = entry

    # 查询现有课标
    existing_all = list(
        db.scalars(
            select(CurriculumStandardNode).where(
                CurriculumStandardNode.owner_id == user.id,
            )
        ).all()
    )
    existing_by_key = {
        (item.subject_name, item.edition, item.code): item for item in existing_all
    }
    # 校验父引用
    subject_code_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    for entry in entries:
        subject_code_map[
            (entry["subject_name"], entry["edition"], entry["code"])
        ] = entry
    for entry in entries:
        label = f"课标节点「{entry['title']}」"
        entry["parent_ok"] = True
        entry["parent_ref_raw"] = None
        parent_code = entry["parent_code"]
        if not parent_code:
            continue
        if parent_code == entry["code"]:
            entry["parent_ok"] = False
            plan["errors"].append(f"{label}：父节点不能是自身")
            continue
        parent_entry = subject_code_map.get(
            (entry["subject_name"], entry["edition"], parent_code)
        )
        if parent_entry is not None:
            # 检查循环
            cursor = parent_entry
            seen: set[str] = set()
            cyclic = False
            while cursor is not None:
                if cursor["code"] == entry["code"] or cursor["code"] in seen:
                    cyclic = True
                    break
                seen.add(cursor["code"])
                if not cursor["parent_code"]:
                    break
                cursor = subject_code_map.get(
                    (cursor["subject_name"], cursor["edition"], cursor["parent_code"])
                )
            if cyclic:
                entry["parent_ok"] = False
                plan["errors"].append(f"{label}：父节点引用形成循环")
                continue
            entry["parent_ref_raw"] = ("local", parent_entry)
            continue
        db_parent = existing_by_key.get(
            (entry["subject_name"], entry["edition"], parent_code)
        )
        if db_parent is None:
            entry["parent_ok"] = False
            plan["errors"].append(f"{label}：父节点编码 {parent_code} 不存在")
            continue
        entry["parent_ref_raw"] = ("db", db_parent)

    # 计算动作
    for entry in entries:
        if not entry.get("parent_ok", True):
            continue
        existing = existing_by_key.get(
            (entry["subject_name"], entry["edition"], entry["code"])
        )
        raw = entry["raw"]
        data = {
            "subject_name": entry["subject_name"],
            "edition": entry["edition"],
            "code": entry["code"],
            "title": entry["title"],
            "content": base.clean_text(raw.get("content")),
            "level": base.clean_text(raw.get("level"), max_len=40),
            "sort_order": int(raw.get("sort_order") or 0),
            "note": base.clean_text(raw.get("note")),
        }
        parent_ref_raw = entry.get("parent_ref_raw")
        parent_changed = False
        if existing is not None:
            if parent_ref_raw is None:
                parent_changed = existing.parent_id is not None
            elif parent_ref_raw[0] == "db":
                parent_changed = existing.parent_id != parent_ref_raw[1].id
            else:
                parent_entry = parent_ref_raw[1]
                parent_existing = existing_by_key.get(
                    (parent_entry["subject_name"], parent_entry["edition"], parent_entry["code"])
                )
                parent_changed = (
                    parent_existing is None or existing.parent_id != parent_existing.id
                )
        if existing is None:
            action_name = "create"
        elif _differs(existing, data) or parent_changed:
            action_name = "update"
        else:
            action_name = "skip"
        action = {
            "kind": "standard",
            "action": action_name,
            "key": f"{entry['subject_name']} / {entry['edition'] or '未填版本'} / {entry['code']}",
            "title": entry["title"],
            "detail": f"课标 {entry['code']}",
            "data": data,
            "obj": existing,
            "parent_ref_raw": parent_ref_raw,
            "subject_name": entry["subject_name"],
            "edition": entry["edition"],
            "code": entry["code"],
        }
        plan["standards"].append(action)
        if entry["subject_name"] not in plan["subject_names"]:
            plan["subject_names"].append(entry["subject_name"])

    # 解析父 action 引用
    actions_by_key = {
        (action["subject_name"], action["edition"], action["code"]): action
        for action in plan["standards"]
    }
    for action in plan["standards"]:
        raw_ref = action.get("parent_ref_raw")
        if raw_ref is None:
            action["parent_ref"] = None
        elif raw_ref[0] == "db":
            action["parent_ref"] = ("db", raw_ref[1])
        else:
            parent_entry = raw_ref[1]
            parent_action = actions_by_key.get(
                (parent_entry["subject_name"], parent_entry["edition"], parent_entry["code"])
            )
            action["parent_ref"] = (
                ("action", parent_action) if parent_action is not None else None
            )


# ---------------------------------------------------------------------------
# 规划：外部资源链接
# ---------------------------------------------------------------------------


def _find_volume_ref(
    db: Session,
    user: User,
    plan: dict[str, Any],
    *,
    subject: str,
    volume_code: str,
    volume_name: str,
) -> tuple[str, Any] | None:
    for action in plan["volumes"]:
        data = action["data"]
        if data["subject_name"] != subject:
            continue
        if volume_code and data["code"] == volume_code:
            return ("action", action)
        if not volume_code and volume_name and data["name"] == volume_name:
            return ("action", action)
    query = select(TextbookVolume).where(
        TextbookVolume.owner_id == user.id,
        TextbookVolume.subject_name == subject,
    )
    if volume_code:
        query = query.where(TextbookVolume.code == volume_code)
    elif volume_name:
        query = query.where(TextbookVolume.name == volume_name)
    else:
        return None
    volume = db.scalar(query.limit(1))
    return ("db", volume) if volume is not None else None


def _find_node_ref(
    db: Session,
    user: User,
    plan: dict[str, Any],
    *,
    volume_ref: tuple[str, Any],
    node_code: str,
) -> tuple[str, Any] | None:
    if volume_ref[0] == "action":
        volume_action = volume_ref[1]
        for action in plan["nodes"]:
            if action["volume_action"] is volume_action and action["code"] == node_code:
                return ("action", action)
        volume_obj: TextbookVolume | None = volume_action["obj"]
        if volume_obj is None:
            return None
        volume_id = volume_obj.id
    else:
        volume_id = volume_ref[1].id
    node = db.scalar(
        select(TextbookNode)
        .where(
            TextbookNode.owner_id == user.id,
            TextbookNode.volume_id == volume_id,
            TextbookNode.code == node_code,
        )
        .limit(1)
    )
    return ("db", node) if node is not None else None


def _plan_links(
    db: Session,
    user: User,
    payload: dict[str, Any],
    plan: dict[str, Any],
) -> None:
    top_subject = base.clean_text(payload.get("subject_name"), max_len=80)
    seen_keys: set[tuple[str, str, str]] = set()
    for index, raw in enumerate(payload.get("links") or [], start=1):
        subject = base.clean_text(raw.get("subject_name") or top_subject, max_len=80)
        provider = base.clean_text(raw.get("provider"), max_len=32) or "custom"
        title = base.clean_text(raw.get("title"), max_len=160)
        url = base.clean_text(raw.get("url"), max_len=500)
        scope = base.clean_text(raw.get("scope"), max_len=16) or "global"
        label = f"第 {index} 个外部链接「{title or '未填标题'}」"
        if not subject:
            plan["errors"].append(f"{label}：缺少学科名称")
            continue
        if not title:
            plan["errors"].append(f"{label}：缺少标题")
            continue
        try:
            url = base.validate_url(url)
        except CurriculumError as exc:
            plan["errors"].append(f"{label}：{exc.message}")
            continue
        if scope not in base.LINK_SCOPES:
            plan["errors"].append(f"{label}：作用域无效（{scope}）")
            continue
        key = (subject, provider, url)
        if key in seen_keys:
            plan["errors"].append(f"{label}：同一学科下链接重复")
            continue
        seen_keys.add(key)

        volume_code = base.clean_text(raw.get("volume_code"), max_len=80)
        volume_name = base.clean_text(raw.get("volume_name"), max_len=160)
        node_code = base.clean_text(raw.get("node_code"), max_len=80)
        volume_ref: tuple[str, Any] | None = None
        node_ref: tuple[str, Any] | None = None
        if scope in {"volume", "node"}:
            if not volume_code and not volume_name:
                plan["errors"].append(
                    f"{label}：{'册级' if scope == 'volume' else '节点级'}链接需要提供 volume_code 或 volume_name"
                )
                continue
            volume_ref = _find_volume_ref(
                db,
                user,
                plan,
                subject=subject,
                volume_code=volume_code,
                volume_name=volume_name,
            )
            if volume_ref is None:
                plan["errors"].append(
                    f"{label}：找不到教材册（{volume_code or volume_name}）"
                )
                continue
        if scope == "node":
            if not node_code:
                plan["errors"].append(f"{label}：节点级链接需要提供 node_code")
                continue
            node_ref = _find_node_ref(
                db,
                user,
                plan,
                volume_ref=volume_ref,  # type: ignore[arg-type]
                node_code=node_code,
            )
            if node_ref is None:
                plan["errors"].append(f"{label}：找不到节点（{node_code}）")
                continue

        existing = db.scalar(
            select(ExternalResourceLink)
            .where(
                ExternalResourceLink.owner_id == user.id,
                ExternalResourceLink.subject_name == subject,
                ExternalResourceLink.provider == provider,
                ExternalResourceLink.url == url,
            )
            .limit(1)
        )
        data = {
            "subject_name": subject,
            "provider": provider,
            "title": title,
            "url": url,
            "scope": scope,
            "keywords": base.clean_text(raw.get("keywords"), max_len=300),
            "offline_hint": base.clean_text(raw.get("offline_hint"), max_len=300),
            "enabled": bool(raw.get("enabled", True)),
            "sort_order": int(raw.get("sort_order") or 0),
        }
        ref_changed = False
        if existing is not None:
            desired_volume_id, volume_pending = _resolve_ref_id(volume_ref)
            desired_node_id, node_pending = _resolve_ref_id(node_ref)
            ref_changed = (
                volume_pending
                or node_pending
                or existing.volume_id != desired_volume_id
                or existing.node_id != desired_node_id
            )
        if existing is None:
            action_name = "create"
        elif _differs(existing, data) or ref_changed:
            action_name = "update"
        else:
            action_name = "skip"
        plan["links"].append(
            {
                "kind": "link",
                "action": action_name,
                "key": f"{subject} / {provider} / {title}",
                "title": title,
                "detail": f"{scope} · {url}",
                "data": data,
                "obj": existing,
                "volume_ref": volume_ref,
                "node_ref": node_ref,
                "subject_name": subject,
            }
        )
        if subject not in plan["subject_names"]:
            plan["subject_names"].append(subject)


def _resolve_ref_id(ref: tuple[str, Any] | None) -> tuple[str | None, bool]:
    """返回 (已存在的 ID, 是否仍待创建)。"""
    if ref is None:
        return None, False
    if ref[0] == "db":
        return ref[1].id, False
    action = ref[1]
    obj = action.get("obj")
    if obj is not None:
        return obj.id, False
    return None, True


# ---------------------------------------------------------------------------
# 规划入口与结果
# ---------------------------------------------------------------------------


def _plan_import(
    db: Session,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan: dict[str, Any] = {
        "volumes": [],
        "nodes": [],
        "standards": [],
        "links": [],
        "errors": [],
        "subject_names": [],
    }
    raw_volumes = payload.get("volumes") or []
    raw_standards = payload.get("standards") or []
    raw_links = payload.get("links") or []
    total_items = len(raw_volumes) + len(raw_standards) + len(raw_links)
    if total_items == 0:
        plan["errors"].append("导入内容为空，请至少提供教材册、课标节点或外部链接中的一项")
        return plan
    if total_items > MAX_IMPORT_ITEMS:
        plan["errors"].append(f"一次导入最多 {MAX_IMPORT_ITEMS} 条，请分批导入")
        return plan

    _plan_volumes(db, user, payload, plan)
    for volume_action in plan["volumes"]:
        _plan_nodes(db, user, volume_action, plan)
    _plan_standards(db, user, payload, plan)
    _plan_links(db, user, payload, plan)
    return plan


def _build_result(plan: dict[str, Any], *, committed: bool) -> dict[str, Any]:
    counts = {
        "volumes": {"create": 0, "update": 0, "skip": 0},
        "nodes": {"create": 0, "update": 0, "skip": 0},
        "standards": {"create": 0, "update": 0, "skip": 0},
        "links": {"create": 0, "update": 0, "skip": 0},
    }
    samples: list[dict[str, Any]] = []
    has_change = False
    for kind in KIND_ORDER:
        list_key = KIND_LIST_KEYS[kind]
        for action in plan[list_key]:
            counts[list_key][action["action"]] += 1
            if action["action"] != "skip":
                has_change = True
            if len(samples) < 16:
                samples.append(
                    {
                        "kind": kind,
                        "action": action["action"],
                        "key": action["key"],
                        "title": action["title"],
                        "detail": action.get("detail", ""),
                    }
                )
    errors = list(plan["errors"])
    return {
        "committed": committed,
        "subject_names": list(plan["subject_names"]),
        "volumes": counts["volumes"],
        "nodes": counts["nodes"],
        "standards": counts["standards"],
        "links": counts["links"],
        "samples": samples,
        "errors": errors,
        "can_commit": (not errors) and has_change,
    }


def preview_import(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = _plan_import(db, user, payload)
    return _build_result(plan, committed=False)


def _resolve_model(ref: tuple[str, Any] | None) -> Any:
    if ref is None:
        return None
    if ref[0] == "db":
        return ref[1]
    return ref[1].get("obj")


def commit_import(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    plan = _plan_import(db, user, payload)
    if plan["errors"]:
        raise CurriculumError("导入内容有误：" + "；".join(plan["errors"][:3]))
    result = _build_result(plan, committed=True)
    if not result["can_commit"]:
        return result

    try:
        # 1. 教材册
        for action in plan["volumes"]:
            if action["action"] == "create":
                model = TextbookVolume(owner_id=user.id, **action["data"])
                db.add(model)
                db.flush()
                action["obj"] = model
            elif action["action"] == "update":
                _apply_fields(action["obj"], action["data"])
                action["obj"].updated_at = utcnow()
        db.flush()

        # 2. 教材节点：先写入节点，再回填 parent_id，避免自引用顺序问题
        for action in plan["nodes"]:
            volume_model = _resolve_model(("action", action["volume_action"]))
            data = dict(action["data"])
            data["volume_id"] = volume_model.id
            if action["action"] == "create":
                model = TextbookNode(owner_id=user.id, **data)
                db.add(model)
                db.flush()
                action["obj"] = model
            elif action["action"] == "update":
                _apply_fields(action["obj"], data)
                action["obj"].updated_at = utcnow()
        db.flush()
        for action in plan["nodes"]:
            if action["action"] == "skip":
                continue
            parent_model = _resolve_model(action["parent_ref"])
            action["obj"].parent_id = parent_model.id if parent_model is not None else None
        db.flush()

        # 3. 课标节点
        for action in plan["standards"]:
            if action["action"] == "create":
                model = CurriculumStandardNode(owner_id=user.id, **action["data"])
                db.add(model)
                db.flush()
                action["obj"] = model
            elif action["action"] == "update":
                _apply_fields(action["obj"], action["data"])
                action["obj"].updated_at = utcnow()
        db.flush()
        for action in plan["standards"]:
            if action["action"] == "skip":
                continue
            parent_model = _resolve_model(action["parent_ref"])
            action["obj"].parent_id = parent_model.id if parent_model is not None else None
        db.flush()

        # 4. 外部资源链接
        for action in plan["links"]:
            volume_model = _resolve_model(action["volume_ref"])
            node_model = _resolve_model(action["node_ref"])
            volume_id = volume_model.id if volume_model is not None else None
            node_id = node_model.id if node_model is not None else None
            if action["action"] == "create":
                model = ExternalResourceLink(
                    owner_id=user.id,
                    volume_id=volume_id,
                    node_id=node_id,
                    **action["data"],
                )
                db.add(model)
            elif action["action"] == "update":
                _apply_fields(action["obj"], action["data"])
                action["obj"].volume_id = volume_id
                action["obj"].node_id = node_id
                action["obj"].updated_at = utcnow()
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result
