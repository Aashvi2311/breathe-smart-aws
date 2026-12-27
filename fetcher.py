import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3
import requests
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

NOIDA_LAT = 28.5355
NOIDA_LON = 77.3910

S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "http://localhost:4566").strip()
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "breath-smart-snapshots-noida")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "ap-south-1")
LATEST_KEY = "snapshots/latest.json"
FETCH_TIMEOUT = float(os.getenv("OPEN_METEO_TIMEOUT", "10"))

LOCAL_FALLBACK_PATH = Path(__file__).resolve().parent / "fallback_snapshot.json"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "900"))  # 15 minutes
_MEM_CACHE: dict[tuple[float, float, str, int], tuple[float, list[dict[str, Any]]]] = {}

_S3_CONFIG = Config(connect_timeout=3, read_timeout=5, retries={"max_attempts": 1})


def _get_s3_client():
    kwargs: dict[str, Any] = {
        "region_name": AWS_REGION,
        "config": _S3_CONFIG,
    }
    if S3_ENDPOINT_URL:
        kwargs["endpoint_url"] = S3_ENDPOINT_URL
        kwargs["aws_access_key_id"] = os.getenv("AWS_ACCESS_KEY_ID", "test")
        kwargs["aws_secret_access_key"] = os.getenv("AWS_SECRET_ACCESS_KEY", "test")
    elif os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"):
        kwargs["aws_access_key_id"] = os.getenv("AWS_ACCESS_KEY_ID")
        kwargs["aws_secret_access_key"] = os.getenv("AWS_SECRET_ACCESS_KEY")
    return boto3.client("s3", **kwargs)


def save_snapshot_to_s3(payload: list[dict[str, Any]], prefix: str = "snapshots") -> str | None:
    """Upload latest and timestamped JSON snapshots to S3/LocalStack."""
    body = json.dumps(payload, default=str).encode("utf-8")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%MZ")
    dated_key = f"{prefix}/{stamp}.json"
    latest_key = f"{prefix}/latest.json"

    try:
        s3 = _get_s3_client()
        s3.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=dated_key,
            Body=body,
            ContentType="application/json",
        )
        s3.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=latest_key,
            Body=body,
            ContentType="application/json",
        )
        return latest_key
    except (BotoCoreError, ClientError, OSError) as exc:
        print(f"[s3] snapshot upload skipped: {exc}")
        return None


def load_latest_snapshot_from_s3(key: str = LATEST_KEY) -> list[dict[str, Any]] | None:
    """Download the latest cached JSON snapshot from S3/LocalStack."""
    try:
        s3 = _get_s3_client()
        response = s3.get_object(Bucket=S3_BUCKET_NAME, Key=key)
        raw = response["Body"].read().decode("utf-8")
        data = json.loads(raw)
        return data if isinstance(data, list) else None
    except (BotoCoreError, ClientError, OSError, json.JSONDecodeError) as exc:
        print(f"[s3] snapshot fallback failed: {exc}")
        return None


