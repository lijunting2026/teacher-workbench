"""今日工作台测试：状态、健康、天气、通知、待办、收集箱与周简报。"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.time import SHANGHAI_TZ, local_to_utc
from app.models import (
    HydrationLog,
    InboxItem,
    Notification,
    SchoolClass,
    Semester,
    TeacherStatus,
    TimetableSlot,
    TimetableVersion,
    TodoItem,
    User,
    WeatherCache,
    WellnessEvent,
)
from app.services import (
    notification_service,
    status_service,
    today_service,
    weather_service,
    wellness_service,
)
from app.services.errors import TodayError


def _login(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "teacher123"},
    )
    assert response.status_code == 200


def _local_utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    local = datetime(year, month, day, hour, minute, tzinfo=SHANGHAI_TZ)
    return local_to_utc(local)


def _seed_state(
    db: Session,
    teacher: User,
    now: datetime,
    *,
    active_seconds: int = 0,
    sedentary_seconds: int = 0,
    water_seconds: int = 0,
    last_gap_seconds: int = 30,
) -> None:
    state = wellness_service.ensure_state(db, teacher.id)
    state.active_since = now - timedelta(minutes=90)
    state.last_heartbeat_at = now - timedelta(seconds=last_gap_seconds)
    state.active_seconds = active_seconds
    state.sedentary_seconds = sedentary_seconds
    state.water_seconds = water_seconds
    state.updated_at = now - timedelta(seconds=last_gap_seconds)
    db.commit()


def _seed_timetable(db: Session, teacher: User, *, weekday: int, period_type: str, start: str, end: str) -> None:
    for existing in db.scalars(select(Semester).where(Semester.is_active.is_(True))).all():
        existing.is_active = False
    semester = Semester(
        name="2026年秋季学期",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 1, 31),
        is_active=True,
    )
    db.add(semester)
    db.flush()
    version = TimetableVersion(
        semester_id=semester.id,
        name="标准课表",
        effective_from=semester.start_date,
        status="active",
    )
    db.add(version)
    db.flush()
    school_class = SchoolClass(name="高二4班", grade_name="高二", class_no=4)
    db.add(school_class)
    db.flush()
    db.add(
        TimetableSlot(
            version_id=version.id,
            semester_id=semester.id,
            class_id=school_class.id,
            weekday=weekday,
            period_no=None if period_type != "regular" else 1,
            period_type=period_type,
            display_order=0,
            start_time=start,
            end_time=end,
            subject_name="数学",
            teacher_name=teacher.display_name or teacher.username,
            owner_user_id=teacher.id,
            week_pattern="all",
        )
    )
    db.commit()


def test_status_catalog_and_manual_control(client: TestClient, teacher: User) -> None:
    _login(client)
    options = client.get("/api/v1/status/options")
    assert options.status_code == 200
    body = options.json()
    assert [group["name"] for group in body["groups"]] == ["课堂", "会议", "办公", "个人"]
    codes = {item["code"] for group in body["groups"] for item in group["options"]}
    assert {"teaching", "evening_study", "meeting", "office", "off_campus"} <= codes

    switched = client.post(
        "/api/v1/status/switch",
        json={"status_type": "meeting", "duration_minutes": 60, "note": "年级组会"},
    )
    assert switched.status_code == 200
    current = switched.json()
    assert current["code"] == "meeting"
    assert current["source"] == "manual"
    assert current["manual_active"] is True
    assert current["remaining_seconds"] > 3000

    extended = client.post("/api/v1/status/extend", json={"minutes": 10})
    assert extended.status_code == 200
    assert extended.json()["remaining_seconds"] > current["remaining_seconds"]

    ended = client.post("/api/v1/status/end")
    assert ended.status_code == 200
    assert ended.json()["source"] == "auto"
    assert ended.json()["manual_active"] is False

    invalid = client.post("/api/v1/status/switch", json={"status_type": "unknown"})
    assert invalid.status_code == 400
    assert "未知" in invalid.json()["detail"]


def test_status_auto_inference_and_expired_manual(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        _seed_timetable(
            db,
            teacher,
            weekday=1,
            period_type="regular",
            start="08:00",
            end="08:45",
        )
        now = _local_utc(2026, 12, 21, 8, 20)
        status = status_service.get_current_status(db, user=teacher, now_utc=now)
        assert status["code"] == "teaching"
        assert status["source"] == "auto"
        assert status["linked_class_id"]
        assert "数学" in status["note"]
        assert status["remaining_seconds"] == 25 * 60

        actual = db.scalars(select(Semester).where(Semester.is_active.is_(True))).first()
        version = db.scalars(
            select(TimetableVersion).where(TimetableVersion.semester_id == actual.id)
        ).first()
        db.add(
            TimetableSlot(
                version_id=version.id,
                semester_id=actual.id,
                class_id=db.scalars(select(SchoolClass)).first().id,
                weekday=1,
                period_no=None,
                period_type="morning_test",
                display_order=0,
                start_time="07:10",
                end_time="07:50",
                subject_name="数学",
                teacher_name=teacher.display_name or teacher.username,
                owner_user_id=teacher.id,
                week_pattern="all",
            )
        )
        db.add(
            TeacherStatus(
                owner_id=teacher.id,
                status_type="preparing",
                source="manual",
                start_at=now - timedelta(minutes=10),
                end_at=now - timedelta(minutes=5),
                suppress_reminders=False,
            )
        )
        db.commit()

        morning = status_service.get_current_status(
            db,
            user=teacher,
            now_utc=_local_utc(2026, 12, 21, 7, 30),
        )
        assert morning["code"] == "teaching"
        assert morning["note"].startswith("早测")

        expired = status_service.get_current_status(db, user=teacher, now_utc=now)
        assert expired["source"] == "auto"
        assert expired["manual_active"] is False


def test_sedentary_reminder_break_and_water(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        now = _local_utc(2026, 12, 21, 10, 0)
        _seed_state(
            db,
            teacher,
            now,
            active_seconds=2970,
            sedentary_seconds=2970,
            water_seconds=2970,
        )
        result = wellness_service.heartbeat(db, teacher, active=True, now_utc=now)
        assert result["is_active"] is True
        assert result["sedentary"]["due"] is True
        assert result["sedentary"]["remaining_minutes"] == 0.0
        assert result["water"]["due"] is False

        notifications = notification_service.list_notifications(db, owner_id=teacher.id, now=now)
        assert notifications["unread_count"] == 1
        assert notifications["items"][0]["notify_type"] == "sedentary"

        broken = wellness_service.take_break(db, teacher, now_utc=now + timedelta(seconds=30))
        assert broken["sedentary"]["elapsed_minutes"] == 0.0
        assert broken["sedentary"]["due"] is False
        assert notification_service.list_notifications(db, owner_id=teacher.id, now=now)["unread_count"] == 0

        watered = wellness_service.log_water(db, teacher, amount_ml=300, now_utc=now + timedelta(seconds=60))
        assert watered["water"]["count_today"] == 1
        assert watered["water"]["elapsed_minutes"] == 0.0
        logs = db.scalars(select(HydrationLog)).all()
        assert len(logs) == 1
        assert logs[0].amount_ml == 300


def test_combined_water_reminder(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        now = _local_utc(2026, 12, 21, 10, 0)
        _seed_state(
            db,
            teacher,
            now,
            active_seconds=3570,
            sedentary_seconds=3570,
            water_seconds=3570,
        )
        result = wellness_service.heartbeat(db, teacher, active=True, now_utc=now)
        assert result["sedentary"]["due"] is True
        assert result["water"]["due"] is True
        notifications = notification_service.list_notifications(db, owner_id=teacher.id, now=now)
        assert notifications["unread_count"] == 1
        assert notifications["items"][0]["notify_type"] == "wellness_combined"


def test_silent_status_queues_then_releases_combined(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        now = _local_utc(2026, 12, 21, 10, 0)
        meeting = TeacherStatus(
            owner_id=teacher.id,
            status_type="meeting",
            source="manual",
            start_at=now - timedelta(minutes=1),
            end_at=now + timedelta(minutes=60),
            suppress_reminders=True,
        )
        db.add(meeting)
        _seed_state(
            db,
            teacher,
            now,
            active_seconds=2970,
            sedentary_seconds=2970,
            water_seconds=2970,
        )
        queued = wellness_service.heartbeat(db, teacher, active=True, now_utc=now)
        assert queued["suppressed"] is True
        assert "开会" in queued["suppression_reason"]
        assert queued["queued_count"] == 1
        assert queued["notices"] == []

        meeting.end_at = now - timedelta(seconds=1)
        db.commit()
        released = wellness_service.get_wellness_today(db, teacher, now_utc=now + timedelta(seconds=1))
        assert released["queued_count"] == 0
        assert released["suppressed"] is False
        assert len(released["notices"]) == 1
        assert released["notices"][0]["notify_type"] == "wellness_combined"
        statuses = db.scalars(select(Notification)).all()
        assert {item.status for item in statuses} == {"done", "unread"}


def test_late_night_reminder_once_and_hard_reminder(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        late = _local_utc(2026, 12, 21, 22, 31)
        _seed_state(db, teacher, late, active_seconds=600)
        first = wellness_service.get_wellness_today(db, teacher, now_utc=late)
        assert first["late_night"]["due"] is True
        assert first["late_night"]["hard_due"] is False
        notifications = notification_service.list_notifications(db, owner_id=teacher.id, now=late)
        assert notifications["unread_count"] == 1
        assert notifications["items"][0]["notify_type"] == "late_night"

        repeated = wellness_service.get_wellness_today(
            db,
            teacher,
            now_utc=late + timedelta(minutes=5),
        )
        assert repeated["late_night"]["due"] is True
        assert notification_service.list_notifications(db, owner_id=teacher.id, now=late)["unread_count"] == 1

        hard = _local_utc(2026, 12, 21, 23, 31)
        state = wellness_service.ensure_state(db, teacher.id)
        state.last_heartbeat_at = hard - timedelta(seconds=30)
        state.active_since = hard - timedelta(minutes=90)
        db.commit()
        result = wellness_service.get_wellness_today(db, teacher, now_utc=hard)
        assert result["late_night"]["hard_due"] is True
        active = notification_service.list_notifications(db, owner_id=teacher.id, now=hard)
        active_types = [item["notify_type"] for item in active["items"] if item["status"] == "unread"]
        assert active_types == ["late_night_hard"]
        assert active["unread_count"] == 1


def test_wellness_settings_and_actions_api(client: TestClient, teacher: User) -> None:
    _login(client)
    today = client.get("/api/v1/wellness/today")
    assert today.status_code == 200
    assert today.json()["settings"]["sedentary_minutes"] == 50

    updated = client.patch(
        "/api/v1/wellness/settings",
        json={
            "sedentary_minutes": 45,
            "water_minutes": 55,
            "max_water_per_day": 6,
            "quiet_ranges": [["12:30", "13:30"]],
            "late_night_time": "22:15",
            "late_night_hard_time": "23:15",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["sedentary_minutes"] == 45

    invalid = client.patch(
        "/api/v1/wellness/settings",
        json={"work_start": "22:00", "work_end": "07:00"},
    )
    assert invalid.status_code == 400

    water = client.post("/api/v1/wellness/log-water", json={"amount_ml": 250})
    assert water.status_code == 200
    assert water.json()["water"]["count_today"] == 1

    break_response = client.post("/api/v1/wellness/break")
    assert break_response.status_code == 200
    assert break_response.json()["sedentary"]["elapsed_minutes"] == 0.0

    snoozed = client.post(
        "/api/v1/wellness/snooze",
        json={"reminder_type": "sedentary", "minutes": 15},
    )
    assert snoozed.status_code == 200
    assert snoozed.json()["sedentary"]["snoozed_until"] is not None

    muted = client.post(
        "/api/v1/wellness/dismiss-today",
        json={"reminder_type": "water"},
    )
    assert muted.status_code == 200
    assert muted.json()["water"]["muted_today"] is True

    bad = client.post(
        "/api/v1/wellness/snooze",
        json={"reminder_type": "unknown", "minutes": 10},
    )
    assert bad.status_code == 400


def test_notifications_center_actions(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        now = _local_utc(2026, 12, 21, 10, 0)
        low = notification_service.create_notification(
            db,
            owner_id=teacher.id,
            notify_type="normal",
            title="普通通知",
            priority="normal",
            now=now,
        )
        high = notification_service.create_notification(
            db,
            owner_id=teacher.id,
            notify_type="urgent",
            title="重要通知",
            priority="high",
            now=now,
        )
        db.commit()
        listed = notification_service.list_notifications(db, owner_id=teacher.id, now=now)
        assert listed["unread_count"] == 2
        assert listed["items"][0]["id"] == high.id

        read = notification_service.mark_read(
            db,
            owner_id=teacher.id,
            notification_id=high.id,
            now=now,
        )
        assert read.status == "read"
        snoozed = notification_service.snooze(
            db,
            owner_id=teacher.id,
            notification_id=low.id,
            minutes=10,
            now=now,
        )
        assert snoozed.status == "snoozed"
        still = notification_service.list_notifications(
            db,
            owner_id=teacher.id,
            now=now + timedelta(minutes=5),
        )
        assert still["unread_count"] == 0
        reactivated = notification_service.list_notifications(
            db,
            owner_id=teacher.id,
            now=now + timedelta(minutes=11),
        )
        assert reactivated["unread_count"] == 1

        dismissed = notification_service.dismiss_today(
            db,
            owner_id=teacher.id,
            notification_id=low.id,
            now=now,
        )
        assert dismissed.status == "dismissed_today"
        next_day = notification_service.list_notifications(
            db,
            owner_id=teacher.id,
            now=now + timedelta(days=1),
        )
        assert next_day["unread_count"] == 0


def test_weather_overview_alerts_cache_and_fallback(
    session_factory: sessionmaker[Session],
    teacher: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = {
        "current": {
            "time": "2026-12-21T10:00",
            "temperature_2m": 22.0,
            "relative_humidity_2m": 70,
            "apparent_temperature": 23.0,
            "is_day": 1,
            "precipitation": 0.0,
            "weather_code": 0,
            "wind_speed_10m": 8.0,
        },
        "hourly": {
            "time": [
                f"2026-12-21T{hour:02d}:00" if hour < 24 else f"2026-12-22T{hour - 24:02d}:00"
                for hour in range(10, 34)
            ],
            "temperature_2m": [22.0] * 24,
            "precipitation_probability": [90] + [10] * 23,
            "precipitation": [2.0] + [0.0] * 23,
            "weather_code": [0] * 24,
            "uv_index": [5.0] * 24,
        },
        "daily": {
            "time": ["2026-12-21", "2026-12-22"],
            "weather_code": [0, 3],
            "temperature_2m_max": [30, 20],
            "temperature_2m_min": [20, 12],
            "precipitation_probability_max": [90, 20],
            "precipitation_sum": [10, 0],
            "uv_index_max": [9, 2],
            "sunrise": ["2026-12-21T07:20", "2026-12-22T07:21"],
            "sunset": ["2026-12-21T18:10", "2026-12-22T18:10"],
            "wind_speed_10m_max": [40, 10],
        },
    }
    monkeypatch.setattr(weather_service, "_fetch_open_meteo", lambda location: raw)

    with session_factory() as db:
        now = _local_utc(2026, 12, 21, 10, 0)
        overview = weather_service.get_weather_overview(db, teacher, now_utc=now)
        assert overview["available"] is True
        assert overview["is_stale"] is False
        assert overview["current"]["temperature"] == 22.0
        assert overview["current"]["weather_label"] == "晴"
        assert len(overview["hourly"]) == 24
        assert len(overview["daily"]) == 2
        alert_types = {item["alert_type"] for item in overview["alerts"]}
        assert {"rain", "temp_drop", "uv", "wind"} <= alert_types
        joined = "；".join(overview["suggestions"])
        assert "带伞" in joined
        assert "加衣" in joined
        assert "防晒" in joined
        assert "防风" in joined

        notifications = notification_service.list_notifications(db, owner_id=teacher.id, now=now)
        assert notifications["unread_count"] >= 4
        weather_service.get_weather_overview(db, teacher, now_utc=now, force=True)
        same_day = notification_service.list_notifications(db, owner_id=teacher.id, now=now)
        assert same_day["unread_count"] == notifications["unread_count"]

        def fail(location: object) -> dict:
            raise RuntimeError("network down")

        monkeypatch.setattr(weather_service, "_fetch_open_meteo", fail)
        fallback = weather_service.get_weather_overview(
            db,
            teacher,
            now_utc=now + timedelta(minutes=1),
            force=True,
        )
        assert fallback["available"] is True
        assert fallback["is_stale"] is True
        assert fallback["current"]["temperature"] == 22.0
        assert fallback["error"]

        for cache in db.scalars(select(WeatherCache)).all():
            db.delete(cache)
        db.commit()
        unavailable = weather_service.get_weather_overview(
            db,
            teacher,
            now_utc=now + timedelta(minutes=2),
            force=True,
        )
        assert unavailable["available"] is False
        assert unavailable["current"] is None
        assert "无法获取" in unavailable["message"]


def test_weather_locations(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        locations = weather_service.list_locations(db, teacher)
        assert locations["locations"][0]["city_name"] == "南宁"
        assert locations["locations"][0]["is_default"] is True

        selected = weather_service.select_location(db, teacher, city_code="guilin")
        assert selected["city_name"] == "桂林"
        assert selected["is_default"] is True
        default = weather_service._default_location(db, teacher)
        assert default.city_name == "桂林"

        removed = weather_service.delete_location(db, teacher, selected["id"])
        assert removed["ok"] is True
        remaining = weather_service.list_locations(db, teacher)
        assert remaining["locations"][0]["city_name"] == "南宁"
        assert remaining["locations"][0]["is_default"] is True

        with pytest.raises(TodayError):
            weather_service.delete_location(db, teacher, remaining["locations"][0]["id"])


def test_todos_and_inbox_api(client: TestClient, teacher: User) -> None:
    _login(client)
    created = client.post(
        "/api/v1/today/todos",
        json={"title": "批改高二4班作业", "priority": "high", "due_date": "2026-12-21"},
    )
    assert created.status_code == 200
    todo = created.json()
    assert todo["status"] == "open"

    listed = client.get("/api/v1/today/todos")
    assert listed.status_code == 200
    assert listed.json()["open_count"] == 1

    completed = client.patch(f"/api/v1/today/todos/{todo['id']}", json={"status": "done"})
    assert completed.status_code == 200
    assert completed.json()["status"] == "done"
    assert completed.json()["completed_at"] is not None

    inbox = client.post("/api/v1/today/inbox", json={"content": "周五前整理月考错题"})
    assert inbox.status_code == 200
    inbox_id = inbox.json()["id"]
    converted = client.post(f"/api/v1/today/inbox/{inbox_id}/convert")
    assert converted.status_code == 200
    assert converted.json()["todo"]["source"] == "inbox"
    assert converted.json()["inbox_item"]["status"] == "converted"
    assert client.get("/api/v1/today/inbox").json()["count"] == 0

    empty = client.post("/api/v1/today/inbox", json={"content": "   "})
    assert empty.status_code == 400
    deleted = client.delete(f"/api/v1/today/todos/{todo['id']}")
    assert deleted.status_code == 200
    assert client.get("/api/v1/today/todos").json()["done_count"] == 0


def test_today_overview_api(client: TestClient, teacher: User) -> None:
    _login(client)
    response = client.get("/api/v1/today/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["date"]
    assert data["weekday"] in range(1, 8)
    assert data["greeting"].startswith(("早上好", "中午好", "下午好", "晚上好", "夜深了"))
    assert data["status"]["code"] in status_service.STATUS_MAP
    assert "timetable" in data
    assert data["wellness"]["settings"]["sedentary_minutes"] == 50
    assert "unread_count" in data["notifications"]
    assert data["weekly_brief_label"] in {"周五 · 本周简报", "本周简报"}


def test_weekly_brief_insufficient_and_generated(
    session_factory: sessionmaker[Session],
    teacher: User,
) -> None:
    with session_factory() as db:
        empty = today_service.build_weekly_brief(
            db,
            teacher,
            week_start=date(2026, 12, 21),
            now_utc=_local_utc(2026, 12, 25, 15, 0),
        )
        assert empty["is_sufficient"] is False
        assert "本周记录不足" in empty["message"]
        assert len(empty["sections"]) == 5
        assert "本周工作简报" in empty["summary_text"]

        _seed_timetable(
            db,
            teacher,
            weekday=1,
            period_type="regular",
            start="08:00",
            end="08:45",
        )
        now = _local_utc(2026, 12, 25, 15, 0)
        db.add(
            TodoItem(
                owner_id=teacher.id,
                title="完成周测讲评",
                priority="normal",
                status="done",
                source="manual",
                completed_at=_local_utc(2026, 12, 24, 17, 0),
                created_at=_local_utc(2026, 12, 23, 9, 0),
                updated_at=_local_utc(2026, 12, 24, 17, 0),
            )
        )
        db.add(
            TodoItem(
                owner_id=teacher.id,
                title="准备下周分层作业",
                priority="normal",
                status="open",
                source="manual",
                created_at=_local_utc(2026, 12, 25, 8, 0),
                updated_at=_local_utc(2026, 12, 25, 8, 0),
            )
        )
        db.add(
            TeacherStatus(
                owner_id=teacher.id,
                status_type="preparing",
                source="manual",
                start_at=_local_utc(2026, 12, 25, 14, 0),
                end_at=_local_utc(2026, 12, 25, 15, 0),
                suppress_reminders=False,
            )
        )
        db.add(
            InboxItem(
                owner_id=teacher.id,
                content="整理高二4班错题清单",
                status="inbox",
                created_at=_local_utc(2026, 12, 24, 10, 0),
                updated_at=_local_utc(2026, 12, 24, 10, 0),
            )
        )
        db.add(
            HydrationLog(
                owner_id=teacher.id,
                logged_at=_local_utc(2026, 12, 24, 11, 0),
                amount_ml=300,
                source="manual",
            )
        )
        db.add(
            WellnessEvent(
                owner_id=teacher.id,
                event_type="sedentary",
                action="done",
                created_at=_local_utc(2026, 12, 24, 15, 0),
            )
        )
        db.commit()

        brief = today_service.build_weekly_brief(
            db,
            teacher,
            week_start=date(2026, 12, 21),
            now_utc=now,
        )
        assert brief["is_friday"] is True
        assert brief["is_sufficient"] is True
        assert brief["record_count"] >= 5
        assert brief["total_slots"] == 1
        section_map = {item["key"]: item for item in brief["sections"]}
        assert section_map["teaching"]["count"] == 1
        assert "完成周测讲评" in "\n".join(section_map["todos"]["items"])
        assert section_map["status"]["count"] == 1
        assert section_map["inbox"]["count"] == 1
        assert "喝水 1 次" in "\n".join(section_map["health"]["items"])
        assert "## 本周教学" in brief["summary_text"]
        assert "## 健康习惯" in brief["summary_text"]
