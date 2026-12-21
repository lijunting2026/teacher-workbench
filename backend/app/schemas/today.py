"""今日工作台接口数据结构：状态、健康、天气、通知、待办、收集箱与周简报。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.timetable import TimetableTodayOut


class StatusOptionOut(BaseModel):
    code: str
    name: str
    group: str
    default_minutes: int | None = None
    silent: bool
    pause_sedentary: bool
    pause_all: bool
    description: str


class StatusGroupOut(BaseModel):
    name: str
    options: list[StatusOptionOut]


class StatusCatalogOut(BaseModel):
    groups: list[StatusGroupOut]
    auto_inference_note: str


class StatusCurrentOut(BaseModel):
    code: str
    name: str
    group: str
    source: str
    start_at: datetime
    end_at: datetime | None = None
    remaining_seconds: int | None = None
    linked_class_id: str | None = None
    linked_slot_id: str | None = None
    note: str = ""
    suppress_reminders: bool = False
    pause_sedentary: bool = False
    silent: bool = False
    pause_all: bool = False
    message: str
    auto_code: str | None = None
    manual_active: bool = False


class StatusSwitchIn(BaseModel):
    status_type: str = Field(min_length=1, max_length=32)
    duration_minutes: int | None = Field(default=None, ge=1, le=720)
    note: str | None = Field(default=None, max_length=240)
    linked_class_id: str | None = None


class StatusExtendIn(BaseModel):
    minutes: int = Field(default=10, ge=1, le=180)


class WellnessSettingsOut(BaseModel):
    work_start: str
    work_end: str
    quiet_ranges: list[list[str]]
    sedentary_minutes: int
    water_minutes: int
    max_water_per_day: int
    late_night_time: str
    late_night_hard_time: str
    weekend_mode: bool
    sound_enabled: bool
    updated_at: datetime | None = None


class WellnessSettingsUpdateIn(BaseModel):
    work_start: str | None = None
    work_end: str | None = None
    quiet_ranges: list[list[str]] | None = None
    sedentary_minutes: int | None = Field(default=None, ge=10, le=240)
    water_minutes: int | None = Field(default=None, ge=10, le=240)
    max_water_per_day: int | None = Field(default=None, ge=1, le=20)
    late_night_time: str | None = None
    late_night_hard_time: str | None = None
    weekend_mode: bool | None = None
    sound_enabled: bool | None = None


class WellnessProgressOut(BaseModel):
    elapsed_minutes: float
    target_minutes: int
    remaining_minutes: float
    due: bool
    paused: bool
    snoozed_until: datetime | None = None
    muted_today: bool


class WaterProgressOut(WellnessProgressOut):
    count_today: int
    max_per_day: int


class LateNightOut(BaseModel):
    threshold: str
    hard_threshold: str
    due: bool
    hard_due: bool
    muted_today: bool
    snoozed_until: datetime | None = None


class NotificationOut(BaseModel):
    id: str
    notify_type: str
    title: str
    body: str = ""
    priority: str = "normal"
    source: str = "system"
    status: str = "unread"
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    snooze_until: datetime | None = None
    read_at: datetime | None = None


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int
    queued_count: int = 0


class NotificationSnoozeIn(BaseModel):
    minutes: int = Field(default=10, ge=1, le=180)


class WellnessTodayOut(BaseModel):
    date: date
    now: str
    active_seconds: int
    active_minutes: float
    is_active: bool
    sedentary: WellnessProgressOut
    water: WaterProgressOut
    late_night: LateNightOut
    settings: WellnessSettingsOut
    suppressed: bool
    suppression_reason: str = ""
    queued_count: int = 0
    notices: list[NotificationOut] = Field(default_factory=list)


class WellnessHeartbeatIn(BaseModel):
    active: bool = True


class WellnessLogWaterIn(BaseModel):
    amount_ml: int = Field(default=250, ge=50, le=1500)


class WellnessActionIn(BaseModel):
    reminder_type: str = Field(min_length=1, max_length=32)
    minutes: int | None = Field(default=None, ge=1, le=180)


class WeatherLocationOut(BaseModel):
    id: str | None = None
    city_code: str
    city_name: str
    province: str = ""
    latitude: float
    longitude: float
    is_default: bool = False
    is_user_location: bool = False


class WeatherLocationsOut(BaseModel):
    locations: list[WeatherLocationOut]
    cities: list[WeatherLocationOut]


class WeatherLocationCreateIn(BaseModel):
    city_code: str = Field(min_length=1, max_length=40)
    set_default: bool = True


class WeatherCurrentOut(BaseModel):
    temperature: float | None = None
    apparent_temperature: float | None = None
    humidity: float | None = None
    precipitation: float = 0.0
    weather_code: int | None = None
    weather_label: str
    icon: str
    wind_speed: float | None = None
    is_day: bool = True
    high: float | None = None
    low: float | None = None


class WeatherHourOut(BaseModel):
    time: str
    temperature: float | None = None
    precipitation_probability: float | None = None
    precipitation: float | None = None
    uv_index: float | None = None
    weather_code: int | None = None
    weather_label: str
    icon: str


class WeatherDayOut(BaseModel):
    date: date
    weekday: str
    weather_code: int | None = None
    weather_label: str
    icon: str
    temp_max: float | str | None = None
    temp_min: float | str | None = None
    precipitation_probability: float | str | None = None
    precipitation_sum: float | str | None = None
    uv_index_max: float | str | None = None
    sunrise: str | None = None
    sunset: str | None = None
    wind_speed_max: float | str | None = None


class WeatherAlertOut(BaseModel):
    alert_type: str
    severity: str = "normal"
    title: str
    detail: str = ""
    suggestion: str = ""


class WeatherOverviewOut(BaseModel):
    available: bool
    message: str
    location: WeatherLocationOut | None = None
    provider: str = "open-meteo"
    fetched_at: datetime | None = None
    expires_at: datetime | None = None
    is_stale: bool = False
    cache_available: bool = False
    current: WeatherCurrentOut | None = None
    hourly: list[WeatherHourOut] = Field(default_factory=list)
    daily: list[WeatherDayOut] = Field(default_factory=list)
    alerts: list[WeatherAlertOut] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    error: str | None = None


class TodoCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    note: str | None = None
    due_date: date | None = None
    priority: str = "normal"


class TodoUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    note: str | None = None
    due_date: date | None = None
    priority: str | None = None
    status: str | None = None


class TodoOut(BaseModel):
    id: str
    title: str
    note: str = ""
    due_date: date | None = None
    priority: str = "normal"
    status: str = "open"
    source: str = "manual"
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TodoListOut(BaseModel):
    items: list[TodoOut]
    open_count: int
    done_count: int


class InboxCreateIn(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class InboxOut(BaseModel):
    id: str
    content: str
    status: str
    created_at: datetime
    updated_at: datetime


class InboxListOut(BaseModel):
    items: list[InboxOut]
    count: int


class InboxConvertOut(BaseModel):
    inbox_item: InboxOut
    todo: TodoOut


class TodayNotificationsSummaryOut(BaseModel):
    unread_count: int
    queued_count: int
    items: list[NotificationOut]


class TodayOverviewOut(BaseModel):
    date: date
    weekday: int
    weekday_label: str
    now: str
    greeting: str
    timetable: TimetableTodayOut
    status: StatusCurrentOut
    wellness: WellnessTodayOut
    todos: list[TodoOut]
    todos_open_count: int
    todos_done_count: int
    inbox: list[InboxOut]
    inbox_count: int
    notifications: TodayNotificationsSummaryOut
    is_friday: bool
    weekly_brief_label: str


class WeeklyBriefSectionOut(BaseModel):
    key: str
    title: str
    summary: str
    items: list[str]
    count: int


class WeeklyBriefOut(BaseModel):
    week_start: date
    week_end: date
    week_number: int
    generated_at: datetime
    is_friday: bool
    is_sufficient: bool
    message: str
    sections: list[WeeklyBriefSectionOut]
    total_slots: int
    record_count: int
    summary_text: str
