from pathlib import Path
import requests

NOIDA_LAT = 28.5355
NOIDA_LON = 77.3910


def fetch_hourly_data(
    lat: float = NOIDA_LAT,
    lon: float = NOIDA_LON,
    timezone: str = "Asia/Kolkata",
    forecast_days: int = 1,
    timeout: int = 10,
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