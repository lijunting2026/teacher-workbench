"""天气接口：城市选择、天气总览与刷新。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.today import (
    WeatherLocationCreateIn,
    WeatherLocationOut,
    WeatherLocationsOut,
    WeatherOverviewOut,
)
from app.services import weather_service

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get("/locations", response_model=WeatherLocationsOut)
def get_locations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return weather_service.list_locations(db, user)


@router.post("/locations", response_model=WeatherLocationOut)
def select_location(
    payload: WeatherLocationCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return weather_service.select_location(
        db,
        user,
        city_code=payload.city_code,
        set_default=payload.set_default,
    )


@router.delete("/locations/{location_id}")
def delete_location(
    location_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return weather_service.delete_location(db, user, location_id)


@router.get("/overview", response_model=WeatherOverviewOut)
def get_overview(
    location_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return weather_service.get_weather_overview(db, user, location_id=location_id)


@router.post("/refresh", response_model=WeatherOverviewOut)
def refresh_weather(
    location_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return weather_service.get_weather_overview(
        db,
        user,
        location_id=location_id,
        force=True,
    )
