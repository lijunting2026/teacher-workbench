"""S7 申报材料包服务：项目、板块、标准、材料、缺口、快照与导出。"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.ids import new_id
from app.core.time import local_now, utc_to_local, utcnow
from app.models import (
    ApplicationCriterion,
    ApplicationGap,
    ApplicationMaterial,
    ApplicationProject,
    ApplicationSection,
    ApplicationSnapshot,
    User,
)
from app.services import application_export
from app.services.errors import ApplicationError

PROJECT_TYPES = {
    "title": "职称申报",
    "honor": "评优评先",
    "recommend": "推荐评选",
    "custom": "自定义",
}
PROJECT_STATUSES = {
    "draft": "草稿",
    "ready": "已就绪",
    "archived": "已归档",
}
SECTION_TYPES = {
    "cover": "封面",
    "toc": "目录",
    "checklist": "材料清单",
    "profile": "个人简介",
    "summary": "工作总结",
    "appendix": "附件页",
    "custom": "自定义板块",
}
MATERIAL_TYPES = {
    "certificate": "证书",
    "honor": "荣誉",
    "training": "培训",
    "lesson": "教案/课件",
    "paper": "论文/课题",
    "award": "获奖",
    "other": "其他",
}
GAP_TYPES = {
    "missing": "缺少材料",
    "unclear": "标准不明确",
    "expired": "已过期",
    "low_evidence": "佐证偏弱",
    "date_unverified": "日期未核验",
}
GAP_SEVERITIES = {
    "blocking": "阻断",
    "warning": "提醒",
    "info": "提示",
}
GAP_STATUSES = {
    "open": "待处理",
    "resolved": "已补齐",
    "ignored": "已忽略",
}
GAP_SOURCES = {
    "auto": "自动生成",
    "manual": "手动添加",
}
SNAPSHOT_TRIGGERS = {
    "manual": "手动快照",
    "export": "导出快照",
}
DEFAULT_SECTIONS: list[tuple[str, str]] = [
    ("cover", "封面"),
    ("toc", "目录"),
    ("checklist", "材料清单"),
    ("profile", "个人简介"),
    ("summary", "工作总结"),
    ("appendix", "附件页"),
]


def _clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip() if value is not None else ""
    return text[:max_len] if max_len is not None else text


def _clean_optional(value: Any, *, max_len: int | None = None) -> str | None:
    text = _clean_text(value, max_len=max_len)
    return text or None


def _local_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return None


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# 查询与序列化
# ---------------------------------------------------------------------------


def _project_or_404(db: Session, user: User, project_id: str) -> ApplicationProject:
    project = db.scalar(
        select(ApplicationProject).where(
            ApplicationProject.id == project_id,
            ApplicationProject.owner_id == user.id,
        )
    )
    if project is None:
        raise ApplicationError("申报项目不存在", 404)
    return project


def _sections(db: Session, project_id: str) -> list[ApplicationSection]:
    return list(
        db.scalars(
            select(ApplicationSection)
            .where(ApplicationSection.project_id == project_id)
            .order_by(ApplicationSection.sort_order, ApplicationSection.created_at)
        ).all()
    )


def _criteria(db: Session, project_id: str) -> list[ApplicationCriterion]:
    return list(
        db.scalars(
            select(ApplicationCriterion)
            .where(ApplicationCriterion.project_id == project_id)
            .order_by(ApplicationCriterion.sort_order, ApplicationCriterion.created_at)
        ).all()
    )


def _materials(db: Session, project_id: str) -> list[ApplicationMaterial]:
    return list(
        db.scalars(
            select(ApplicationMaterial)
            .where(ApplicationMaterial.project_id == project_id)
            .order_by(ApplicationMaterial.sort_order, ApplicationMaterial.created_at)
        ).all()
    )


def _gaps(db: Session, project_id: str) -> list[ApplicationGap]:
    return list(
        db.scalars(
            select(ApplicationGap)
            .where(ApplicationGap.project_id == project_id)
            .order_by(ApplicationGap.sort_order, ApplicationGap.created_at)
        ).all()
    )


def _snapshots(db: Session, project_id: str) -> list[ApplicationSnapshot]:
    return list(
        db.scalars(
            select(ApplicationSnapshot)
            .where(ApplicationSnapshot.project_id == project_id)
            .order_by(ApplicationSnapshot.version.desc())
        ).all()
    )


def _snapshot_count(db: Session, project_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(ApplicationSnapshot.id)).where(
                ApplicationSnapshot.project_id == project_id
            )
        )
        or 0
    )


def _compute_metrics(
    criteria: list[ApplicationCriterion],
    materials: list[ApplicationMaterial],
    gaps: list[ApplicationGap],
    sections: list[ApplicationSection],
) -> dict[str, Any]:
    criteria_count = len(criteria)
    included_materials = [item for item in materials if item.included]
    included_by_criterion: dict[str, int] = {}
    for material in included_materials:
        if material.criterion_id:
            included_by_criterion[material.criterion_id] = (
                included_by_criterion.get(material.criterion_id, 0) + 1
            )
    covered_count = sum(
        1 for criterion in criteria if included_by_criterion.get(criterion.id, 0) > 0
    )
    completeness: int | None = None
    if criteria_count:
        completeness = round(covered_count / criteria_count * 100)
    open_gaps = [gap for gap in gaps if gap.status == "open"]
    blocking_gaps = [gap for gap in open_gaps if gap.severity == "blocking"]
    editable_sections = [
        section
        for section in sections
        if section.section_type in {"profile", "summary", "custom"} and section.enabled
    ]
    filled_sections = [section for section in editable_sections if section.content.strip()]

    if criteria_count == 0:
        message = "尚未录入评审标准；完整度仅为辅助参考，暂不计算；不自动判定申报资格。"
    elif covered_count == criteria_count:
        message = (
            f"完整度仅作辅助参考：{covered_count}/{criteria_count} 条标准已关联纳入材料，"
            "仍需教师核对材料真实性与要求口径。"
        )
    else:
        message = (
            f"完整度仅作辅助参考：{covered_count}/{criteria_count} 条标准已关联纳入材料；"
            "不自动判定申报资格。"
        )
    return {
        "criteria_count": criteria_count,
        "covered_criteria_count": covered_count,
        "completeness_percent": completeness,
        "material_count": len(materials),
        "included_material_count": len(included_materials),
        "section_count": len(sections),
        "section_filled_count": len(filled_sections),
        "open_gap_count": len(open_gaps),
        "blocking_open_gap_count": len(blocking_gaps),
        "message": message,
    }


def _section_out(
    section: ApplicationSection,
    material_counts: dict[str, int],
) -> dict[str, Any]:
    return {
        "id": section.id,
        "project_id": section.project_id,
        "section_type": section.section_type,
        "section_type_label": SECTION_TYPES.get(section.section_type, section.section_type),
        "title": section.title,
        "content": section.content,
        "sort_order": section.sort_order,
        "enabled": section.enabled,
        "material_count": material_counts.get(section.id, 0),
        "updated_at": section.updated_at,
    }


def _criterion_out(
    criterion: ApplicationCriterion,
    materials: list[ApplicationMaterial],
) -> dict[str, Any]:
    linked = [item for item in materials if item.criterion_id == criterion.id]
    included = [item for item in linked if item.included]
    return {
        "id": criterion.id,
        "project_id": criterion.project_id,
        "criterion_code": criterion.criterion_code,
        "category": criterion.category,
        "title": criterion.title,
        "requirement_text": criterion.requirement_text,
        "hard_requirement": criterion.hard_requirement,
        "source_title": criterion.source_title,
        "source_locator": criterion.source_locator,
        "sort_order": criterion.sort_order,
        "material_count": len(linked),
        "included_material_count": len(included),
        "covered": bool(included),
        "updated_at": criterion.updated_at,
    }


def _material_out(
    material: ApplicationMaterial,
    criterion_titles: dict[str, str],
    section_titles: dict[str, str],
) -> dict[str, Any]:
    return {
        "id": material.id,
        "project_id": material.project_id,
        "criterion_id": material.criterion_id,
        "criterion_title": criterion_titles.get(material.criterion_id or "", ""),
        "section_id": material.section_id,
        "section_title": section_titles.get(material.section_id or "", ""),
        "title": material.title,
        "material_type": material.material_type,
        "material_type_label": MATERIAL_TYPES.get(material.material_type, material.material_type),
        "description": material.description,
        "evidence_date": material.evidence_date,
        "source_note": material.source_note,
        "included": material.included,
        "sort_order": material.sort_order,
        "updated_at": material.updated_at,
    }


def _gap_out(gap: ApplicationGap, criterion_titles: dict[str, str]) -> dict[str, Any]:
    return {
        "id": gap.id,
        "project_id": gap.project_id,
        "criterion_id": gap.criterion_id,
        "criterion_title": criterion_titles.get(gap.criterion_id or "", ""),
        "gap_type": gap.gap_type,
        "gap_type_label": GAP_TYPES.get(gap.gap_type, gap.gap_type),
        "source": gap.source,
        "source_label": GAP_SOURCES.get(gap.source, gap.source),
        "severity": gap.severity,
        "severity_label": GAP_SEVERITIES.get(gap.severity, gap.severity),
        "title": gap.title,
        "detail": gap.detail,
        "suggested_action": gap.suggested_action,
        "due_date": gap.due_date,
        "status": gap.status,
        "status_label": GAP_STATUSES.get(gap.status, gap.status),
        "resolved_at": gap.resolved_at,
        "sort_order": gap.sort_order,
        "created_at": gap.created_at,
        "updated_at": gap.updated_at,
    }


def _snapshot_out(snapshot: ApplicationSnapshot) -> dict[str, Any]:
    try:
        payload = json.loads(snapshot.data_json or "{}")
    except (TypeError, ValueError):
        payload = {}
    metrics = payload.get("metrics") or {}
    return {
        "id": snapshot.id,
        "project_id": snapshot.project_id,
        "version": snapshot.version,
        "label": snapshot.label,
        "trigger": snapshot.trigger,
        "trigger_label": SNAPSHOT_TRIGGERS.get(snapshot.trigger, snapshot.trigger),
        "criteria_count": int(metrics.get("criteria_count", 0)),
        "material_count": int(metrics.get("material_count", 0)),
        "gap_count": int(metrics.get("open_gap_count", 0)),
        "completeness_percent": metrics.get("completeness_percent"),
        "created_at": snapshot.created_at,
    }


def _project_out(
    db: Session,
    project: ApplicationProject,
    *,
    metrics: dict[str, Any],
    snapshot_count: int | None = None,
) -> dict[str, Any]:
    days_to_cutoff: int | None = None
    if project.cutoff_date is not None:
        days_to_cutoff = (project.cutoff_date - local_now().date()).days
    return {
        "id": project.id,
        "project_type": project.project_type,
        "project_type_label": PROJECT_TYPES.get(project.project_type, project.project_type),
        "name": project.name,
        "cutoff_date": project.cutoff_date,
        "days_to_cutoff": days_to_cutoff,
        "status": project.status,
        "status_label": PROJECT_STATUSES.get(project.status, project.status),
        "applicant_name": project.applicant_name,
        "notes": project.notes,
        "completeness_percent": metrics.get("completeness_percent"),
        "criteria_count": metrics.get("criteria_count", 0),
        "material_count": metrics.get("material_count", 0),
        "open_gap_count": metrics.get("open_gap_count", 0),
        "snapshot_count": snapshot_count
        if snapshot_count is not None
        else _snapshot_count(db, project.id),
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


def _project_detail(db: Session, project: ApplicationProject) -> dict[str, Any]:
    sections = _sections(db, project.id)
    criteria = _criteria(db, project.id)
    materials = _materials(db, project.id)
    gaps = _gaps(db, project.id)
    snapshots = _snapshots(db, project.id)
    metrics = _compute_metrics(criteria, materials, gaps, sections)

    section_titles = {section.id: section.title for section in sections}
    criterion_titles = {criterion.id: criterion.title for criterion in criteria}
    material_counts: dict[str, int] = {}
    for material in materials:
        if material.section_id:
            material_counts[material.section_id] = material_counts.get(material.section_id, 0) + 1

    data = _project_out(
        db,
        project,
        metrics=metrics,
        snapshot_count=len(snapshots),
    )
    data.update(
        {
            "sections": [_section_out(section, material_counts) for section in sections],
            "criteria": [_criterion_out(criterion, materials) for criterion in criteria],
            "materials": [
                _material_out(material, criterion_titles, section_titles)
                for material in materials
            ],
            "gaps": [_gap_out(gap, criterion_titles) for gap in gaps],
            "snapshots": [_snapshot_out(snapshot) for snapshot in snapshots],
            "metrics": metrics,
            "generated_at": utcnow(),
        }
    )
    return data


# ---------------------------------------------------------------------------
# 缺口同步
# ---------------------------------------------------------------------------


def _sync_auto_gaps(db: Session, project: ApplicationProject) -> None:
    criteria = _criteria(db, project.id)
    materials = _materials(db, project.id)
    gaps = _gaps(db, project.id)

    existing: dict[tuple[str | None, str], ApplicationGap] = {}
    for gap in gaps:
        if gap.source != "auto":
            continue
        key = (gap.criterion_id, gap.gap_type)
        if key in existing:
            db.delete(gap)
        else:
            existing[key] = gap

    criterion_ids = {criterion.id for criterion in criteria}
    for key in list(existing):
        if key[0] not in criterion_ids:
            db.delete(existing.pop(key))

    desired: dict[tuple[str, str], dict[str, Any]] = {}
    for criterion in criteria:
        linked = [
            material
            for material in materials
            if material.criterion_id == criterion.id and material.included
        ]
        if not linked:
            desired[(criterion.id, "missing")] = {
                "severity": "blocking" if criterion.hard_requirement else "warning",
                "title": f"缺少佐证：{criterion.title}",
                "detail": f"评审标准「{criterion.title}」尚未关联已纳入的材料。",
                "suggested_action": "补充对应证书、证明或过程材料，并关联到本条标准。",
                "sort_order": criterion.sort_order,
            }
        elif all(material.evidence_date is None for material in linked):
            desired[(criterion.id, "date_unverified")] = {
                "severity": "info",
                "title": f"日期待核验：{criterion.title}",
                "detail": f"评审标准「{criterion.title}」已关联材料，但相关材料均未填写日期。",
                "suggested_action": "为相关材料补充落款日期，便于核对时间口径。",
                "sort_order": criterion.sort_order,
            }

    now = utcnow()
    for key, info in desired.items():
        gap = existing.get(key)
        if gap is None:
            db.add(
                ApplicationGap(
                    project_id=project.id,
                    owner_id=project.owner_id,
                    criterion_id=key[0],
                    gap_type=key[1],
                    source="auto",
                    severity=info["severity"],
                    title=info["title"],
                    detail=info["detail"],
                    suggested_action=info["suggested_action"],
                    status="open",
                    sort_order=info["sort_order"],
                )
            )
            continue
        gap.severity = info["severity"]
        gap.title = info["title"]
        gap.detail = info["detail"]
        gap.suggested_action = info["suggested_action"]
        gap.sort_order = info["sort_order"]
        if gap.status == "resolved":
            gap.status = "open"
            gap.resolved_at = None
        gap.updated_at = now

    for key, gap in existing.items():
        if key not in desired and gap.status == "open":
            gap.status = "resolved"
            gap.resolved_at = now
            gap.updated_at = now


# ---------------------------------------------------------------------------
# 项目
# ---------------------------------------------------------------------------


def build_overview(db: Session, *, user: User) -> dict[str, Any]:
    projects = list(
        db.scalars(
            select(ApplicationProject)
            .where(ApplicationProject.owner_id == user.id)
            .order_by(ApplicationProject.updated_at.desc())
        ).all()
    )
    summaries: list[dict[str, Any]] = []
    active_count = 0
    archived_count = 0
    open_gap_count = 0
    blocking_gap_count = 0
    material_count = 0
    current: dict[str, Any] | None = None
    for project in projects:
        sections = _sections(db, project.id)
        criteria = _criteria(db, project.id)
        materials = _materials(db, project.id)
        gaps = _gaps(db, project.id)
        metrics = _compute_metrics(criteria, materials, gaps, sections)
        item = _project_out(db, project, metrics=metrics)
        summaries.append(item)
        if project.status == "archived":
            archived_count += 1
            continue
        active_count += 1
        open_gap_count += metrics["open_gap_count"]
        blocking_gap_count += metrics["blocking_open_gap_count"]
        material_count += metrics["material_count"]
        if current is None:
            current = item
    return {
        "project_count": len(projects),
        "active_project_count": active_count,
        "archived_project_count": archived_count,
        "open_gap_count": open_gap_count,
        "blocking_gap_count": blocking_gap_count,
        "material_count": material_count,
        "current_project": current,
        "projects": summaries,
    }


def list_projects(db: Session, *, user: User) -> list[dict[str, Any]]:
    return build_overview(db, user=user)["projects"]


def create_project(db: Session, *, user: User, payload: dict[str, Any]) -> dict[str, Any]:
    name = _clean_text(payload.get("name"), max_len=160)
    if not name:
        raise ApplicationError("项目名称不能为空", 400)
    project_type = _clean_text(payload.get("project_type") or "title", max_len=20)
    if project_type not in PROJECT_TYPES:
        raise ApplicationError("申报类型不正确", 400)
    project = ApplicationProject(
        owner_id=user.id,
        project_type=project_type,
        name=name,
        cutoff_date=_local_date(payload.get("cutoff_date")),
        status="draft",
        applicant_name=_clean_text(payload.get("applicant_name"), max_len=80),
        notes=_clean_text(payload.get("notes")),
    )
    db.add(project)
    db.flush()
    for index, (section_type, title) in enumerate(DEFAULT_SECTIONS):
        db.add(
            ApplicationSection(
                project_id=project.id,
                owner_id=user.id,
                section_type=section_type,
                title=title,
                content="",
                sort_order=index,
                enabled=True,
            )
        )
    db.commit()
    db.refresh(project)
    return _project_detail(db, project)


def get_project_detail(db: Session, *, user: User, project_id: str) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    return _project_detail(db, project)


def update_project(
    db: Session,
    *,
    user: User,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    if "name" in payload and payload["name"] is not None:
        name = _clean_text(payload["name"], max_len=160)
        if not name:
            raise ApplicationError("项目名称不能为空", 400)
        project.name = name
    if "project_type" in payload and payload["project_type"] is not None:
        if payload["project_type"] not in PROJECT_TYPES:
            raise ApplicationError("申报类型不正确", 400)
        project.project_type = payload["project_type"]
    if "cutoff_date" in payload:
        project.cutoff_date = _local_date(payload["cutoff_date"])
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in PROJECT_STATUSES:
            raise ApplicationError("项目状态不正确", 400)
        project.status = payload["status"]
    if "applicant_name" in payload:
        project.applicant_name = _clean_text(payload["applicant_name"], max_len=80)
    if "notes" in payload:
        project.notes = _clean_text(payload["notes"])
    project.updated_at = utcnow()
    db.commit()
    db.refresh(project)
    return _project_detail(db, project)


def delete_project(db: Session, *, user: User, project_id: str) -> dict[str, bool]:
    project = _project_or_404(db, user, project_id)
    for model in (
        ApplicationSnapshot,
        ApplicationGap,
        ApplicationMaterial,
        ApplicationCriterion,
        ApplicationSection,
    ):
        rows = list(
            db.scalars(select(model).where(model.project_id == project.id)).all()
        )
        for row in rows:
            db.delete(row)
    db.delete(project)
    db.commit()
    return {"ok": True}


def duplicate_project(db: Session, *, user: User, project_id: str) -> dict[str, Any]:
    source = _project_or_404(db, user, project_id)
    base_name = f"{source.name}（副本）"
    copy_name = base_name[:160]
    existing_names = set(
        db.scalars(
            select(ApplicationProject.name).where(ApplicationProject.owner_id == user.id)
        ).all()
    )
    suffix = 2
    while copy_name in existing_names:
        tail = f"（副本{suffix}）"
        copy_name = f"{source.name[: 160 - len(tail)]}{tail}"
        suffix += 1

    copy = ApplicationProject(
        owner_id=user.id,
        project_type=source.project_type,
        name=copy_name,
        cutoff_date=source.cutoff_date,
        status="draft",
        applicant_name=source.applicant_name,
        notes=source.notes,
    )
    db.add(copy)
    db.flush()

    section_map: dict[str, str] = {}
    for section in _sections(db, source.id):
        copied = ApplicationSection(
            project_id=copy.id,
            owner_id=user.id,
            section_type=section.section_type,
            title=section.title,
            content=section.content,
            sort_order=section.sort_order,
            enabled=section.enabled,
        )
        db.add(copied)
        db.flush()
        section_map[section.id] = copied.id

    criterion_map: dict[str, str] = {}
    for criterion in _criteria(db, source.id):
        copied = ApplicationCriterion(
            project_id=copy.id,
            owner_id=user.id,
            criterion_code=criterion.criterion_code,
            category=criterion.category,
            title=criterion.title,
            requirement_text=criterion.requirement_text,
            hard_requirement=criterion.hard_requirement,
            source_title=criterion.source_title,
            source_locator=criterion.source_locator,
            sort_order=criterion.sort_order,
        )
        db.add(copied)
        db.flush()
        criterion_map[criterion.id] = copied.id

    for material in _materials(db, source.id):
        db.add(
            ApplicationMaterial(
                project_id=copy.id,
                owner_id=user.id,
                criterion_id=criterion_map.get(material.criterion_id or ""),
                section_id=section_map.get(material.section_id or ""),
                title=material.title,
                material_type=material.material_type,
                description=material.description,
                evidence_date=material.evidence_date,
                source_note=material.source_note,
                included=material.included,
                sort_order=material.sort_order,
            )
        )
    db.flush()
    _sync_auto_gaps(db, copy)
    copy.updated_at = utcnow()
    db.commit()
    db.refresh(copy)
    return _project_detail(db, copy)


# ---------------------------------------------------------------------------
# 板块
# ---------------------------------------------------------------------------


def _section_or_404(db: Session, user: User, section_id: str) -> ApplicationSection:
    section = db.scalar(
        select(ApplicationSection).where(
            ApplicationSection.id == section_id,
            ApplicationSection.owner_id == user.id,
        )
    )
    if section is None:
        raise ApplicationError("材料包板块不存在", 404)
    return section


def create_section(
    db: Session,
    *,
    user: User,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    title = _clean_text(payload.get("title"), max_len=80)
    if not title:
        raise ApplicationError("板块标题不能为空", 400)
    section_type = _clean_text(payload.get("section_type") or "custom", max_len=20)
    if section_type not in SECTION_TYPES:
        raise ApplicationError("板块类型不正确", 400)
    sections = _sections(db, project.id)
    sort_order = payload.get("sort_order")
    if sort_order is None:
        sort_order = max((item.sort_order for item in sections), default=-1) + 1
    section = ApplicationSection(
        project_id=project.id,
        owner_id=user.id,
        section_type=section_type,
        title=title,
        content=_clean_text(payload.get("content")),
        sort_order=int(sort_order),
        enabled=bool(payload.get("enabled", True)),
    )
    db.add(section)
    project.updated_at = utcnow()
    db.commit()
    db.refresh(section)
    return _section_out(section, {})


def update_section(
    db: Session,
    *,
    user: User,
    section_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    section = _section_or_404(db, user, section_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=80)
        if not title:
            raise ApplicationError("板块标题不能为空", 400)
        section.title = title
    if "content" in payload:
        section.content = _clean_text(payload["content"])
    if "enabled" in payload and payload["enabled"] is not None:
        section.enabled = bool(payload["enabled"])
    if "sort_order" in payload and payload["sort_order"] is not None:
        section.sort_order = int(payload["sort_order"])
    section.updated_at = utcnow()
    project = db.get(ApplicationProject, section.project_id)
    if project is not None:
        project.updated_at = utcnow()
    db.commit()
    db.refresh(section)
    materials = _materials(db, section.project_id)
    count = sum(1 for item in materials if item.section_id == section.id)
    return _section_out(section, {section.id: count})


def reorder_sections(
    db: Session,
    *,
    user: User,
    project_id: str,
    section_ids: list[str],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    sections = _sections(db, project.id)
    by_id = {section.id: section for section in sections}
    order = [sid for sid in section_ids if sid in by_id]
    remaining = [section.id for section in sections if section.id not in set(order)]
    for index, sid in enumerate(order + remaining):
        by_id[sid].sort_order = index
        by_id[sid].updated_at = utcnow()
    project.updated_at = utcnow()
    db.commit()
    return _project_detail(db, project)


def delete_section(db: Session, *, user: User, section_id: str) -> dict[str, bool]:
    section = _section_or_404(db, user, section_id)
    materials = _materials(db, section.project_id)
    for material in materials:
        if material.section_id == section.id:
            material.section_id = None
    db.delete(section)
    project = db.get(ApplicationProject, section.project_id)
    if project is not None:
        project.updated_at = utcnow()
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# 评审标准
# ---------------------------------------------------------------------------


def _criterion_or_404(db: Session, user: User, criterion_id: str) -> ApplicationCriterion:
    criterion = db.scalar(
        select(ApplicationCriterion).where(
            ApplicationCriterion.id == criterion_id,
            ApplicationCriterion.owner_id == user.id,
        )
    )
    if criterion is None:
        raise ApplicationError("评审标准不存在", 404)
    return criterion


def create_criterion(
    db: Session,
    *,
    user: User,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise ApplicationError("标准标题不能为空", 400)
    criteria = _criteria(db, project.id)
    sort_order = payload.get("sort_order")
    if sort_order is None:
        sort_order = max((item.sort_order for item in criteria), default=-1) + 1
    criterion = ApplicationCriterion(
        project_id=project.id,
        owner_id=user.id,
        criterion_code=_clean_text(payload.get("criterion_code"), max_len=40),
        category=_clean_text(payload.get("category"), max_len=60),
        title=title,
        requirement_text=_clean_text(payload.get("requirement_text")),
        hard_requirement=bool(payload.get("hard_requirement", False)),
        source_title=_clean_text(payload.get("source_title"), max_len=160),
        source_locator=_clean_text(payload.get("source_locator"), max_len=200),
        sort_order=int(sort_order),
    )
    db.add(criterion)
    project.updated_at = utcnow()
    db.flush()
    _sync_auto_gaps(db, project)
    db.commit()
    db.refresh(criterion)
    materials = _materials(db, project.id)
    return _criterion_out(criterion, materials)


def update_criterion(
    db: Session,
    *,
    user: User,
    criterion_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    criterion = _criterion_or_404(db, user, criterion_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise ApplicationError("标准标题不能为空", 400)
        criterion.title = title
    for field, max_len in (
        ("criterion_code", 40),
        ("category", 60),
        ("source_title", 160),
        ("source_locator", 200),
    ):
        if field in payload:
            setattr(criterion, field, _clean_text(payload[field], max_len=max_len))
    if "requirement_text" in payload:
        criterion.requirement_text = _clean_text(payload["requirement_text"])
    if "hard_requirement" in payload and payload["hard_requirement"] is not None:
        criterion.hard_requirement = bool(payload["hard_requirement"])
    if "sort_order" in payload and payload["sort_order"] is not None:
        criterion.sort_order = int(payload["sort_order"])
    criterion.updated_at = utcnow()
    project = db.get(ApplicationProject, criterion.project_id)
    if project is not None:
        project.updated_at = utcnow()
        db.flush()
        _sync_auto_gaps(db, project)
    db.commit()
    db.refresh(criterion)
    materials = _materials(db, criterion.project_id)
    return _criterion_out(criterion, materials)


def delete_criterion(db: Session, *, user: User, criterion_id: str) -> dict[str, bool]:
    criterion = _criterion_or_404(db, user, criterion_id)
    project_id = criterion.project_id
    materials = _materials(db, project_id)
    for material in materials:
        if material.criterion_id == criterion.id:
            material.criterion_id = None
    gaps = _gaps(db, project_id)
    for gap in gaps:
        if gap.criterion_id == criterion.id:
            if gap.source == "auto":
                db.delete(gap)
            else:
                gap.criterion_id = None
    db.delete(criterion)
    project = db.get(ApplicationProject, project_id)
    if project is not None:
        project.updated_at = utcnow()
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# 材料
# ---------------------------------------------------------------------------


def _material_or_404(db: Session, user: User, material_id: str) -> ApplicationMaterial:
    material = db.scalar(
        select(ApplicationMaterial).where(
            ApplicationMaterial.id == material_id,
            ApplicationMaterial.owner_id == user.id,
        )
    )
    if material is None:
        raise ApplicationError("材料不存在", 404)
    return material


def _validate_links(
    db: Session,
    project_id: str,
    criterion_id: str | None,
    section_id: str | None,
) -> None:
    if criterion_id:
        criterion = db.get(ApplicationCriterion, criterion_id)
        if criterion is None or criterion.project_id != project_id:
            raise ApplicationError("关联的评审标准不存在或不属于当前项目", 400)
    if section_id:
        section = db.get(ApplicationSection, section_id)
        if section is None or section.project_id != project_id:
            raise ApplicationError("关联的板块不存在或不属于当前项目", 400)


def create_material(
    db: Session,
    *,
    user: User,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise ApplicationError("材料标题不能为空", 400)
    material_type = _clean_text(payload.get("material_type") or "other", max_len=20)
    if material_type not in MATERIAL_TYPES:
        raise ApplicationError("材料类型不正确", 400)
    criterion_id = _clean_optional(payload.get("criterion_id"), max_len=36)
    section_id = _clean_optional(payload.get("section_id"), max_len=36)
    _validate_links(db, project.id, criterion_id, section_id)
    materials = _materials(db, project.id)
    sort_order = payload.get("sort_order")
    if sort_order is None:
        sort_order = max((item.sort_order for item in materials), default=-1) + 1
    material = ApplicationMaterial(
        project_id=project.id,
        owner_id=user.id,
        criterion_id=criterion_id,
        section_id=section_id,
        title=title,
        material_type=material_type,
        description=_clean_text(payload.get("description")),
        evidence_date=_local_date(payload.get("evidence_date")),
        source_note=_clean_text(payload.get("source_note"), max_len=240),
        included=bool(payload.get("included", True)),
        sort_order=int(sort_order),
    )
    db.add(material)
    project.updated_at = utcnow()
    db.flush()
    _sync_auto_gaps(db, project)
    db.commit()
    db.refresh(material)
    criteria = _criteria(db, project.id)
    sections = _sections(db, project.id)
    return _material_out(
        material,
        {item.id: item.title for item in criteria},
        {item.id: item.title for item in sections},
    )


def update_material(
    db: Session,
    *,
    user: User,
    material_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    material = _material_or_404(db, user, material_id)
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise ApplicationError("材料标题不能为空", 400)
        material.title = title
    if "material_type" in payload and payload["material_type"] is not None:
        if payload["material_type"] not in MATERIAL_TYPES:
            raise ApplicationError("材料类型不正确", 400)
        material.material_type = payload["material_type"]
    if "criterion_id" in payload:
        criterion_id = _clean_optional(payload["criterion_id"], max_len=36)
        _validate_links(db, material.project_id, criterion_id, None)
        material.criterion_id = criterion_id
    if "section_id" in payload:
        section_id = _clean_optional(payload["section_id"], max_len=36)
        _validate_links(db, material.project_id, None, section_id)
        material.section_id = section_id
    if "description" in payload:
        material.description = _clean_text(payload["description"])
    if "evidence_date" in payload:
        material.evidence_date = _local_date(payload["evidence_date"])
    if "source_note" in payload:
        material.source_note = _clean_text(payload["source_note"], max_len=240)
    if "included" in payload and payload["included"] is not None:
        material.included = bool(payload["included"])
    if "sort_order" in payload and payload["sort_order"] is not None:
        material.sort_order = int(payload["sort_order"])
    material.updated_at = utcnow()
    project = db.get(ApplicationProject, material.project_id)
    if project is not None:
        project.updated_at = utcnow()
        db.flush()
        _sync_auto_gaps(db, project)
    db.commit()
    db.refresh(material)
    criteria = _criteria(db, material.project_id)
    sections = _sections(db, material.project_id)
    return _material_out(
        material,
        {item.id: item.title for item in criteria},
        {item.id: item.title for item in sections},
    )


def delete_material(db: Session, *, user: User, material_id: str) -> dict[str, bool]:
    material = _material_or_404(db, user, material_id)
    project = db.get(ApplicationProject, material.project_id)
    db.delete(material)
    if project is not None:
        project.updated_at = utcnow()
        db.flush()
        _sync_auto_gaps(db, project)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------------------
# 缺口
# ---------------------------------------------------------------------------


def _gap_or_404(db: Session, user: User, gap_id: str) -> ApplicationGap:
    gap = db.scalar(
        select(ApplicationGap).where(
            ApplicationGap.id == gap_id,
            ApplicationGap.owner_id == user.id,
        )
    )
    if gap is None:
        raise ApplicationError("缺口条目不存在", 404)
    return gap


def create_gap(
    db: Session,
    *,
    user: User,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    title = _clean_text(payload.get("title"), max_len=160)
    if not title:
        raise ApplicationError("缺口标题不能为空", 400)
    gap_type = _clean_text(payload.get("gap_type") or "missing", max_len=20)
    if gap_type not in GAP_TYPES:
        raise ApplicationError("缺口类型不正确", 400)
    severity = _clean_text(payload.get("severity") or "warning", max_len=20)
    if severity not in GAP_SEVERITIES:
        raise ApplicationError("缺口严重程度不正确", 400)
    criterion_id = _clean_optional(payload.get("criterion_id"), max_len=36)
    if criterion_id:
        criterion = db.get(ApplicationCriterion, criterion_id)
        if criterion is None or criterion.project_id != project.id:
            raise ApplicationError("关联的评审标准不存在或不属于当前项目", 400)
    gaps = _gaps(db, project.id)
    sort_order = payload.get("sort_order")
    if sort_order is None:
        sort_order = max((item.sort_order for item in gaps), default=-1) + 1
    gap = ApplicationGap(
        project_id=project.id,
        owner_id=user.id,
        criterion_id=criterion_id,
        gap_type=gap_type,
        source="manual",
        severity=severity,
        title=title,
        detail=_clean_text(payload.get("detail")),
        suggested_action=_clean_text(payload.get("suggested_action")),
        due_date=_local_date(payload.get("due_date")),
        status="open",
        sort_order=int(sort_order),
    )
    db.add(gap)
    project.updated_at = utcnow()
    db.commit()
    db.refresh(gap)
    criteria = _criteria(db, project.id)
    return _gap_out(gap, {item.id: item.title for item in criteria})


def update_gap(
    db: Session,
    *,
    user: User,
    gap_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    gap = _gap_or_404(db, user, gap_id)
    if "severity" in payload and payload["severity"] is not None:
        if payload["severity"] not in GAP_SEVERITIES:
            raise ApplicationError("缺口严重程度不正确", 400)
        gap.severity = payload["severity"]
    if "title" in payload and payload["title"] is not None:
        title = _clean_text(payload["title"], max_len=160)
        if not title:
            raise ApplicationError("缺口标题不能为空", 400)
        gap.title = title
    if "detail" in payload:
        gap.detail = _clean_text(payload["detail"])
    if "suggested_action" in payload:
        gap.suggested_action = _clean_text(payload["suggested_action"])
    if "due_date" in payload:
        gap.due_date = _local_date(payload["due_date"])
    if "sort_order" in payload and payload["sort_order"] is not None:
        gap.sort_order = int(payload["sort_order"])
    if "status" in payload and payload["status"] is not None:
        if payload["status"] not in GAP_STATUSES:
            raise ApplicationError("缺口状态不正确", 400)
        gap.status = payload["status"]
        gap.resolved_at = utcnow() if gap.status == "resolved" else None
    gap.updated_at = utcnow()
    project = db.get(ApplicationProject, gap.project_id)
    if project is not None:
        project.updated_at = utcnow()
    db.commit()
    db.refresh(gap)
    criteria = _criteria(db, gap.project_id)
    return _gap_out(gap, {item.id: item.title for item in criteria})


def delete_gap(db: Session, *, user: User, gap_id: str) -> dict[str, bool]:
    gap = _gap_or_404(db, user, gap_id)
    project = db.get(ApplicationProject, gap.project_id)
    db.delete(gap)
    if project is not None:
        project.updated_at = utcnow()
    db.commit()
    return {"ok": True}


def refresh_gaps(db: Session, *, user: User, project_id: str) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    _sync_auto_gaps(db, project)
    project.updated_at = utcnow()
    db.commit()
    return _project_detail(db, project)


# ---------------------------------------------------------------------------
# 快照
# ---------------------------------------------------------------------------


def _snapshot_payload(project: ApplicationProject, detail: dict[str, Any]) -> dict[str, Any]:
    return {
        "project": {
            "project_type": project.project_type,
            "name": project.name,
            "cutoff_date": _iso(project.cutoff_date),
            "status": project.status,
            "applicant_name": project.applicant_name,
            "notes": project.notes,
        },
        "sections": [
            {
                "id": item["id"],
                "section_type": item["section_type"],
                "title": item["title"],
                "content": item["content"],
                "sort_order": item["sort_order"],
                "enabled": item["enabled"],
            }
            for item in detail["sections"]
        ],
        "criteria": [
            {
                "id": item["id"],
                "criterion_code": item["criterion_code"],
                "category": item["category"],
                "title": item["title"],
                "requirement_text": item["requirement_text"],
                "hard_requirement": item["hard_requirement"],
                "source_title": item["source_title"],
                "source_locator": item["source_locator"],
                "sort_order": item["sort_order"],
            }
            for item in detail["criteria"]
        ],
        "materials": [
            {
                "id": item["id"],
                "criterion_id": item["criterion_id"],
                "section_id": item["section_id"],
                "title": item["title"],
                "material_type": item["material_type"],
                "description": item["description"],
                "evidence_date": _iso(item["evidence_date"]),
                "source_note": item["source_note"],
                "included": item["included"],
                "sort_order": item["sort_order"],
            }
            for item in detail["materials"]
        ],
        "gaps": [
            {
                "id": item["id"],
                "criterion_id": item["criterion_id"],
                "gap_type": item["gap_type"],
                "source": item["source"],
                "severity": item["severity"],
                "title": item["title"],
                "detail": item["detail"],
                "suggested_action": item["suggested_action"],
                "due_date": _iso(item["due_date"]),
                "status": item["status"],
                "resolved_at": _iso(item["resolved_at"]),
                "sort_order": item["sort_order"],
            }
            for item in detail["gaps"]
        ],
        "metrics": {
            "criteria_count": detail["metrics"]["criteria_count"],
            "covered_criteria_count": detail["metrics"]["covered_criteria_count"],
            "completeness_percent": detail["metrics"]["completeness_percent"],
            "material_count": detail["metrics"]["material_count"],
            "included_material_count": detail["metrics"]["included_material_count"],
            "open_gap_count": detail["metrics"]["open_gap_count"],
        },
    }


def _serialize_payload(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _ensure_snapshot(
    db: Session,
    project: ApplicationProject,
    *,
    label: str,
    trigger: str,
) -> ApplicationSnapshot:
    detail = _project_detail(db, project)
    payload = _snapshot_payload(project, detail)
    serialized = _serialize_payload(payload)
    snapshots = _snapshots(db, project.id)
    if snapshots and snapshots[0].data_json == serialized:
        return snapshots[0]
    version = max((item.version for item in snapshots), default=0) + 1
    snapshot = ApplicationSnapshot(
        project_id=project.id,
        owner_id=project.owner_id,
        version=version,
        label=label or f"v{version}",
        trigger=trigger,
        data_json=serialized,
    )
    db.add(snapshot)
    db.flush()
    return snapshot


def list_snapshots(db: Session, *, user: User, project_id: str) -> list[dict[str, Any]]:
    project = _project_or_404(db, user, project_id)
    return [_snapshot_out(snapshot) for snapshot in _snapshots(db, project.id)]


def create_snapshot(
    db: Session,
    *,
    user: User,
    project_id: str,
    label: str = "",
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    cleaned = _clean_text(label, max_len=120)
    snapshots = _snapshots(db, project.id)
    existing = any(item.label == cleaned and cleaned for item in snapshots)
    if existing:
        raise ApplicationError("已存在同名快照，请换一个名称", 400)
    snapshot = _ensure_snapshot(
        db,
        project,
        label=cleaned,
        trigger="manual",
    )
    db.commit()
    db.refresh(snapshot)
    return _snapshot_out(snapshot)


def restore_snapshot(
    db: Session,
    *,
    user: User,
    project_id: str,
    snapshot_id: str,
) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    snapshot = db.scalar(
        select(ApplicationSnapshot).where(
            ApplicationSnapshot.id == snapshot_id,
            ApplicationSnapshot.project_id == project.id,
        )
    )
    if snapshot is None:
        raise ApplicationError("快照不存在", 404)
    try:
        payload = json.loads(snapshot.data_json or "{}")
    except (TypeError, ValueError) as exc:
        raise ApplicationError("快照数据已损坏，无法恢复", 400) from exc
    if not isinstance(payload, dict):
        raise ApplicationError("快照数据格式不正确", 400)

    for model in (ApplicationGap, ApplicationMaterial, ApplicationCriterion, ApplicationSection):
        rows = list(db.scalars(select(model).where(model.project_id == project.id)).all())
        for row in rows:
            db.delete(row)
    db.flush()

    data = payload.get("project") or {}
    project.project_type = str(data.get("project_type") or project.project_type)
    project.name = str(data.get("name") or project.name)
    project.cutoff_date = _parse_date(data.get("cutoff_date"))
    project.status = str(data.get("status") or "draft")
    project.applicant_name = str(data.get("applicant_name") or "")
    project.notes = str(data.get("notes") or "")
    project.updated_at = utcnow()

    for item in payload.get("sections") or []:
        db.add(
            ApplicationSection(
                id=str(item.get("id") or new_id()),
                project_id=project.id,
                owner_id=project.owner_id,
                section_type=str(item.get("section_type") or "custom"),
                title=str(item.get("title") or "板块"),
                content=str(item.get("content") or ""),
                sort_order=int(item.get("sort_order") or 0),
                enabled=bool(item.get("enabled", True)),
            )
        )
    for item in payload.get("criteria") or []:
        db.add(
            ApplicationCriterion(
                id=str(item.get("id") or new_id()),
                project_id=project.id,
                owner_id=project.owner_id,
                criterion_code=str(item.get("criterion_code") or ""),
                category=str(item.get("category") or ""),
                title=str(item.get("title") or "评审标准"),
                requirement_text=str(item.get("requirement_text") or ""),
                hard_requirement=bool(item.get("hard_requirement", False)),
                source_title=str(item.get("source_title") or ""),
                source_locator=str(item.get("source_locator") or ""),
                sort_order=int(item.get("sort_order") or 0),
            )
        )
    for item in payload.get("materials") or []:
        db.add(
            ApplicationMaterial(
                id=str(item.get("id") or new_id()),
                project_id=project.id,
                owner_id=project.owner_id,
                criterion_id=item.get("criterion_id") or None,
                section_id=item.get("section_id") or None,
                title=str(item.get("title") or "材料"),
                material_type=str(item.get("material_type") or "other"),
                description=str(item.get("description") or ""),
                evidence_date=_parse_date(item.get("evidence_date")),
                source_note=str(item.get("source_note") or ""),
                included=bool(item.get("included", True)),
                sort_order=int(item.get("sort_order") or 0),
            )
        )
    for item in payload.get("gaps") or []:
        db.add(
            ApplicationGap(
                id=str(item.get("id") or new_id()),
                project_id=project.id,
                owner_id=project.owner_id,
                criterion_id=item.get("criterion_id") or None,
                gap_type=str(item.get("gap_type") or "missing"),
                source=str(item.get("source") or "manual"),
                severity=str(item.get("severity") or "warning"),
                title=str(item.get("title") or "缺口"),
                detail=str(item.get("detail") or ""),
                suggested_action=str(item.get("suggested_action") or ""),
                due_date=_parse_date(item.get("due_date")),
                status=str(item.get("status") or "open"),
                resolved_at=None,
                sort_order=int(item.get("sort_order") or 0),
            )
        )
    db.commit()
    db.refresh(project)
    return _project_detail(db, project)


# ---------------------------------------------------------------------------
# 预览与导出
# ---------------------------------------------------------------------------


def build_preview(db: Session, *, user: User, project_id: str) -> dict[str, Any]:
    project = _project_or_404(db, user, project_id)
    detail = _project_detail(db, project)
    return application_export.build_preview(detail)


def export_project(
    db: Session,
    *,
    user: User,
    project_id: str,
    file_format: str,
) -> tuple[bytes, str, str]:
    project = _project_or_404(db, user, project_id)
    if file_format not in {"docx", "pdf"}:
        raise ApplicationError("导出格式仅支持 docx 或 pdf", 400)
    _ensure_snapshot(
        db,
        project,
        label="导出时自动快照",
        trigger="export",
    )
    db.commit()
    project = _project_or_404(db, user, project_id)
    detail = _project_detail(db, project)
    safe_title = re.sub(r'[\\/:*?"<>|]+', "_", project.name).strip() or "申报材料包"
    if file_format == "docx":
        return (
            application_export.build_pack_docx(detail),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{safe_title}.docx",
        )
    return (
        application_export.build_pack_pdf(detail),
        "application/pdf",
        f"{safe_title}.pdf",
    )
