"""v1 API 总路由。"""

from fastapi import APIRouter

from app.api.routes import auth, health, timetable

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(timetable.router)
