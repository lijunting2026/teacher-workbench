"""教师状态接口：状态目录、当前状态、手动切换、延长与结束。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.today import (
    StatusCatalogOut,
    StatusCurrentOut,
    StatusExtendIn,
    StatusSwitchIn,
)
from app.services import status_service

router = APIRouter(prefix="/status", tags=["status"])


@router.get("/options", response_model=StatusCatalogOut)
def get_status_options() -> dict:
    return status_service.status_catalog()


@router.get("/current", response_model=StatusCurrentOut)
def get_current_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return status_service.get_current_status(db, user=user)


@router.post("/switch", response_model=StatusCurrentOut)
def switch_status(
    payload: StatusSwitchIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return status_service.switch_status(
        db,
        user=user,
        status_type=payload.status_type,
        duration_minutes=payload.duration_minutes,
        note=payload.note,
        linked_class_id=payload.linked_class_id,
    )


@router.post("/extend", response_model=StatusCurrentOut)
def extend_status(
    payload: StatusExtendIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return status_service.extend_status(db, user=user, minutes=payload.minutes)


@router.post("/end", response_model=StatusCurrentOut)
def end_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return status_service.end_status(db, user=user)
