"""教学底座服务：教材册、教材节点、课标节点、外部资源链接与课时作战室聚合。"""

from __future__ import annotations

from datetime import datetime
import json
import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.core.time import utcnow
from app.models import (
    Assignment,
    CurriculumStandardNode,
    Exam,
    ExternalResourceLink,
    LessonPlan,
    TeachingResource,
    TextbookNode,
    TextbookVolume,
    User,
)
from app.services.errors import CurriculumError

NODE_TYPES = {"unit", "chapter", "section", "lesson"}
LINK_SCOPES = {"global", "volume", "node"}
PROVIDERS = {"smartedu", "ima", "geogebra", "netboard", "bilibili", "custom"}


# ---------------------------------------------------------------------------
# 通用校验与序列化
# ---------------------------------------------------------------------------


def clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    if max_len is not None:
        return text[:max_len]
    return text


def clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = clean_text(value, max_len=max_len)
    return text or None


def validate_url(value: Any) -> str:
    url = clean_text(value, max_len=500)
    if not url:
        raise CurriculumError("资源链接不能为空")
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise CurriculumError("资源链接必须以 http:// 或 https:// 开头")
    return url


def volume_out(volume: TextbookVolume) -> dict[str, Any]:
    return {
        "id": volume.id,
        "subject_name": volume.subject_name,
        "edition": volume.edition,
        "grade_name": volume.grade_name,
        "name": volume.name,
        "code": volume.code,
        "sort_order": volume.sort_order,
        "note": volume.note,
        "created_at": volume.created_at,
        "updated_at": volume.updated_at,
    }


def node_out(node: TextbookNode) -> dict[str, Any]:
    return {
        "id": node.id,
        "volume_id": node.volume_id,
        "parent_id": node.parent_id,
        "node_type": node.node_type,
        "code": node.code,
        "title": node.title,
        "keywords": node.keywords,
        "standard_code": node.standard_code,
        "sort_order": node.sort_order,
        "note": node.note,
        "created_at": node.created_at,
        "updated_at": node.updated_at,
    }


def standard_out(node: CurriculumStandardNode) -> dict[str, Any]:
    return {
        "id": node.id,
        "subject_name": node.subject_name,
        "edition": node.edition,
        "code": node.code,
        "title": node.title,
        "content": node.content,
        "parent_id": node.parent_id,
        "level": node.level,
        "sort_order": node.sort_order,
        "note": node.note,
        "created_at": node.created_at,
        "updated_at": node.updated_at,
    }


def link_out(link: ExternalResourceLink) -> dict[str, Any]:
    return {
        "id": link.id,
        "subject_name": link.subject_name,
        "provider": link.provider,
        "title": link.title,
        "url": link.url,
        "scope": link.scope,
        "volume_id": link.volume_id,
        "node_id": link.node_id,
        "keywords": link.keywords,
        "offline_hint": link.offline_hint,
        "enabled": link.enabled,
        "sort_order": link.sort_order,
        "last_checked_at": link.last_checked_at,
        "created_at": link.created_at,
        "updated_at": link.updated_at,
    }


# ---------------------------------------------------------------------------
# 查询辅助
# ---------------------------------------------------------------------------


def _get_volume(db: Session, user: User, volume_id: str) -> TextbookVolume:
    volume = db.scalar(
        select(TextbookVolume).where(
            TextbookVolume.id == volume_id,
            TextbookVolume.owner_id == user.id,
        )
    )
    if volume is None:
        raise CurriculumError("教材册不存在", 404)
    return volume


def _get_node(db: Session, user: User, node_id: str) -> TextbookNode:
    node = db.scalar(
        select(TextbookNode).where(
            TextbookNode.id == node_id,
            TextbookNode.owner_id == user.id,
        )
    )
    if node is None:
        raise CurriculumError("教材节点不存在", 404)
    return node


def _get_standard(db: Session, user: User, standard_id: str) -> CurriculumStandardNode:
    node = db.scalar(
        select(CurriculumStandardNode).where(
            CurriculumStandardNode.id == standard_id,
            CurriculumStandardNode.owner_id == user.id,
        )
    )
    if node is None:
        raise CurriculumError("课标节点不存在", 404)
    return node


def _get_link(db: Session, user: User, link_id: str) -> ExternalResourceLink:
    link = db.scalar(
        select(ExternalResourceLink).where(
            ExternalResourceLink.id == link_id,
            ExternalResourceLink.owner_id == user.id,
        )
    )
    if link is None:
        raise CurriculumError("外部资源链接不存在", 404)
    return link


