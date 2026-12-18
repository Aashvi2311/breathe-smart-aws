import json
from pathlib import Path

from fetcher import fetch_hourly_data
from score import plan_outing


def load_spots(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["spots"] if isinstance(data, dict) and "spots" in data else data


def main() -> None:
    root = Path(__file__).resolve().parent
    spots = load_spots(root / "data" / "spots.json")

    # 1. Verify live Open-Meteo fetch + schema contract
    hourly = fetch_hourly_data()
    assert len(hourly) > 0, "fetch_hourly_data() returned no rows"
    required_keys = {"time", "us_aqi", "wind_kmh", "rain_mm", "is_daylight"}
    missing = required_keys - set(hourly[0].keys())
    assert not missing, f"Missing keys in fetched record: {missing}"
    print(f"Fetched {len(hourly)} hourly rows. Sample: {hourly[0]}")

    # 2. Live end-to-end run (normal profile, walk)
    live_plan = plan_outing(
        spots=spots,
        hourly_records=None,  # forces live fetcher path
        profile="normal",
        activity="walk",
        safety_mode=True,
    )
    print("\n--- Live Plan (normal, walk) ---")
    print(live_plan["message"])
    print("indoor_fallback:", live_plan["indoor_fallback"])
    if not live_plan["indoor_fallback"]:
        best_hour = live_plan["safe_hours"][0]
        print(f"Best hour: {best_hour['time']} (score={best_hour['exposure_score']})")
        for idx, park in enumerate(live_plan["ranked_spots"][:3], start=1):
            name = park.get("name") or park.get("park_name") or f"Spot {idx}"
            print(f"  {idx}. {name} -> spot_score={park['spot_score']}")
    elif live_plan["least_bad_hour"]:
        lb = live_plan["least_bad_hour"]
        print(f"Least bad hour: {lb['time']} (score={lb['exposure_score']})")

    # 3. Deterministic indoor-fallback check (high-AQI synthetic data)
    smog_hours = [
        {"time": "07:00", "us_aqi": 320, "wind_kmh": 3, "rain_mm": 0, "is_daylight": True},
        {"time": "21:00", "us_aqi": 410, "wind_kmh": 2, "rain_mm": 0, "is_daylight": False},
    ]
    fallback_plan = plan_outing(
        spots=spots,
        hourly_records=smog_hours,
        profile="asthma",
        activity="run",
        safety_mode=True,
    )
    assert fallback_plan["indoor_fallback"] is True
    assert fallback_plan["ranked_spots"] == []
    assert fallback_plan["least_bad_hour"] is not None
    print("\n--- Fallback Check Passed ---")
    print(fallback_plan["message"])
    lb = fallback_plan["least_bad_hour"]
    print(f"Least bad hour: {lb['time']} -> score: {lb['exposure_score']}")


if __name__ == "__main__":
    main()