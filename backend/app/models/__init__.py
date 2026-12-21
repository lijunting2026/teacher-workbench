"""ORM 模型导出，供 Alembic 与应用共享。"""

from app.models.session import UserSession
from app.models.today import (
    HydrationLog,
    InboxItem,
    Notification,
    TeacherStatus,
    TodoItem,
    WeatherCache,
    WeatherLocation,
    WellnessEvent,
    WellnessSetting,
    WellnessState,
)
from app.models.timetable import (
    SchoolClass,
    Semester,
    TimetableChange,
    TimetableImportBatch,
    TimetableSlot,
    TimetableVersion,
)
from app.models.user import User

__all__ = [
    "HydrationLog",
    "InboxItem",
    "Notification",
    "SchoolClass",
    "Semester",
    "TeacherStatus",
    "TimetableChange",
    "TimetableImportBatch",
    "TimetableSlot",
    "TimetableVersion",
    "TodoItem",
    "User",
    "UserSession",
    "WeatherCache",
    "WeatherLocation",
    "WellnessEvent",
    "WellnessSetting",
    "WellnessState",
]
