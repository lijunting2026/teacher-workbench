"""健康提醒接口：今日进度、心跳、喝水、起身、设置、稍后与今天关闭。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.today import (
    WellnessActionIn,
    WellnessHeartbeatIn,
    WellnessLogWaterIn,
    WellnessSettingsOut,
    WellnessSettingsUpdateIn,
    WellnessTodayOut,
)
from app.services import wellness_service

router = APIRouter(prefix="/wellness", tags=["wellness"])


@router.get("/today", response_model=WellnessTodayOut)
def get_today(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.get_wellness_today(db, user)


@router.get("/settings", response_model=WellnessSettingsOut)
def get_settings(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.settings_dict(wellness_service.ensure_setting(db, user.id))


@router.patch("/settings", response_model=WellnessSettingsOut)
def patch_settings(
    payload: WellnessSettingsUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.update_settings(
        db,
        user,
        payload.model_dump(exclude_unset=True),
    )


@router.post("/heartbeat", response_model=WellnessTodayOut)
def heartbeat(
    payload: WellnessHeartbeatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.heartbeat(db, user, active=payload.active)


@router.post("/break", response_model=WellnessTodayOut)
def take_break(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.take_break(db, user)


@router.post("/log-water", response_model=WellnessTodayOut)
def log_water(
    payload: WellnessLogWaterIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.log_water(db, user, amount_ml=payload.amount_ml)


@router.post("/snooze", response_model=WellnessTodayOut)
def snooze(
    payload: WellnessActionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.snooze(
        db,
        user,
        reminder_type=payload.reminder_type,
        minutes=payload.minutes or 10,
    )


@router.post("/dismiss-today", response_model=WellnessTodayOut)
def dismiss_today(
    payload: WellnessActionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return wellness_service.dismiss_today(
        db,
        user,
        reminder_type=payload.reminder_type,
    )