def _validate_node_type(value: Any) -> str:
    node_type = clean_text(value) or "section"
    if node_type not in NODE_TYPES:
        raise CurriculumError("节点类型只能是 unit / chapter / section / lesson")
    return node_type


def _validate_scope(value: Any) -> str:
    scope = clean_text(value) or "global"
    if scope not in LINK_SCOPES:
        raise CurriculumError("链接作用域只能是 global / volume / node")
    return scope


def _validate_standard_parent(
    db: Session,
    user: User,
    *,
    subject_name: str,
    parent_id: str | None,
    current_id: str | None = None,
) -> CurriculumStandardNode | None:
    if not parent_id:
        return None
    parent = _get_standard(db, user, parent_id)
    if parent.subject_name != subject_name:
        raise CurriculumError("课标父节点必须属于同一学科")
    if current_id and parent.id == current_id:
        raise CurriculumError("课标父节点不能是自身")
    if current_id:
        cursor: CurriculumStandardNode | None = parent
        seen: set[str] = set()
        while cursor is not None and cursor.id not in seen:
            if cursor.id == current_id:
                raise CurriculumError("课标父节点不能形成循环")
            seen.add(cursor.id)
            cursor = (
                db.get(CurriculumStandardNode, cursor.parent_id)
                if cursor.parent_id
                else None
            )
    return parent


def _validate_node_parent(
    db: Session,
    user: User,
    *,
    volume_id: str,
    parent_id: str | None,
    current_id: str | None = None,
) -> TextbookNode | None:
    if not parent_id:
        return None
    parent = _get_node(db, user, parent_id)
    if parent.volume_id != volume_id:
        raise CurriculumError("父节点必须属于同一教材册")
    if current_id and parent.id == current_id:
        raise CurriculumError("父节点不能是自身")
    if current_id:
        cursor: TextbookNode | None = parent
        seen: set[str] = set()
        while cursor is not None and cursor.id not in seen:
            if cursor.id == current_id:
                raise CurriculumError("父节点不能形成循环")
            seen.add(cursor.id)
            cursor = db.get(TextbookNode, cursor.parent_id) if cursor.parent_id else None
    return parent


# ---------------------------------------------------------------------------
# 学科元数据
# ---------------------------------------------------------------------------


def get_meta(db: Session, *, user: User) -> dict[str, Any]:
    stats: dict[str, dict[str, int]] = {}
    totals = {"volume_count": 0, "node_count": 0, "standard_count": 0, "link_count": 0}
    rows_by_key = {
        "volume_count": db.execute(
            select(TextbookVolume.subject_name, func.count(TextbookVolume.id))
            .where(TextbookVolume.owner_id == user.id)
            .group_by(TextbookVolume.subject_name)
        ).all(),
        "node_count": db.execute(
            select(TextbookVolume.subject_name, func.count(TextbookNode.id))
            .join(TextbookVolume, TextbookNode.volume_id == TextbookVolume.id)
            .where(
                TextbookNode.owner_id == user.id,
                TextbookVolume.owner_id == user.id,
            )
            .group_by(TextbookVolume.subject_name)
        ).all(),
        "standard_count": db.execute(
            select(CurriculumStandardNode.subject_name, func.count(CurriculumStandardNode.id))
            .where(CurriculumStandardNode.owner_id == user.id)
            .group_by(CurriculumStandardNode.subject_name)
        ).all(),
        "link_count": db.execute(
            select(ExternalResourceLink.subject_name, func.count(ExternalResourceLink.id))
            .where(ExternalResourceLink.owner_id == user.id)
            .group_by(ExternalResourceLink.subject_name)
        ).all(),
    }
    for key, rows in rows_by_key.items():
        for subject_name, count in rows:
            name = clean_text(subject_name)
            if not name:
                continue
            bucket = stats.setdefault(
                name,
                {"volume_count": 0, "node_count": 0, "standard_count": 0, "link_count": 0},
            )
            bucket[key] = int(count)
            totals[key] += int(count)
    subjects = [
        {"subject_name": name, **counts}
        for name, counts in sorted(stats.items(), key=lambda item: item[0])
    ]
    return {
        "subjects": subjects,
        "total_volumes": totals["volume_count"],
        "total_nodes": totals["node_count"],
        "total_standards": totals["standard_count"],
        "total_links": totals["link_count"],
    }


# ---------------------------------------------------------------------------
# 教材册 CRUD
# ---------------------------------------------------------------------------


