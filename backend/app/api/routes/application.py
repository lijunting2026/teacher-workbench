"""S7 申报材料包 API：项目、板块、评审标准、材料、缺口、快照、预览与导出。"""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.application import (
    ApplicationCriterionCreateIn,
    ApplicationCriterionOut,
    ApplicationCriterionUpdateIn,
    ApplicationGapCreateIn,
    ApplicationGapOut,
    ApplicationGapUpdateIn,
    ApplicationMaterialCreateIn,
    ApplicationMaterialOut,
    ApplicationMaterialUpdateIn,
    ApplicationOverviewOut,
    ApplicationPreviewOut,
    ApplicationProjectCreateIn,
    ApplicationProjectDetailOut,
    ApplicationProjectOut,
    ApplicationProjectUpdateIn,
    ApplicationSectionCreateIn,
    ApplicationSectionOut,
    ApplicationSectionReorderIn,
    ApplicationSectionUpdateIn,
    ApplicationSnapshotCreateIn,
    ApplicationSnapshotOut,
)
from app.services import application_service

router = APIRouter(prefix="/application", tags=["application"])


@router.get("/overview", response_model=ApplicationOverviewOut)
def get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.build_overview(db, user=user)


# ---------------------------------------------------------------------------
# 项目
# ---------------------------------------------------------------------------


@router.get("/projects", response_model=list[ApplicationProjectOut])
def list_projects(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return application_service.list_projects(db, user=user)


@router.post("/projects", response_model=ApplicationProjectDetailOut)
def create_project(
    payload: ApplicationProjectCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_project(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.get("/projects/{project_id}", response_model=ApplicationProjectDetailOut)
def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.get_project_detail(db, user=user, project_id=project_id)


@router.patch("/projects/{project_id}", response_model=ApplicationProjectDetailOut)
def update_project(
    project_id: str,
    payload: ApplicationProjectUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.update_project(
        db,
        user=user,
        project_id=project_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return application_service.delete_project(db, user=user, project_id=project_id)


@router.post("/projects/{project_id}/duplicate", response_model=ApplicationProjectDetailOut)
def duplicate_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.duplicate_project(db, user=user, project_id=project_id)


# ---------------------------------------------------------------------------
# 板块
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/sections", response_model=ApplicationSectionOut)
def create_section(
    project_id: str,
    payload: ApplicationSectionCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_section(
        db,
        user=user,
        project_id=project_id,
        payload=payload.model_dump(),
    )


@router.patch("/sections/{section_id}", response_model=ApplicationSectionOut)
def update_section(
    section_id: str,
    payload: ApplicationSectionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.update_section(
        db,
        user=user,
        section_id=section_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.post("/projects/{project_id}/sections/reorder", response_model=ApplicationProjectDetailOut)
def reorder_sections(
    project_id: str,
    payload: ApplicationSectionReorderIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.reorder_sections(
        db,
        user=user,
        project_id=project_id,
        section_ids=payload.section_ids,
    )


@router.delete("/sections/{section_id}")
def delete_section(
    section_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return application_service.delete_section(db, user=user, section_id=section_id)


# ---------------------------------------------------------------------------
# 评审标准
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/criteria", response_model=ApplicationCriterionOut)
def create_criterion(
    project_id: str,
    payload: ApplicationCriterionCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_criterion(
        db,
        user=user,
        project_id=project_id,
        payload=payload.model_dump(),
    )


@router.patch("/criteria/{criterion_id}", response_model=ApplicationCriterionOut)
def update_criterion(
    criterion_id: str,
    payload: ApplicationCriterionUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.update_criterion(
        db,
        user=user,
        criterion_id=criterion_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/criteria/{criterion_id}")
def delete_criterion(
    criterion_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return application_service.delete_criterion(db, user=user, criterion_id=criterion_id)


# ---------------------------------------------------------------------------
# 材料
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/materials", response_model=ApplicationMaterialOut)
def create_material(
    project_id: str,
    payload: ApplicationMaterialCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_material(
        db,
        user=user,
        project_id=project_id,
        payload=payload.model_dump(),
    )


@router.patch("/materials/{material_id}", response_model=ApplicationMaterialOut)
def update_material(
    material_id: str,
    payload: ApplicationMaterialUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.update_material(
        db,
        user=user,
        material_id=material_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/materials/{material_id}")
def delete_material(
    material_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return application_service.delete_material(db, user=user, material_id=material_id)


# ---------------------------------------------------------------------------
# 缺口
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/gaps", response_model=ApplicationGapOut)
def create_gap(
    project_id: str,
    payload: ApplicationGapCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_gap(
        db,
        user=user,
        project_id=project_id,
        payload=payload.model_dump(),
    )


@router.patch("/gaps/{gap_id}", response_model=ApplicationGapOut)
def update_gap(
    gap_id: str,
    payload: ApplicationGapUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.update_gap(
        db,
        user=user,
        gap_id=gap_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/gaps/{gap_id}")
def delete_gap(
    gap_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return application_service.delete_gap(db, user=user, gap_id=gap_id)


@router.post("/projects/{project_id}/gaps/refresh", response_model=ApplicationProjectDetailOut)
def refresh_gaps(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.refresh_gaps(db, user=user, project_id=project_id)


# ---------------------------------------------------------------------------
# 快照、预览、导出
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/snapshots", response_model=list[ApplicationSnapshotOut])
def list_snapshots(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return application_service.list_snapshots(db, user=user, project_id=project_id)


@router.post("/projects/{project_id}/snapshots", response_model=ApplicationSnapshotOut)
def create_snapshot(
    project_id: str,
    payload: ApplicationSnapshotCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.create_snapshot(
        db,
        user=user,
        project_id=project_id,
        label=payload.label,
    )


@router.post(
    "/projects/{project_id}/snapshots/{snapshot_id}/restore",
    response_model=ApplicationProjectDetailOut,
)
def restore_snapshot(
    project_id: str,
    snapshot_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.restore_snapshot(
        db,
        user=user,
        project_id=project_id,
        snapshot_id=snapshot_id,
    )


@router.get("/projects/{project_id}/preview", response_model=ApplicationPreviewOut)
def preview_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return application_service.build_preview(db, user=user, project_id=project_id)


@router.get("/projects/{project_id}/export")
def export_project(
    project_id: str,
    file_format: str = Query(default="docx", alias="format"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    content, media_type, filename = application_service.export_project(
        db,
        user=user,
        project_id=project_id,
        file_format=file_format,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"pack.{file_format}\"; "
                f"filename*=UTF-8''{quote(filename)}"
            ),
            "Cache-Control": "no-store",
        },
    )
