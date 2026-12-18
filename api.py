import json
import time
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from fetcher import fetch_hourly_data
from score import ACTIVITY_MULTIPLIER, PROFILE_CEILING, plan_outing, score_hours

BASE_DIR = Path(__file__).resolve().parent
SPOTS_PATH = BASE_DIR / "data" / "spots.json"
CACHE_TTL_SECONDS = 900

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
    return {**result, "all_hours": all_hours}


# Must stay after the /api routes so it doesn't shadow them.
app.mount("/", StaticFiles(directory=BASE_DIR / "web", html=True), name="web")