def list_volumes(
    db: Session,
    *,
    user: User,
    subject_name: str = "",
) -> list[dict[str, Any]]:
    query = select(TextbookVolume).where(TextbookVolume.owner_id == user.id)
    subject = clean_text(subject_name)
    if subject:
        query = query.where(TextbookVolume.subject_name == subject)
    volumes = db.scalars(
        query.order_by(
            TextbookVolume.subject_name,
            TextbookVolume.sort_order,
            TextbookVolume.name,
            TextbookVolume.created_at,
        )
    ).all()
    return [volume_out(item) for item in volumes]


def create_volume(db: Session, *, user: User, payload: dict[str, Any]) -> dict[str, Any]:
    subject = clean_text(payload.get("subject_name"), max_len=80)
    if not subject:
        raise CurriculumError("请填写学科名称")
    name = clean_text(payload.get("name"), max_len=160)
    if not name:
        raise CurriculumError("请填写教材册名称")
    edition = clean_text(payload.get("edition"), max_len=80)
    code = clean_text(payload.get("code"), max_len=80) or f"vol-{new_id()[:8]}"
    duplicate = db.scalar(
        select(TextbookVolume).where(
            TextbookVolume.owner_id == user.id,
            TextbookVolume.subject_name == subject,
            TextbookVolume.edition == edition,
            or_(TextbookVolume.code == code, TextbookVolume.name == name),
        )
    )
    if duplicate is not None:
        raise CurriculumError("该学科版本下已存在同名教材册或相同编码")
    volume = TextbookVolume(
        owner_id=user.id,
        subject_name=subject,
        edition=edition,
        grade_name=clean_text(payload.get("grade_name"), max_len=40),
        name=name,
        code=code,
        sort_order=int(payload.get("sort_order") or 0),
        note=clean_text(payload.get("note")),
    )
    db.add(volume)
    db.commit()
    db.refresh(volume)
    return volume_out(volume)


