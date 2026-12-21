"""天气服务：Open-Meteo 默认源、和风可选、缓存降级与提醒规则。"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import os
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import local_to_utc, utc_to_local, utcnow
from app.models import User, WeatherCache, WeatherLocation
from app.services import notification_service
from app.services.errors import TodayError

SHANGHAI_OFFSET_HOURS = 8
CACHE_MINUTES = 30
FORECAST_DAYS = 7

CITY_PRESETS: tuple[dict[str, Any], ...] = (
    {"city_code": "nanning", "city_name": "南宁", "province": "广西", "latitude": 22.817, "longitude": 108.366},
    {"city_code": "liuzhou", "city_name": "柳州", "province": "广西", "latitude": 24.326, "longitude": 109.428},
    {"city_code": "guilin", "city_name": "桂林", "province": "广西", "latitude": 25.274, "longitude": 110.290},
    {"city_code": "wuzhou", "city_name": "梧州", "province": "广西", "latitude": 23.477, "longitude": 111.279},
    {"city_code": "beihai", "city_name": "北海", "province": "广西", "latitude": 21.481, "longitude": 109.120},
    {"city_code": "fangchenggang", "city_name": "防城港", "province": "广西", "latitude": 21.687, "longitude": 108.355},
    {"city_code": "qinzhou", "city_name": "钦州", "province": "广西", "latitude": 21.980, "longitude": 108.654},
    {"city_code": "guigang", "city_name": "贵港", "province": "广西", "latitude": 23.111, "longitude": 109.598},
    {"city_code": "yulin", "city_name": "玉林", "province": "广西", "latitude": 22.654, "longitude": 110.181},
    {"city_code": "baise", "city_name": "百色", "province": "广西", "latitude": 23.902, "longitude": 106.618},
    {"city_code": "hezhou", "city_name": "贺州", "province": "广西", "latitude": 24.404, "longitude": 111.567},
    {"city_code": "hechi", "city_name": "河池", "province": "广西", "latitude": 24.692, "longitude": 108.085},
    {"city_code": "laibin", "city_name": "来宾", "province": "广西", "latitude": 23.752, "longitude": 109.221},
    {"city_code": "chongzuo", "city_name": "崇左", "province": "广西", "latitude": 22.377, "longitude": 107.365},
    {"city_code": "guangzhou", "city_name": "广州", "province": "广东", "latitude": 23.129, "longitude": 113.264},
    {"city_code": "shenzhen", "city_name": "深圳", "province": "广东", "latitude": 22.543, "longitude": 114.058},
    {"city_code": "beijing", "city_name": "北京", "province": "北京", "latitude": 39.904, "longitude": 116.407},
    {"city_code": "shanghai", "city_name": "上海", "province": "上海", "latitude": 31.230, "longitude": 121.474},
)

WEATHER_CODE_MAP: dict[int, tuple[str, str]] = {
    0: ("晴", "sun"),
    1: ("大部晴朗", "sun"),
    2: ("多云", "cloud"),
    3: ("阴", "cloud"),
    45: ("有雾", "fog"),
    48: ("雾凇", "fog"),
    51: ("小毛毛雨", "rain"),
    53: ("毛毛雨", "rain"),
    55: ("较强毛毛雨", "rain"),
    56: ("冻毛毛雨", "rain"),
    57: ("强冻毛毛雨", "rain"),
    61: ("小雨", "rain"),
    63: ("中雨", "rain"),
    65: ("大雨", "rain"),
    66: ("冻雨", "rain"),
    67: ("强冻雨", "rain"),
    71: ("小雪", "snow"),
    73: ("中雪", "snow"),
    75: ("大雪", "snow"),
    77: ("雪粒", "snow"),
    80: ("阵雨", "rain"),
    81: ("中阵雨", "rain"),
    82: ("强阵雨", "rain"),
    85: ("阵雪", "snow"),
    86: ("强阵雪", "snow"),
    95: ("雷阵雨", "thunder"),
    96: ("雷阵雨伴冰雹", "thunder"),
    99: ("强雷阵雨伴冰雹", "thunder"),
}

WEEKDAY_LABELS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _utcnow() -> datetime:
    return utcnow()


def weather_code_info(code: int | None) -> tuple[str, str]:
    return WEATHER_CODE_MAP.get(int(code or 0), ("多云", "cloud"))


def _icon_from_text(text: str) -> str:
    if "雷" in text:
        return "thunder"
    if "雪" in text:
        return "snow"
    if "雨" in text:
        return "rain"
    if "雾" in text or "霾" in text:
        return "fog"
    if "晴" in text:
        return "sun"
    return "cloud"


def _http_get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(timeout=6.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict):
        raise ValueError("天气服务返回格式异常")
    return data


def _fetch_open_meteo(location: WeatherLocation) -> dict[str, Any]:
    return _http_get_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,"
                "precipitation,weather_code,wind_speed_10m"
            ),
            "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code,uv_index",
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,precipitation_sum,uv_index_max,"
                "sunrise,sunset,wind_speed_10m_max"
            ),
            "timezone": "Asia/Shanghai",
            "forecast_days": FORECAST_DAYS,
            "past_days": 0,
        },
    )


def _fetch_qweather(location: WeatherLocation, key: str) -> dict[str, Any]:
    host = os.getenv("TEACHER_WORKBENCH_QWEATHER_HOST", "https://devapi.qweather.com").rstrip("/")
    query = {"location": f"{location.longitude:.3f},{location.latitude:.3f}", "key": key}
    return {
        "now": _http_get_json(f"{host}/v7/weather/now", query),
        "hourly": _http_get_json(f"{host}/v7/weather/24h", query),
        "daily": _http_get_json(f"{host}/v7/weather/7d", query),
        "warning": _http_get_json(f"{host}/v7/warning/now", query),
    }


def _normalize_open_meteo(raw: dict[str, Any], location: WeatherLocation) -> dict[str, Any]:
    current_raw = raw.get("current") or {}
    daily_raw = raw.get("daily") or {}
    hourly_raw = raw.get("hourly") or {}
    daily_times = daily_raw.get("time") or []
    today_code = int((daily_raw.get("weather_code") or [0])[0] or 0)
    today_label, today_icon = weather_code_info(today_code)
    current_code = int(current_raw.get("weather_code") or today_code)
    current_label, current_icon = weather_code_info(current_code)
    high = _float_or_none((daily_raw.get("temperature_2m_max") or [None])[0])
    low = _float_or_none((daily_raw.get("temperature_2m_min") or [None])[0])
    current = {
        "temperature": _float_or_none(current_raw.get("temperature_2m")),
        "apparent_temperature": _float_or_none(current_raw.get("apparent_temperature")),
        "humidity": _float_or_none(current_raw.get("relative_humidity_2m")),
        "precipitation": _float_or_none(current_raw.get("precipitation")) or 0.0,
        "weather_code": current_code,
        "weather_label": current_label,
        "icon": current_icon,
        "wind_speed": _float_or_none(current_raw.get("wind_speed_10m")),
        "is_day": bool(current_raw.get("is_day", 1)),
        "high": high,
        "low": low,
    }

    hourly_times = hourly_raw.get("time") or []
    hourly_temps = hourly_raw.get("temperature_2m") or []
    hourly_probs = hourly_raw.get("precipitation_probability") or []
    hourly_precs = hourly_raw.get("precipitation") or []
    hourly_codes = hourly_raw.get("weather_code") or []
    hourly_uv = hourly_raw.get("uv_index") or []
    start_index = 0
    current_time = str(current_raw.get("time") or "")
    if current_time and hourly_times:
        current_hour = current_time[:13]
        for index, stamp in enumerate(hourly_times):
            if str(stamp)[:13] >= current_hour:
                start_index = index
                break
    hourly: list[dict[str, Any]] = []
    for index in range(start_index, min(start_index + 24, len(hourly_times))):
        code = int(hourly_codes[index] or 0) if index < len(hourly_codes) else 0
        label, icon = weather_code_info(code)
        hourly.append(
            {
                "time": str(hourly_times[index]),
                "temperature": _float_or_none(hourly_temps[index]) if index < len(hourly_temps) else None,
                "precipitation_probability": _float_or_none(hourly_probs[index])
                if index < len(hourly_probs)
                else None,
                "precipitation": _float_or_none(hourly_precs[index]) if index < len(hourly_precs) else None,
                "uv_index": _float_or_none(hourly_uv[index]) if index < len(hourly_uv) else None,
                "weather_code": code,
                "weather_label": label,
                "icon": icon,
            }
        )

    daily: list[dict[str, Any]] = []
    for index, day_text in enumerate(daily_times[:FORECAST_DAYS]):
        day_code = int((daily_raw.get("weather_code") or [0] * FORECAST_DAYS)[index] or 0)
        label, icon = weather_code_info(day_code)
        day = date.fromisoformat(str(day_text))
        daily.append(
            {
                "date": day,
                "weekday": WEEKDAY_LABELS[day.weekday()],
                "weather_code": day_code,
                "weather_label": label,
                "icon": icon,
                "temp_max": _list_value(daily_raw.get("temperature_2m_max"), index),
                "temp_min": _list_value(daily_raw.get("temperature_2m_min"), index),
                "precipitation_probability": _list_value(
                    daily_raw.get("precipitation_probability_max"), index
                ),
                "precipitation_sum": _list_value(daily_raw.get("precipitation_sum"), index),
                "uv_index_max": _list_value(daily_raw.get("uv_index_max"), index),
                "sunrise": _list_value(daily_raw.get("sunrise"), index),
                "sunset": _list_value(daily_raw.get("sunset"), index),
                "wind_speed_max": _list_value(daily_raw.get("wind_speed_10m_max"), index),
            }
        )

    alerts = _build_alerts(current, hourly, daily)
    suggestions = _build_suggestions(alerts, current, daily)
    return {
        "current": current,
        "hourly": hourly,
        "daily": daily,
        "alerts": alerts,
        "suggestions": suggestions,
        "today_label": today_label,
        "today_icon": today_icon,
    }


def _normalize_qweather(raw: dict[str, Any], location: WeatherLocation) -> dict[str, Any]:
    now_raw = raw.get("now") or {}
    now_value = now_raw.get("now") or {}
    daily_list = ((raw.get("daily") or {}).get("daily")) or []
    hourly_list = ((raw.get("hourly") or {}).get("hourly")) or []
    warning_list = ((raw.get("warning") or {}).get("warning")) or []
    now_text = str(now_value.get("text") or "多云")
    now_icon = _icon_from_text(now_text)
    today = daily_list[0] if daily_list else {}
    current = {
        "temperature": _float_or_none(now_value.get("temp")),
        "apparent_temperature": _float_or_none(now_value.get("feelsLike")),
        "humidity": _float_or_none(now_value.get("humidity")),
        "precipitation": _float_or_none(now_value.get("precip")) or 0.0,
        "weather_code": None,
        "weather_label": now_text,
        "icon": now_icon,
        "wind_speed": _float_or_none(now_value.get("windSpeed")),
        "is_day": True,
        "high": _float_or_none(today.get("tempMax")),
        "low": _float_or_none(today.get("tempMin")),
    }
    hourly = []
    for item in hourly_list[:24]:
        text = str(item.get("text") or "")
        hourly.append(
            {
                "time": str(item.get("fxTime") or ""),
                "temperature": _float_or_none(item.get("temp")),
                "precipitation_probability": _float_or_none(item.get("pop")),
                "precipitation": _float_or_none(item.get("precip")),
                "uv_index": None,
                "weather_code": None,
                "weather_label": text,
                "icon": _icon_from_text(text),
            }
        )
    daily = []
    for item in daily_list[:FORECAST_DAYS]:
        day = date.fromisoformat(str(item.get("fxDate")))
        text = str(item.get("textDay") or "")
        daily.append(
            {
                "date": day,
                "weekday": WEEKDAY_LABELS[day.weekday()],
                "weather_code": None,
                "weather_label": text,
                "icon": _icon_from_text(text),
                "temp_max": _float_or_none(item.get("tempMax")),
                "temp_min": _float_or_none(item.get("tempMin")),
                "precipitation_probability": _float_or_none(item.get("pop")),
                "precipitation_sum": _float_or_none(item.get("precip")),
                "uv_index_max": _float_or_none(item.get("uvIndex")),
                "sunrise": item.get("sunrise"),
                "sunset": item.get("sunset"),
                "wind_speed_max": None,
            }
        )
    alerts = []
    for item in warning_list[:3]:
        title = str(item.get("title") or item.get("typeName") or "天气预警")
        text = str(item.get("text") or "")
        alerts.append(
            {
                "alert_type": "official_warning",
                "severity": "high",
                "title": title,
                "detail": text[:160],
                "suggestion": "请留意当地气象部门发布的预警信息。",
            }
        )
    alerts.extend(_build_alerts(current, hourly, daily))
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for alert in alerts:
        key = alert["alert_type"]
        if key in seen:
            continue
        seen.add(key)
        deduped.append(alert)
    suggestions = _build_suggestions(deduped, current, daily)
    return {
        "current": current,
        "hourly": hourly,
        "daily": daily,
        "alerts": deduped[:4],
        "suggestions": suggestions,
        "today_label": now_text,
        "today_icon": now_icon,
    }


def _float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _list_value(values: Any, index: int) -> Any:
    if not isinstance(values, list) or index >= len(values):
        return None
    return values[index]


def _build_alerts(
    current: dict[str, Any],
    hourly: list[dict[str, Any]],
    daily: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    next_hours = hourly[:12]
    max_rain_prob = max(
        (
            float(item.get("precipitation_probability") or 0)
            for item in next_hours
        ),
        default=0.0,
    )
    max_precip = max(
        (float(item.get("precipitation") or 0) for item in next_hours if item.get("precipitation") is not None),
        default=0.0,
    )
    if max_rain_prob >= 60 or max_precip >= 1.0:
        severity = "high" if max_rain_prob >= 85 or max_precip >= 10 else "normal"
        alerts.append(
            {
                "alert_type": "rain",
                "severity": severity,
                "title": "未来几小时可能有雨",
                "detail": f"未来 12 小时最高降雨概率约 {max_rain_prob:.0f}%。",
                "suggestion": "出门记得带伞，注意路面湿滑。",
            }
        )
    if len(daily) >= 2:
        today_max = _float_or_none(daily[0].get("temp_max"))
        tomorrow_max = _float_or_none(daily[1].get("temp_max"))
        today_min = _float_or_none(daily[0].get("temp_min"))
        tomorrow_min = _float_or_none(daily[1].get("temp_min"))
        max_drop = max(
            (today_max - tomorrow_max) if today_max is not None and tomorrow_max is not None else 0,
            (today_min - tomorrow_min) if today_min is not None and tomorrow_min is not None else 0,
        )
        if max_drop >= 6:
            alerts.append(
                {
                    "alert_type": "temp_drop",
                    "severity": "normal",
                    "title": "未来 24 小时明显降温",
                    "detail": f"最高或最低气温下降约 {max_drop:.0f}℃。",
                    "suggestion": "注意添衣保暖，早晚备一件外套。",
                }
            )
    today = daily[0] if daily else {}
    uv_max = _float_or_none(today.get("uv_index_max"))
    if uv_max is not None and uv_max >= 7:
        alerts.append(
            {
                "alert_type": "uv",
                "severity": "high" if uv_max >= 9 else "normal",
                "title": "紫外线较强",
                "detail": f"今日紫外线指数最高约 {uv_max:.0f}，外出注意防晒。",
                "suggestion": "涂抹防晒、戴帽子或避开正午暴晒。",
            }
        )
    high = _float_or_none(today.get("temp_max"))
    if high is not None and high >= 35:
        alerts.append(
            {
                "alert_type": "heat",
                "severity": "high",
                "title": "高温天气",
                "detail": f"今日最高气温约 {high:.0f}℃。",
                "suggestion": "注意防暑降温，及时补充水分。",
            }
        )
    low = _float_or_none(today.get("temp_min"))
    if low is not None and low <= 5:
        alerts.append(
            {
                "alert_type": "cold",
                "severity": "normal",
                "title": "气温较低",
                "detail": f"今日最低气温约 {low:.0f}℃。",
                "suggestion": "注意保暖，减少长时间户外停留。",
            }
        )
    wind_max = _float_or_none(today.get("wind_speed_max"))
    if wind_max is not None and wind_max >= 39:
        alerts.append(
            {
                "alert_type": "wind",
                "severity": "normal",
                "title": "风力较大",
                "detail": f"今日最大风速约 {wind_max:.0f} km/h。",
                "suggestion": "外出注意防风，收好阳台物品。",
            }
        )
    return alerts


def _build_suggestions(
    alerts: list[dict[str, Any]],
    current: dict[str, Any],
    daily: list[dict[str, Any]],
) -> list[str]:
    suggestions: list[str] = []
    alert_types = {item["alert_type"] for item in alerts}
    if "rain" in alert_types or "official_warning" in alert_types:
        suggestions.append("出门带伞，注意防雨防滑")
    if "temp_drop" in alert_types:
        suggestions.append("降温明显，记得加衣")
    if "uv" in alert_types:
        suggestions.append("紫外线较强，注意防晒")
    if "heat" in alert_types:
        suggestions.append("天气炎热，注意防暑补水")
    if "cold" in alert_types:
        suggestions.append("气温偏低，注意保暖")
    if "wind" in alert_types:
        suggestions.append("风力较大，注意防风")
    if daily:
        high = _float_or_none(daily[0].get("temp_max"))
        low = _float_or_none(daily[0].get("temp_min"))
        if high is not None and low is not None and high - low >= 10 and "temp_drop" not in alert_types:
            suggestions.append("昼夜温差较大，注意增减衣物")
    if not suggestions:
        suggestions.append("天气较平稳，记得适时补水")
    return suggestions[:4]


def _safe_error() -> str:
    return "网络不可用或天气服务超时"


def _fresh_weather(location: WeatherLocation) -> tuple[str, dict[str, Any]]:
    provider_pref = os.getenv("TEACHER_WORKBENCH_WEATHER_PROVIDER", "open-meteo").strip().lower()
    qweather_key = os.getenv("TEACHER_WORKBENCH_QWEATHER_KEY", "").strip()
    if provider_pref == "qweather" and qweather_key:
        try:
            raw = _fetch_qweather(location, qweather_key)
            return "qweather", _normalize_qweather(raw, location)
        except Exception:
            pass
    raw = _fetch_open_meteo(location)
    return "open-meteo", _normalize_open_meteo(raw, location)


def location_dict(location: WeatherLocation) -> dict[str, Any]:
    return {
        "id": location.id,
        "city_code": location.city_code,
        "city_name": location.city_name,
        "province": location.province,
        "latitude": location.latitude,
        "longitude": location.longitude,
        "is_default": location.is_default,
    }


def _preset(city_code: str) -> dict[str, Any] | None:
    for item in CITY_PRESETS:
        if item["city_code"] == city_code:
            return item
    return None


def _ensure_locations(db: Session, user: User) -> list[WeatherLocation]:
    locations = list(
        db.scalars(
            select(WeatherLocation)
            .where(WeatherLocation.owner_id == user.id)
            .order_by(WeatherLocation.created_at.asc())
        ).all()
    )
    if locations:
        if not any(item.is_default for item in locations):
            locations[0].is_default = True
            db.commit()
        return locations
    preset = CITY_PRESETS[0]
    location = WeatherLocation(
        owner_id=user.id,
        city_code=preset["city_code"],
        city_name=preset["city_name"],
        province=preset["province"],
        latitude=preset["latitude"],
        longitude=preset["longitude"],
        is_default=True,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return [location]


def list_locations(db: Session, user: User) -> dict[str, Any]:
    locations = _ensure_locations(db, user)
    default_id = next((item.id for item in locations if item.is_default), locations[0].id)
    return {
        "locations": [location_dict(item) for item in locations],
        "cities": [
            {
                "id": None,
                **preset,
                "is_default": preset["city_code"] == next(
                    (item.city_code for item in locations if item.id == default_id),
                    "",
                ),
                "is_user_location": any(item.city_code == preset["city_code"] for item in locations),
            }
            for preset in CITY_PRESETS
        ],
    }


def select_location(
    db: Session,
    user: User,
    *,
    city_code: str,
    set_default: bool = True,
) -> dict[str, Any]:
    preset = _preset(city_code)
    if preset is None:
        raise TodayError("暂不支持这个城市", 400)
    locations = _ensure_locations(db, user)
    location = next((item for item in locations if item.city_code == city_code), None)
    if location is None:
        location = WeatherLocation(
            owner_id=user.id,
            city_code=preset["city_code"],
            city_name=preset["city_name"],
            province=preset["province"],
            latitude=preset["latitude"],
            longitude=preset["longitude"],
            is_default=False,
        )
        db.add(location)
        db.flush()
    if set_default:
        for item in locations:
            item.is_default = item.id == location.id
        location.is_default = True
    elif not any(item.is_default for item in locations):
        location.is_default = True
    db.commit()
    db.refresh(location)
    return location_dict(location)


def delete_location(db: Session, user: User, location_id: str) -> dict[str, bool]:
    locations = _ensure_locations(db, user)
    if len(locations) <= 1:
        raise TodayError("至少保留一个城市", 400)
    target = next((item for item in locations if item.id == location_id), None)
    if target is None:
        raise TodayError("城市不存在", 404)
    was_default = target.is_default
    for cache in db.scalars(
        select(WeatherCache).where(WeatherCache.location_id == target.id)
    ).all():
        db.delete(cache)
    db.delete(target)
    db.flush()
    if was_default:
        remaining = [item for item in locations if item.id != target.id]
        if remaining:
            remaining[0].is_default = True
    db.commit()
    return {"ok": True}


def _default_location(
    db: Session,
    user: User,
    location_id: str | None = None,
) -> WeatherLocation:
    locations = _ensure_locations(db, user)
    if location_id:
        target = next((item for item in locations if item.id == location_id), None)
        if target is None:
            raise TodayError("城市不存在", 404)
        return target
    return next((item for item in locations if item.is_default), locations[0])


def _latest_cache(db: Session, location_id: str) -> WeatherCache | None:
    return db.scalars(
        select(WeatherCache)
        .where(WeatherCache.location_id == location_id)
        .order_by(WeatherCache.fetched_at.desc())
    ).first()


def _save_cache(
    db: Session,
    location: WeatherLocation,
    provider: str,
    payload: dict[str, Any],
    now: datetime,
) -> WeatherCache:
    for item in db.scalars(
        select(WeatherCache).where(WeatherCache.location_id == location.id)
    ).all():
        db.delete(item)
    cache = WeatherCache(
        location_id=location.id,
        provider=provider,
        fetched_at=now,
        expires_at=now + timedelta(minutes=CACHE_MINUTES),
        payload_json=json.dumps(payload, ensure_ascii=False, default=str),
    )
    db.add(cache)
    return cache


def _sync_weather_notifications(
    db: Session,
    user: User,
    payload: dict[str, Any],
    now: datetime,
) -> None:
    local_day = utc_to_local(now).date().isoformat()
    for alert in payload.get("alerts", [])[:4]:
        alert_type = str(alert.get("alert_type") or "weather")
        dedupe_key = f"weather:{alert_type}:{local_day}"
        notification_service.create_notification(
            db,
            owner_id=user.id,
            notify_type=f"weather_{alert_type}",
            title=f"天气提醒：{alert.get('title') or '注意天气变化'}",
            body=" ".join(
                part
                for part in (str(alert.get("detail") or ""), str(alert.get("suggestion") or ""))
                if part
            ),
            priority="high" if alert.get("severity") == "high" else "normal",
            source="weather",
            payload={"alert": alert, "city": payload.get("location_name", "")},
            dedupe_key=dedupe_key,
            now=now,
        )


def _build_overview(
    payload: dict[str, Any],
    location: WeatherLocation,
    *,
    provider: str,
    fetched_at: datetime | None,
    expires_at: datetime | None,
    is_stale: bool,
    cache_available: bool,
    error: str | None,
) -> dict[str, Any]:
    return {
        "available": True,
        "message": (
            "网络不可用，当前显示上次缓存的天气" if is_stale else "天气数据已更新"
        ),
        "location": location_dict(location),
        "provider": provider,
        "fetched_at": utc_to_local(fetched_at) if fetched_at else None,
        "expires_at": utc_to_local(expires_at) if expires_at else None,
        "is_stale": is_stale,
        "cache_available": cache_available,
        "current": payload.get("current"),
        "hourly": payload.get("hourly") or [],
        "daily": payload.get("daily") or [],
        "alerts": payload.get("alerts") or [],
        "suggestions": payload.get("suggestions") or [],
        "error": error,
    }


def get_weather_overview(
    db: Session,
    user: User,
    *,
    location_id: str | None = None,
    force: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or _utcnow()
    location = _default_location(db, user, location_id)
    cache = _latest_cache(db, location.id)
    if not force and cache is not None and cache.expires_at > now:
        payload = json.loads(cache.payload_json or "{}")
        payload["location_name"] = location.city_name
        return _build_overview(
            payload,
            location,
            provider=cache.provider,
            fetched_at=cache.fetched_at,
            expires_at=cache.expires_at,
            is_stale=False,
            cache_available=True,
            error=None,
        )
    try:
        provider, payload = _fresh_weather(location)
        payload["location_name"] = location.city_name
        cache_row = _save_cache(db, location, provider, payload, now)
        _sync_weather_notifications(db, user, payload, now)
        db.commit()
        db.refresh(cache_row)
        return _build_overview(
            payload,
            location,
            provider=provider,
            fetched_at=cache_row.fetched_at,
            expires_at=cache_row.expires_at,
            is_stale=False,
            cache_available=True,
            error=None,
        )
    except Exception:
        if cache is not None:
            payload = json.loads(cache.payload_json or "{}")
            payload["location_name"] = location.city_name
            return _build_overview(
                payload,
                location,
                provider=cache.provider,
                fetched_at=cache.fetched_at,
                expires_at=cache.expires_at,
                is_stale=True,
                cache_available=True,
                error=_safe_error(),
            )
        return {
            "available": False,
            "message": "天气暂时无法获取，请检查网络后重试",
            "location": location_dict(location),
            "provider": "open-meteo",
            "fetched_at": None,
            "expires_at": None,
            "is_stale": False,
            "cache_available": False,
            "current": None,
            "hourly": [],
            "daily": [],
            "alerts": [],
            "suggestions": [],
            "error": _safe_error(),
        }
