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
            

