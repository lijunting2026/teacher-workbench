"""教学底座接口：教材册、节点、课标、外部链接、JSON 导入与课时作战室。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.curriculum import (
    CurriculumImportIn,
    CurriculumImportOut,
    CurriculumLessonRoomOut,
    CurriculumMetaOut,
    CurriculumStandardCreateIn,
    CurriculumStandardNodeOut,
    CurriculumStandardUpdateIn,
    ExternalResourceLinkCreateIn,
    ExternalResourceLinkOut,
    ExternalResourceLinkUpdateIn,
    TextbookNodeCreateIn,
    TextbookNodeOut,
    TextbookNodeUpdateIn,
    TextbookVolumeCreateIn,
    TextbookVolumeOut,
    TextbookVolumeUpdateIn,
)
from app.services import curriculum_import, curriculum_service

router = APIRouter(prefix="/teaching/curriculum", tags=["curriculum"])


@router.get("/meta", response_model=CurriculumMetaOut)
def get_meta(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.get_meta(db, user=user)


# ---------------------------------------------------------------------------
# 教材册
# ---------------------------------------------------------------------------


@router.get("/volumes", response_model=list[TextbookVolumeOut])
def list_volumes(
    subject_name: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return curriculum_service.list_volumes(db, user=user, subject_name=subject_name)


@router.post("/volumes", response_model=TextbookVolumeOut)
def create_volume(
    payload: TextbookVolumeCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.create_volume(db, user=user, payload=payload.model_dump())


@router.patch("/volumes/{volume_id}", response_model=TextbookVolumeOut)
def update_volume(
    volume_id: str,
    payload: TextbookVolumeUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.update_volume(
        db,
        user=user,
        volume_id=volume_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/volumes/{volume_id}")
def delete_volume(
    volume_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    curriculum_service.delete_volume(db, user=user, volume_id=volume_id)
    return {"deleted": True}


# ---------------------------------------------------------------------------
# 教材节点
# ---------------------------------------------------------------------------


@router.get("/volumes/{volume_id}/nodes", response_model=list[TextbookNodeOut])
def list_nodes(
    volume_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return curriculum_service.list_nodes(db, user=user, volume_id=volume_id)


@router.post("/nodes", response_model=TextbookNodeOut)
def create_node(
    payload: TextbookNodeCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.create_node(db, user=user, payload=payload.model_dump())


@router.patch("/nodes/{node_id}", response_model=TextbookNodeOut)
def update_node(
    node_id: str,
    payload: TextbookNodeUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.update_node(
        db,
        user=user,
        node_id=node_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/nodes/{node_id}")
def delete_node(
    node_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    curriculum_service.delete_node(db, user=user, node_id=node_id)
    return {"deleted": True}


# ---------------------------------------------------------------------------
# 课标节点
# ---------------------------------------------------------------------------


@router.get("/standards", response_model=list[CurriculumStandardNodeOut])
def list_standards(
    subject_name: str = Query(default=""),
    edition: str = Query(default=""),
    search: str = Query(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return curriculum_service.list_standards(
        db,
        user=user,
        subject_name=subject_name,
        edition=edition,
        search=search,
    )


@router.post("/standards", response_model=CurriculumStandardNodeOut)
def create_standard(
    payload: CurriculumStandardCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.create_standard(
        db,
        user=user,
        payload=payload.model_dump(),
    )


@router.patch("/standards/{standard_id}", response_model=CurriculumStandardNodeOut)
def update_standard(
    standard_id: str,
    payload: CurriculumStandardUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.update_standard(
        db,
        user=user,
        standard_id=standard_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/standards/{standard_id}")
def delete_standard(
    standard_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    curriculum_service.delete_standard(db, user=user, standard_id=standard_id)
    return {"deleted": True}


# ---------------------------------------------------------------------------
# 外部资源链接
# ---------------------------------------------------------------------------


@router.get("/links", response_model=list[ExternalResourceLinkOut])
def list_links(
    subject_name: str = Query(default=""),
    volume_id: str = Query(default=""),
    node_id: str = Query(default=""),
    scope: str = Query(default=""),
    enabled: bool | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return curriculum_service.list_links(
        db,
        user=user,
        subject_name=subject_name,
        volume_id=volume_id,
        node_id=node_id,
        scope=scope,
        enabled=enabled,
    )


@router.post("/links", response_model=ExternalResourceLinkOut)
def create_link(
    payload: ExternalResourceLinkCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.create_link(db, user=user, payload=payload.model_dump())


@router.patch("/links/{link_id}", response_model=ExternalResourceLinkOut)
def update_link(
    link_id: str,
    payload: ExternalResourceLinkUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.update_link(
        db,
        user=user,
        link_id=link_id,
        payload=payload.model_dump(exclude_unset=True),
    )


@router.delete("/links/{link_id}")
def delete_link(
    link_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    curriculum_service.delete_link(db, user=user, link_id=link_id)
    return {"deleted": True}


# ---------------------------------------------------------------------------
# JSON 导入
# ---------------------------------------------------------------------------


@router.get("/import/sample")
def get_import_sample(
    user: User = Depends(get_current_user),
) -> dict:
    return curriculum_service.import_sample()


@router.post("/import/preview", response_model=CurriculumImportOut)
def preview_import(
    payload: CurriculumImportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_import.preview_import(db, user=user, payload=payload.model_dump())


@router.post("/import/commit", response_model=CurriculumImportOut)
def commit_import(
    payload: CurriculumImportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_import.commit_import(db, user=user, payload=payload.model_dump())


# ---------------------------------------------------------------------------
# 课时作战室
# ---------------------------------------------------------------------------


@router.get("/lesson-room", response_model=CurriculumLessonRoomOut)
def get_lesson_room(
    subject_name: str = Query(default=""),
    volume_id: str | None = Query(default=None),
    node_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return curriculum_service.get_lesson_room(
        db,
        user=user,
        subject_name=subject_name,
        volume_id=volume_id,
        node_id=node_id,
    )
