"""v1 API 总路由。"""

from fastapi import APIRouter

from app.api.routes import (
    ai,
    application,
    auth,
    classroom,
    curriculum,
    evaluation,
    grading,
    growth,
    health,
    notifications,
    practice,
    status,
    timetable,
    teaching,
    today,
    weather,
    wellness,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(timetable.router)
api_router.include_router(status.router)
api_router.include_router(wellness.router)
api_router.include_router(weather.router)
api_router.include_router(notifications.router)
api_router.include_router(today.router)
api_router.include_router(classroom.router)
api_router.include_router(teaching.router)
api_router.include_router(curriculum.router)
api_router.include_router(grading.router)
api_router.include_router(evaluation.router)
api_router.include_router(practice.router)
api_router.include_router(growth.router)
api_router.include_router(ai.router)
api_router.include_router(application.router)