def update_volume(
    db: Session,
    *,
    user: User,
    volume_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    volume = _get_volume(db, user, volume_id)
    if "subject_name" in payload:
        subject = clean_text(payload.get("subject_name"), max_len=80)
        if not subject:
            raise CurriculumError("请填写学科名称")
        volume.subject_name = subject
    if "name" in payload:
        name = clean_text(payload.get("name"), max_len=160)
        if not name:
            raise CurriculumError("请填写教材册名称")
        volume.name = name
    if "edition" in payload:
        volume.edition = clean_text(payload.get("edition"), max_len=80)
    if "grade_name" in payload:
        volume.grade_name = clean_text(payload.get("grade_name"), max_len=40)
    if "code" in payload:
        code = clean_text(payload.get("code"), max_len=80)
        if code:
            volume.code = code
    if "sort_order" in payload:
        volume.sort_order = int(payload.get("sort_order") or 0)
    if "note" in payload:
        volume.note = clean_text(payload.get("note"))
    duplicate = db.scalar(
        select(TextbookVolume).where(
            TextbookVolume.owner_id == user.id,
            TextbookVolume.subject_name == volume.subject_name,
            TextbookVolume.edition == volume.edition,
            TextbookVolume.id != volume.id,
            or_(TextbookVolume.code == volume.code, TextbookVolume.name == volume.name),
        )
    )
    if duplicate is not None:
        raise CurriculumError("该学科版本下已存在同名教材册或相同编码")
    db.commit()
    db.refresh(volume)
    return volume_out(volume)


def delete_volume(db: Session, *, user: User, volume_id: str) -> None:
    volume = _get_volume(db, user, volume_id)
    node_ids = list(
        db.scalars(
            select(TextbookNode.id).where(
                TextbookNode.owner_id == user.id,
                TextbookNode.volume_id == volume.id,
            )
        ).all()
    )
    if node_ids:
        db.execute(
            delete(ExternalResourceLink).where(
                ExternalResourceLink.owner_id == user.id,
                ExternalResourceLink.node_id.in_(node_ids),
            )
        )
        db.execute(
            update(TextbookNode)
            .where(TextbookNode.volume_id == volume.id)
            .values(parent_id=None)
        )
        db.execute(
            delete(TextbookNode).where(
                TextbookNode.owner_id == user.id,
                TextbookNode.volume_id == volume.id,
            )
        )
    db.execute(
        delete(ExternalResourceLink).where(
            ExternalResourceLink.owner_id == user.id,
            ExternalResourceLink.volume_id == volume.id,
        )
    )
    db.delete(volume)
    db.commit()


# ---------------------------------------------------------------------------
# 教材节点 CRUD
# ---------------------------------------------------------------------------


def list_nodes(
    db: Session,
    *,
    user: User,
    volume_id: str,
) -> list[dict[str, Any]]:
    volume = _get_volume(db, user, volume_id)
    nodes = db.scalars(
        select(TextbookNode)
        .where(
            TextbookNode.owner_id == user.id,
            TextbookNode.volume_id == volume.id,
        )
        .order_by(
            TextbookNode.sort_order,
            TextbookNode.created_at,
            TextbookNode.title,
        )
    ).all()
    return [node_out(item) for item in nodes]


def create_node(db: Session, *, user: User, payload: dict[str, Any]) -> dict[str, Any]:
    volume = _get_volume(db, user, clean_text(payload.get("volume_id")))
    title = clean_text(payload.get("title"), max_len=160)
    if not title:
        raise CurriculumError("请填写节点标题")
    node_type = _validate_node_type(payload.get("node_type"))
    parent_id = clean_optional(payload.get("parent_id"))
    parent = _validate_node_parent(
        db,
        user,
        volume_id=volume.id,
        parent_id=parent_id,
    )
    code = clean_text(payload.get("code"), max_len=80) or f"node-{new_id()[:8]}"
    parent_condition = (
        TextbookNode.parent_id == parent.id
        if parent is not None
        else TextbookNode.parent_id.is_(None)
    )
    duplicate = db.scalar(
        select(TextbookNode).where(
            TextbookNode.owner_id == user.id,
            TextbookNode.volume_id == volume.id,
            or_(
                TextbookNode.code == code,
                and_(
                    parent_condition,
                    TextbookNode.title == title,
                    TextbookNode.node_type == node_type,
                ),
            ),
        )
    )
    if duplicate is not None:
        raise CurriculumError("该教材册下已存在相同编码或同名节点")
    node = TextbookNode(
        owner_id=user.id,
        volume_id=volume.id,
        parent_id=parent.id if parent else None,
        node_type=node_type,
        code=code,
        title=title,
        keywords=clean_text(payload.get("keywords"), max_len=300),
        standard_code=clean_text(payload.get("standard_code"), max_len=80),
        sort_order=int(payload.get("sort_order") or 0),
        note=clean_text(payload.get("note")),
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return node_out(node)


def update_node(
    db: Session,
    *,
    user: User,
    node_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    node = _get_node(db, user, node_id)
    if "title" in payload:
        title = clean_text(payload.get("title"), max_len=160)
        if not title:
            raise CurriculumError("请填写节点标题")
        node.title = title
    if "node_type" in payload:
        node.node_type = _validate_node_type(payload.get("node_type"))
    if "code" in payload:
        code = clean_text(payload.get("code"), max_len=80)
        if code:
            node.code = code
    if "keywords" in payload:
        node.keywords = clean_text(payload.get("keywords"), max_len=300)
    if "standard_code" in payload:
        node.standard_code = clean_text(payload.get("standard_code"), max_len=80)
    if "sort_order" in payload:
        node.sort_order = int(payload.get("sort_order") or 0)
    if "note" in payload:
        node.note = clean_text(payload.get("note"))
    if "parent_id" in payload:
        parent = _validate_node_parent(
            db,
            user,
            volume_id=node.volume_id,
            parent_id=clean_optional(payload.get("parent_id")),
            current_id=node.id,
        )
        node.parent_id = parent.id if parent else None
    duplicate = db.scalar(
        select(TextbookNode).where(
            TextbookNode.owner_id == user.id,
            TextbookNode.volume_id == node.volume_id,
            TextbookNode.id != node.id,
            TextbookNode.code == node.code,
        )
    )
    if duplicate is not None:
        raise CurriculumError("该教材册下已存在相同编码的节点")
    db.commit()
    db.refresh(node)
    return node_out(node)


def delete_node(db: Session, *, user: User, node_id: str) -> None:
    node = _get_node(db, user, node_id)
    all_nodes = db.scalars(
        select(TextbookNode).where(
            TextbookNode.owner_id == user.id,
            TextbookNode.volume_id == node.volume_id,
        )
    ).all()
    children_map: dict[str | None, list[TextbookNode]] = {}
    for item in all_nodes:
        children_map.setdefault(item.parent_id, []).append(item)
    target_ids: list[str] = []
    stack = [node]
    while stack:
        current = stack.pop()
        target_ids.append(current.id)
        stack.extend(children_map.get(current.id, []))
    db.execute(
        delete(ExternalResourceLink).where(
            ExternalResourceLink.owner_id == user.id,
            ExternalResourceLink.node_id.in_(target_ids),
        )
    )
    db.execute(
        update(TextbookNode)
        .where(TextbookNode.id.in_(target_ids))
        .values(parent_id=None)
    )
    db.execute(
        delete(TextbookNode).where(
            TextbookNode.owner_id == user.id,
            TextbookNode.id.in_(target_ids),
        )
    )
    db.commit()


# ---------------------------------------------------------------------------
# 课标节点 CRUD
# ---------------------------------------------------------------------------


def list_standards(
    db: Session,
    *,
    user: User,
    subject_name: str = "",
    edition: str = "",
    search: str = "",
) -> list[dict[str, Any]]:
    query = select(CurriculumStandardNode).where(
        CurriculumStandardNode.owner_id == user.id
    )
    subject = clean_text(subject_name)
    if subject:
        query = query.where(CurriculumStandardNode.subject_name == subject)
    edition_value = clean_text(edition)
    if edition_value:
        query = query.where(CurriculumStandardNode.edition == edition_value)
    items = list(
        db.scalars(
            query.order_by(
                CurriculumStandardNode.subject_name,
                CurriculumStandardNode.edition,
                CurriculumStandardNode.sort_order,
                CurriculumStandardNode.code,
                CurriculumStandardNode.title,
            )
        ).all()
    )
    needle = clean_text(search).lower()
    if needle:
        items = [
            item
            for item in items
            if needle in item.code.lower()
            or needle in item.title.lower()
            or needle in item.content.lower()
        ]
    return [standard_out(item) for item in items]


def create_standard(
    db: Session,
    *,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    subject = clean_text(payload.get("subject_name"), max_len=80)
    if not subject:
        raise CurriculumError("请填写学科名称")
    title = clean_text(payload.get("title"), max_len=160)
    if not title:
        raise CurriculumError("请填写课标条目标题")
    edition = clean_text(payload.get("edition"), max_len=80)
    code = clean_text(payload.get("code"), max_len=80) or f"std-{new_id()[:8]}"
    parent = _validate_standard_parent(
        db,
        user,
        subject_name=subject,
        parent_id=clean_optional(payload.get("parent_id")),
    )
    duplicate = db.scalar(
        select(CurriculumStandardNode).where(
            CurriculumStandardNode.owner_id == user.id,
            CurriculumStandardNode.subject_name == subject,
            CurriculumStandardNode.edition == edition,
            or_(
                CurriculumStandardNode.code == code,
                CurriculumStandardNode.title == title,
            ),
        )
    )
    if duplicate is not None:
        raise CurriculumError("该学科课标下已存在相同编码或同名条目")
    node = CurriculumStandardNode(
        owner_id=user.id,
        subject_name=subject,
        edition=edition,
        code=code,
        title=title,
        content=clean_text(payload.get("content")),
        parent_id=parent.id if parent else None,
        level=clean_text(payload.get("level"), max_len=40),
        sort_order=int(payload.get("sort_order") or 0),
        note=clean_text(payload.get("note")),
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return standard_out(node)


def update_standard(
    db: Session,
    *,
    user: User,
    standard_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    node = _get_standard(db, user, standard_id)
    if "subject_name" in payload:
        subject = clean_text(payload.get("subject_name"), max_len=80)
        if not subject:
            raise CurriculumError("请填写学科名称")
        node.subject_name = subject
    if "title" in payload:
        title = clean_text(payload.get("title"), max_len=160)
        if not title:
            raise CurriculumError("请填写课标条目标题")
        node.title = title
    if "edition" in payload:
        node.edition = clean_text(payload.get("edition"), max_len=80)
    if "code" in payload:
        code = clean_text(payload.get("code"), max_len=80)
        if code:
            node.code = code
    if "content" in payload:
        node.content = clean_text(payload.get("content"))
    if "level" in payload:
        node.level = clean_text(payload.get("level"), max_len=40)
    if "sort_order" in payload:
        node.sort_order = int(payload.get("sort_order") or 0)
    if "note" in payload:
        node.note = clean_text(payload.get("note"))
    if "parent_id" in payload:
        parent = _validate_standard_parent(
            db,
            user,
            subject_name=node.subject_name,
            parent_id=clean_optional(payload.get("parent_id")),
            current_id=node.id,
        )
        node.parent_id = parent.id if parent else None
    duplicate = db.scalar(
        select(CurriculumStandardNode).where(
            CurriculumStandardNode.owner_id == user.id,
            CurriculumStandardNode.subject_name == node.subject_name,
            CurriculumStandardNode.edition == node.edition,
            CurriculumStandardNode.id != node.id,
            or_(
                CurriculumStandardNode.code == node.code,
                CurriculumStandardNode.title == node.title,
            ),
        )
    )
    if duplicate is not None:
        raise CurriculumError("该学科课标下已存在相同编码或同名条目")
    db.commit()
    db.refresh(node)
    return standard_out(node)


def delete_standard(db: Session, *, user: User, standard_id: str) -> None:
    node = _get_standard(db, user, standard_id)
    db.execute(
        update(CurriculumStandardNode)
        .where(
            CurriculumStandardNode.owner_id == user.id,
            CurriculumStandardNode.parent_id == node.id,
        )
        .values(parent_id=node.parent_id)
    )
    db.delete(node)
    db.commit()


# ---------------------------------------------------------------------------
# 外部资源链接 CRUD
# ---------------------------------------------------------------------------


def _resolve_link_scope(
    db: Session,
    user: User,
    *,
    scope: str,
    volume_id: str | None,
    node_id: str | None,
) -> tuple[str | None, str | None]:
    if scope == "global":
        return None, None
    if scope == "volume":
        if not volume_id:
            raise CurriculumError("册级链接必须指定教材册")
        volume = _get_volume(db, user, volume_id)
        return volume.id, None
    if not node_id:
        raise CurriculumError("节点级链接必须指定教材节点")
    node = _get_node(db, user, node_id)
    if volume_id and volume_id != node.volume_id:
        raise CurriculumError("所选教材节点不属于该教材册")
    return node.volume_id, node.id


def list_links(
    db: Session,
    *,
    user: User,
    subject_name: str = "",
    volume_id: str = "",
    node_id: str = "",
    scope: str = "",
    enabled: bool | None = None,
) -> list[dict[str, Any]]:
    query = select(ExternalResourceLink).where(ExternalResourceLink.owner_id == user.id)
    subject = clean_text(subject_name)
    if subject:
        query = query.where(ExternalResourceLink.subject_name == subject)
    volume_value = clean_text(volume_id)
    if volume_value:
        query = query.where(ExternalResourceLink.volume_id == volume_value)
    node_value = clean_text(node_id)
    if node_value:
        query = query.where(ExternalResourceLink.node_id == node_value)
    scope_value = clean_text(scope)
    if scope_value:
        query = query.where(ExternalResourceLink.scope == scope_value)
    if enabled is not None:
        query = query.where(ExternalResourceLink.enabled.is_(enabled))
    links = db.scalars(
        query.order_by(
            ExternalResourceLink.sort_order,
            ExternalResourceLink.created_at,
            ExternalResourceLink.title,
        )
    ).all()
    return [link_out(item) for item in links]


def create_link(db: Session, *, user: User, payload: dict[str, Any]) -> dict[str, Any]:
    subject = clean_text(payload.get("subject_name"), max_len=80)
    if not subject:
        raise CurriculumError("请填写学科名称")
    title = clean_text(payload.get("title"), max_len=160)
    if not title:
        raise CurriculumError("请填写链接标题")
    url = validate_url(payload.get("url"))
    scope = _validate_scope(payload.get("scope"))
    volume_id, node_id = _resolve_link_scope(
        db,
        user,
        scope=scope,
        volume_id=clean_optional(payload.get("volume_id")),
        node_id=clean_optional(payload.get("node_id")),
    )
    provider = clean_text(payload.get("provider"), max_len=32) or "custom"
    link = ExternalResourceLink(
        owner_id=user.id,
        subject_name=subject,
        provider=provider,
        title=title,
        url=url,
        scope=scope,
        volume_id=volume_id,
        node_id=node_id,
        keywords=clean_text(payload.get("keywords"), max_len=300),
        offline_hint=clean_text(payload.get("offline_hint"), max_len=300),
        enabled=bool(payload.get("enabled", True)),
        sort_order=int(payload.get("sort_order") or 0),
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link_out(link)


def update_link(
    db: Session,
    *,
    user: User,
    link_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    link = _get_link(db, user, link_id)
    if "subject_name" in payload:
        subject = clean_text(payload.get("subject_name"), max_len=80)
        if not subject:
            raise CurriculumError("请填写学科名称")
        link.subject_name = subject
    if "provider" in payload:
        link.provider = clean_text(payload.get("provider"), max_len=32) or "custom"
    if "title" in payload:
        title = clean_text(payload.get("title"), max_len=160)
        if not title:
            raise CurriculumError("请填写链接标题")
        link.title = title
    if "url" in payload:
        link.url = validate_url(payload.get("url"))
    scope = _validate_scope(payload["scope"]) if "scope" in payload else link.scope
    volume_id = (
        clean_optional(payload.get("volume_id")) if "volume_id" in payload else link.volume_id
    )
    node_id = clean_optional(payload.get("node_id")) if "node_id" in payload else link.node_id
    link.scope = scope
    link.volume_id, link.node_id = _resolve_link_scope(
        db,
        user,
        scope=scope,
        volume_id=volume_id,
        node_id=node_id,
    )
    if "keywords" in payload:
        link.keywords = clean_text(payload.get("keywords"), max_len=300)
    if "offline_hint" in payload:
        link.offline_hint = clean_text(payload.get("offline_hint"), max_len=300)
    if "enabled" in payload:
        link.enabled = bool(payload.get("enabled"))
    if "sort_order" in payload:
        link.sort_order = int(payload.get("sort_order") or 0)
    db.commit()
    db.refresh(link)
    return link_out(link)


def delete_link(db: Session, *, user: User, link_id: str) -> None:
    link = _get_link(db, user, link_id)
    db.delete(link)
    db.commit()


# ---------------------------------------------------------------------------
# 课时作战室
# ---------------------------------------------------------------------------


def _keyword_tokens(node: TextbookNode | None) -> list[str]:
    if node is None:
        return []
    raw = f"{node.title},{node.keywords}"
    tokens: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[,，、;；/\s]+", raw):
        token = part.strip()
        if len(token) < 2:
            continue
        lower = token.lower()
        if lower not in seen:
            seen.add(lower)
            tokens.append(token)
    title = clean_text(node.title)
    if title and title.lower() not in seen:
        tokens.insert(0, title)
    return tokens


def _matches_tokens(text: str, tokens: list[str]) -> bool:
    if not tokens:
        return False
    haystack = text.lower()
    return any(token.lower() in haystack for token in tokens)


def _resource_tags(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item) for item in data if str(item).strip()]


def get_lesson_room(
    db: Session,
    *,
    user: User,
    subject_name: str,
    volume_id: str | None = None,
    node_id: str | None = None,
) -> dict[str, Any]:
    subject = clean_text(subject_name, max_len=80)
    if not subject:
        raise CurriculumError("请先选择学科")
    volume: TextbookVolume | None = None
    node: TextbookNode | None = None
    if node_id:
        node = _get_node(db, user, node_id)
        volume = _get_volume(db, user, node.volume_id)
    elif volume_id:
        volume = _get_volume(db, user, volume_id)
    if volume is not None and volume.subject_name != subject:
        raise CurriculumError("所选教材册不属于该学科")

   # 节点路径
    path: list[dict[str, Any]] = []
    if node is not None and volume is not None:
        volume_nodes = {
            item.id: item
            for item in db.scalars(
                select(TextbookNode).where(
                    TextbookNode.owner_id == user.id,
                    TextbookNode.volume_id == volume.id,
                )
            ).all()
        }
        chain: list[TextbookNode] = []
        cursor: TextbookNode | None = node
        seen: set[str] = set()
        while cursor is not None and cursor.id not in seen:
            seen.add(cursor.id)
            chain.append(cursor)
            cursor = volume_nodes.get(cursor.parent_id) if cursor.parent_id else None
        chain.reverse()
        path = [
            {
                "id": item.id,
                "title": item.title,
                "node_type": item.node_type,
                "code": item.code,
            }
            for item in chain
        ]

    tokens = _keyword_tokens(node)

    # 课标
    all_standards = list(
        db.scalars(
            select(CurriculumStandardNode)
            .where(
                CurriculumStandardNode.owner_id == user.id,
                CurriculumStandardNode.subject_name == subject,
            )
            .order_by(
                CurriculumStandardNode.edition,
                CurriculumStandardNode.sort_order,
                CurriculumStandardNode.code,
            )
        ).all()
    )
    matched_standards: list[CurriculumStandardNode] = []
    if node is not None and node.standard_code:
        code_needle = node.standard_code.strip().lower()
        matched_standards = [
            item for item in all_standards if item.code.strip().lower() == code_needle
        ]
    if not matched_standards and tokens:
        matched_standards = [
            item
            for item in all_standards
            if _matches_tokens(f"{item.title} {item.content} {item.note}", tokens)
        ]
    matched_standards = matched_standards[:10]

    # 外部资源链接
    all_links = list(
        db.scalars(
            select(ExternalResourceLink).where(
                ExternalResourceLink.owner_id == user.id,
                ExternalResourceLink.subject_name == subject,
                ExternalResourceLink.enabled.is_(True),
            )
        ).all()
    )
    scope_rank = {"node": 0, "volume": 1, "global": 2}
    matched_links = []
    for link in all_links:
        if link.scope == "node":
            if node is None or link.node_id != node.id:
                continue
        elif link.scope == "volume":
            if volume is None or link.volume_id != volume.id:
                continue
        matched_links.append(link)
    matched_links.sort(
        key=lambda item: (
            scope_rank.get(item.scope, 3),
            item.sort_order,
            item.title,
        )
    )

    # 本地教学资源
    subject_resources = list(
        db.scalars(
            select(TeachingResource)
            .where(
                TeachingResource.owner_id == user.id,
                TeachingResource.subject_name == subject,
            )
            .order_by(
                TeachingResource.favorite.desc(),
                TeachingResource.updated_at.desc(),
            )
        ).all()
    )
    if tokens:
        matched_resources = [
            item
            for item in subject_resources
            if _matches_tokens(
                " ".join(
                    [
                        item.title,
                        item.description,
                        item.tags_json,
                        item.content,
                        item.grade_name,
                    ]
                ),
                tokens,
            )
        ]
    else:
        matched_resources = subject_resources
    matched_resource_count = len(matched_resources)
    matched_resources = matched_resources[:12]

    # 教案
    subject_plans = list(
        db.scalars(
            select(LessonPlan)
            .where(
                LessonPlan.owner_id == user.id,
                LessonPlan.subject_name == subject,
            )
            .order_by(
                LessonPlan.lesson_date.is_(None),
                LessonPlan.lesson_date.desc(),
                LessonPlan.updated_at.desc(),
            )
        ).all()
    )
    if tokens:
        matched_plans = [
            item
            for item in subject_plans
            if _matches_tokens(
                " ".join([item.title, item.key_points, item.objectives]),
                tokens,
            )
        ]
    else:
        matched_plans = subject_plans
    matched_plan_count = len(matched_plans)
    matched_plans = matched_plans[:8]

    assignment_count = int(
        db.scalar(
            select(func.count(Assignment.id)).where(
                Assignment.owner_id == user.id,
                Assignment.subject_name == subject,
            )
        )
        or 0
    )
    exam_count = int(
        db.scalar(
            select(func.count(Exam.id)).where(
                Exam.owner_id == user.id,
                Exam.subject_name == subject,
            )
        )
        or 0
    )

    return {
        "subject_name": subject,
        "volume": volume_out(volume) if volume is not None else None,
        "node": node_out(node) if node is not None else None,
        "path": path,
        "standards": [standard_out(item) for item in matched_standards],
        "standard_count": len(all_standards),
        "links": [link_out(item) for item in matched_links],
        "resources": [
            {
                "id": item.id,
                "title": item.title,
                "resource_type": item.resource_type,
                "description": item.description,
                "tags": _resource_tags(item.tags_json),
                "external_url": item.external_url,
                "favorite": item.favorite,
                "use_count": item.use_count,
                "updated_at": item.updated_at,
            }
            for item in matched_resources
        ],
        "resource_count": matched_resource_count,
        "subject_resource_count": len(subject_resources),
        "lesson_plans": [
            {
                "id": item.id,
                "title": item.title,
                "status": item.status,
                "lesson_date": item.lesson_date,
                "updated_at": item.updated_at,
            }
            for item in matched_plans
        ],
        "lesson_plan_count": matched_plan_count,
        "subject_lesson_plan_count": len(subject_plans),
        "assignment_count": assignment_count,
        "exam_count": exam_count,
        "search_keywords": tokens[:10],
    }


def import_sample() -> dict[str, Any]:
    """返回导入 JSON 的结构示例（不含受版权保护的第三方内容）。"""
    return {
        "subject_name": "物理",
        "edition": "人教版",
        "volumes": [
            {
                "code": "phy-b1",
                "name": "必修第一册",
                "grade_name": "高一",
                "sort_order": 1,
                "note": "示例：自行替换为你的教材目录",
                "nodes": [
                    {
                        "code": "1.1",
                        "title": "质点 参考系",
                        "node_type": "section",
                        "keywords": "质点,参考系",
                        "standard_code": "STD-1.1",
                        "sort_order": 1,
                        "children": [],
                    }
                ],
            }
        ],
        "standards": [
            {
                "code": "STD-1.1",
                "title": "课标条目标题",
                "content": "课标要求原文或摘要",
                "level": "必修",
                "parent_code": None,
                "sort_order": 1,
            }
        ],
        "links": [
            {
                "provider": "smartedu",
                "title": "国家中小学智慧教育平台",
                "url": "https://basic.smartedu.cn/",
                "scope": "global",
                "keywords": "电子教材,课程资源",
                "offline_hint": "离线时请在浏览器直接访问平台首页检索",
                "sort_order": 1,
            },
            {
                "provider": "custom",
                "title": "本课配套演示链接",
                "url": "https://example.com/demo",
                "scope": "node",
                "volume_code": "phy-b1",
                "node_code": "1.1",
                "keywords": "演示",
                "offline_hint": "离线时请使用本地资源",
                "sort_order": 2,
            },
        ],
    }
