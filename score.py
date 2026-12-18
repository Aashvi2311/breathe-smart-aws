ACTIVITY_MULTIPLIER = {
    "sit_park":0.9,
    "picnic":0.9,
    "yoga":1.0,
    "walk": 1.0,
    "shoot": 1.1,
    "brisk_walk": 1.25,
    "cycle": 1.4,
    "sports": 1.5,
    "run": 1.8,
    "jog": 1.8,
    "hiit_sprint": 2.0,
}

#Lower score is better

def compute_score(us_aqi,activity="walk",wind_kmh=0.0,rain_mm=0.0,safety_mode=False,is_daylight=True):
    base_score = float(us_aqi)
    mult = ACTIVITY_MULTIPLIER.get(activity,1.0)
    score = base_score*mult

    if wind_kmh>=10.0:
        score*=0.90
    if 0.0 < rain_mm <= 2.5:
        score*=0.85

    if rain_mm>2.5:
        score+=40.0
    if safety_mode and not is_daylight:
        score+=60.0

    return round(score,2)

def score_hours(
    hourly_records,
    activity="walk",
    safety_mode=False,
):
    scored = []
    for row in hourly_records:
        exposure_score = compute_score(
            us_aqi=row["us_aqi"],
            activity=activity,
            wind_kmh=row.get("wind_kmh", 0.0),
            rain_mm=row.get("rain_mm", 0.0),
            safety_mode=safety_mode,
            is_daylight=row.get("is_daylight", True),
        )
        scored.append({**row, "exposure_score": exposure_score})
    return scored

"""Testing 1
if __name__ == "__main__":
    sample_hours = [
        {"time": "06:00", "us_aqi": 120, "wind_kmh": 12, "rain_mm": 0, "is_daylight": False},
        {"time": "08:00", "us_aqi": 95, "wind_kmh": 6, "rain_mm": 0, "is_daylight": True},
        {"time": "17:00", "us_aqi": 110, "wind_kmh": 8, "rain_mm": 1.2, "is_daylight": True},
        {"time": "20:00", "us_aqi": 140, "wind_kmh": 5, "rain_mm": 3.5, "is_daylight": False},
    ]

    for row in score_hours(sample_hours, activity="run", safety_mode=True):
        print(row["time"], "->", row["exposure_score"])
"""

PROFILE_CEILING = {
    "lung_problem":90,
    "heart_disease":100,
    "asthma":100,
    "child":120,
    "elderly":130,
    "diabetes":130,
    "pregnant":110,
    "normal":180
}

def ceiling(scored,profile="normal"):
    limit = PROFILE_CEILING.get(profile,180)
    safe_hours = []
    for row in scored:
        if(row['exposure_score']<=limit):
            safe = True
            safe_hours.append({**row,"safe":safe})

    safe_hours.sort(key=lambda r: r['exposure_score'])
    return safe_hours

def safe_hours_list(scored,profile="normal"):
    limit = PROFILE_CEILING.get(profile,180)
    safe_hours = ceiling(scored,profile)

    if (len(safe_hours)==0):

        least_bad = min(scored, key=lambda r: r["exposure_score"]) if scored else None
        return {
            "ceiling": limit,
            "safe_hours": [],
            "indoor_fallback": True,
            "message": f"No safe outdoor hours for profile '{profile}' (limit: {limit}). Switch to an indoor activity today.",
            "least_bad_hour": least_bad,
        }
    
    return {
        "ceiling": limit,
        "safe_hours": safe_hours,
        "indoor_fallback": False,
        "message": f"Found {len(safe_hours)} safe hour(s) for profile '{profile}'.",
        "least_bad_hour": None,
    }

"""Testing 2

if __name__ == "__main__":
    sample_hours = [
        {"time": "06:00", "us_aqi": 120, "wind_kmh": 12, "rain_mm": 0, "is_daylight": False},
        {"time": "08:00", "us_aqi": 95, "wind_kmh": 6, "rain_mm": 0, "is_daylight": True},
        {"time": "17:00", "us_aqi": 110, "wind_kmh": 8, "rain_mm": 1.2, "is_daylight": True},
        {"time": "20:00", "us_aqi": 140, "wind_kmh": 5, "rain_mm": 3.5, "is_daylight": False},
    ]

    print("--- Test 1: Normal profile, walking ---")
    scored = score_hours(sample_hours, activity="walk", safety_mode=True)
    result = safe_hours_list(scored, profile="normal")
    print(result["message"])
    for h in result["safe_hours"]:
        print(f"  {h['time']} -> score: {h['exposure_score']}")

    print("\n--- Test 2: Asthma profile, running (should trigger fallback) ---")
    scored_run = score_hours(sample_hours, activity="run", safety_mode=True)
    result_run = safe_hours_list(scored_run, profile="asthma")
    print("indoor_fallback:", result_run["indoor_fallback"])
    print(result_run["message"])
    if result_run["least_bad_hour"]:
        lb = result_run["least_bad_hour"]
        print(f"  Least bad hour: {lb['time']} -> score: {lb['exposure_score']}")

"""

def rank_spots(spots,activity="walk",safety_mode=True,is_daylight=True):
    ranked_spots = []

    for row in spots:
        road_penalty = (1 - min(row['road_buffer_m'],300)/300) * 10
        green_penalty = 10 - row['green_score']

        safety_penalty=0
        activity_penalty=0

        if (safety_mode and not is_daylight):
            safety_penalty = 10 - row['safety_score']

        if (activity not in row['best_for']):
            activity_penalty = 50

        spot_score = round(
            road_penalty + green_penalty + safety_penalty + activity_penalty, 2
        )

        ranked_spots.append({**row,"spot_score":spot_score})

    ranked_spots.sort(key=lambda r: r['spot_score'])

    return ranked_spots

"""Testing 3

import json
from pathlib import Path

if __name__ == "__main__":
    spots_path = Path(__file__).resolve().parent / "data" / "spots.json"
    with spots_path.open("r", encoding="utf-8") as f:
        spots = json.load(f)

    # If your JSON is wrapped in a key like {"spots": [...]}, unwrap it:
    if isinstance(spots, dict) and "spots" in spots:
        spots = spots["spots"]

    ranked = rank_spots(spots, activity="cycle", safety_mode=True, is_daylight=True)

    for idx, park in enumerate(ranked, start=1):
        name = park.get("name") or park.get("park_name") or f"Spot {idx}"
        print(f"{idx}. {name} -> spot_score: {park['spot_score']}")

"""

from fetcher import fetch_hourly_data

def plan_outing(
    spots,
    hourly_records=None,
    profile="normal",
    activity="walk",
    safety_mode=True,
    is_daylight=True,
):
    if hourly_records is None:
        hourly_records = fetch_hourly_data()

    hours_scored = score_hours(hourly_records, activity, safety_mode)
    hours_plan = safe_hours_list(hours_scored, profile)

    if hours_plan["indoor_fallback"]:
        ranked_spots = []
    else:
        best_hour = hours_plan["safe_hours"][0]
        effective_daylight = best_hour.get("is_daylight", is_daylight)
        ranked_spots = rank_spots(
            spots,
            activity=activity,
            safety_mode=safety_mode,
            is_daylight=effective_daylight,
        )

    return {
        **hours_plan,
        "ranked_spots": ranked_spots,
    }