def load_local_fallback_snapshot(path: Path = LOCAL_FALLBACK_PATH) -> list[dict[str, Any]] | None:
    """Load the committed static JSON snapshot when both live API and S3 are unavailable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[fallback] local file read failed: {exc}")
        return None


def _cache_key(kwargs: dict[str, Any]) -> tuple[float, float, str, int]:
    return (
        round(float(kwargs.get("lat", NOIDA_LAT)), 4),
        round(float(kwargs.get("lon", NOIDA_LON)), 4),
        str(kwargs.get("timezone", "Asia/Kolkata")),
        int(kwargs.get("forecast_days", 1)),
    )


def fetch_with_s3_cache(fetch_live_fn, *args, **kwargs) -> list[dict[str, Any]]:
    """Use memory cache -> live API (+ S3 save) -> S3 fallback -> local JSON fallback."""
    key = _cache_key(kwargs)
    now = time.monotonic()

    cached_entry = _MEM_CACHE.get(key)
    if cached_entry is not None:
        cached_ts, cached_data = cached_entry
        if (now - cached_ts) < CACHE_TTL_SECONDS:
            return cached_data

    try:
        data = fetch_live_fn(*args, **kwargs)
        if not data:
            raise ValueError("Open-Meteo returned empty hourly records")
        _MEM_CACHE[key] = (now, data)
        save_snapshot_to_s3(data)
        return data
    except Exception as exc:
        print(f"[fetcher] live fetch failed ({exc}), trying S3 snapshot fallback")
        s3_cached = load_latest_snapshot_from_s3()
        if s3_cached is not None:
            _MEM_CACHE[key] = (now, s3_cached)
            return s3_cached

        local_cached = load_local_fallback_snapshot()
        if local_cached is not None:
            print("[fallback] serving committed fallback_snapshot.json")
            _MEM_CACHE[key] = (now, local_cached)
            return local_cached

        raise


def _fetch_open_meteo_hourly(
    lat: float = NOIDA_LAT,
    lon: float = NOIDA_LON,
    timezone: str = "Asia/Kolkata",
    forecast_days: int = 1,
    timeout: float = FETCH_TIMEOUT,
) -> list[dict]:
    aq_url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    wx_url = "https://api.open-meteo.com/v1/forecast"

    aq_params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "us_aqi",
        "timezone": timezone,
        "forecast_days": forecast_days,
    }
    wx_params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "wind_speed_10m,rain,is_day",
        "timezone": timezone,
        "forecast_days": forecast_days,
    }

    aq_resp = requests.get(aq_url, params=aq_params, timeout=timeout)
    aq_resp.raise_for_status()
    aq_hourly = aq_resp.json().get("hourly", {})

    wx_resp = requests.get(wx_url, params=wx_params, timeout=timeout)
    wx_resp.raise_for_status()
    wx_hourly = wx_resp.json().get("hourly", {})

    wx_times = wx_hourly.get("time", [])
    wx_index = {ts: i for i, ts in enumerate(wx_times)}

    aq_times = aq_hourly.get("time", [])
    aq_aqi = aq_hourly.get("us_aqi", [])
    wx_wind = wx_hourly.get("wind_speed_10m", [])
    wx_rain = wx_hourly.get("rain", [])
    wx_day = wx_hourly.get("is_day", [])

    records = []
    for i, ts in enumerate(aq_times):
        aqi_val = aq_aqi[i] if i < len(aq_aqi) else None
        if aqi_val is None:
            continue

        w_idx = wx_index.get(ts)
        wind_val = wx_wind[w_idx] if w_idx is not None and w_idx < len(wx_wind) and wx_wind[w_idx] is not None else 0.0
        rain_val = wx_rain[w_idx] if w_idx is not None and w_idx < len(wx_rain) and wx_rain[w_idx] is not None else 0.0
        day_val = wx_day[w_idx] if w_idx is not None and w_idx < len(wx_day) and wx_day[w_idx] is not None else 1

        records.append({
            "time": ts[-5:],  # "HH:MM"
            "timestamp": ts,
            "us_aqi": float(aqi_val),
            "wind_kmh": float(wind_val),
            "rain_mm": float(rain_val),
            "is_daylight": bool(day_val),
        })

    return records


def fetch_hourly_data(
    lat: float = NOIDA_LAT,
    lon: float = NOIDA_LON,
    timezone: str = "Asia/Kolkata",
    forecast_days: int = 1,
    timeout: float = FETCH_TIMEOUT,
) -> list[dict]:
    """Public entrypoint kept compatible with api.py, backed by memory/S3/local snapshot cache."""
    return fetch_with_s3_cache(
        _fetch_open_meteo_hourly,
        lat=lat,
        lon=lon,
        timezone=timezone,
        forecast_days=forecast_days,
        timeout=timeout,
    )
