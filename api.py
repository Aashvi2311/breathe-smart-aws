import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from fetcher import fetch_hourly_data
from score import ACTIVITY_MULTIPLIER, PROFILE_CEILING, plan_outing, score_hours

BASE_DIR = Path(__file__).resolve().parent
SPOTS_PATH = BASE_DIR / "data" / "spots.json"
CACHE_TTL_SECONDS = 900
TOP_N = 5
# Fixed UTC+05:30 offset: avoids needing the tz database (e.g. on Windows).
IST = timezone(timedelta(hours=5, minutes=30))

app = FastAPI(title="Breath Smart API")

_cache = {"records": None, "fetched_at": 0.0}


def load_spots() -> list[dict]:
    data = json.loads(SPOTS_PATH.read_text(encoding="utf-8"))
    return data["spots"] if isinstance(data, dict) and "spots" in data else data


def get_hourly(refresh: bool) -> list[dict]:
    fresh = (
        _cache["records"] is not None
        and (time.time() - _cache["fetched_at"]) < CACHE_TTL_SECONDS
    )
    if refresh or not fresh:
        _cache["records"] = fetch_hourly_data()
        _cache["fetched_at"] = time.time()
    return _cache["records"]


def upcoming_hours(all_hours: list[dict], now_ist: datetime) -> list[dict]:
    """Current hour and later (IST). Falls back to every hour if none match."""
    hour_start = now_ist.replace(minute=0, second=0, microsecond=0, tzinfo=None)
    upcoming = []
    for h in all_hours:
        try:
            ts = datetime.fromisoformat(h["timestamp"])
        except (KeyError, TypeError, ValueError):
            continue
        if ts.tzinfo is not None:
            ts = ts.astimezone(IST).replace(tzinfo=None)
        if ts >= hour_start:
            upcoming.append(h)
    return upcoming or all_hours


@app.get("/api/meta")
def meta():
    return {"profiles": PROFILE_CEILING, "activities": list(ACTIVITY_MULTIPLIER.keys())}


@app.get("/api/plan")
def plan(
    profile: str = "normal",
    activity: str = "walk",
    safety_mode: bool = True,
    refresh: bool = Query(False),
):
    try:
        hourly_records = get_hourly(refresh)
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"error": "Open-Meteo is temporarily unavailable. Please try again."},
        )

    all_hours = score_hours(hourly_records, activity=activity, safety_mode=safety_mode)
    result = plan_outing(
        load_spots(),
        hourly_records=hourly_records,
        profile=profile,
        activity=activity,
        safety_mode=safety_mode,
    )

    now_ist = datetime.now(IST)
    ranked_upcoming = sorted(
        upcoming_hours(all_hours, now_ist),
        key=lambda h: (h["exposure_score"], h["us_aqi"], h["time"]),
    )
    top_hours = [
        {**h, "within_ceiling": h["exposure_score"] <= result["ceiling"]}
        for h in ranked_upcoming[:TOP_N]
    ]

    return {
        **result,
        "all_hours": all_hours,
        "top_hours": top_hours,
        "as_of_ist": now_ist.isoformat(timespec="minutes"),
    }


# Must stay after the /api routes so it doesn't shadow them.
app.mount("/", StaticFiles(directory=BASE_DIR / "web", html=True), name="web")
