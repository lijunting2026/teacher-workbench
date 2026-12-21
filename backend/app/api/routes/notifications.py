"""通知中心接口：列表、已读、稍后与今天关闭。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.today import NotificationListOut, NotificationOut, NotificationSnoozeIn
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListOut)
def get_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return notification_service.list_notifications(db, owner_id=user.id)


@router.post("/read-all")
def read_all(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return {"updated": notification_service.mark_all_read(db, owner_id=user.id)}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = notification_service.mark_read(
        db,
        owner_id=user.id,
        notification_id=notification_id,
    )
    return notification_service.notification_dict(item)


@router.post("/{notification_id}/snooze", response_model=NotificationOut)
def snooze(
    notification_id: str,
    payload: NotificationSnoozeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = notification_service.snooze(
        db,
        owner_id=user.id,
        notification_id=notification_id,
        minutes=payload.minutes,
    )
    return notification_service.notification_dict(item)


@router.post("/{notification_id}/dismiss-today", response_model=NotificationOut)
def dismiss_today(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = notification_service.dismiss_today(
        db,
        owner_id=user.id,
        notification_id=notification_id,
    )
    return notification_service.notification_dict(item)
