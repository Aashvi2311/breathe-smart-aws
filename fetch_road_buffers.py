import json
import math
import requests

OVERPASS_URLS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]

HEADERS = {
    "User-Agent": "BreatheSmartHackathon/1.0 (student project)",
    "Accept": "application/json",
}


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def fetch_all_major_road_points(spots, pad_deg=0.015):
    """Fetch all major roads around all spots in ONE Overpass request."""
    south = min(s["lat"] for s in spots) - pad_deg
    north = max(s["lat"] for s in spots) + pad_deg
    west = min(s["lon"] for s in spots) - pad_deg
    east = max(s["lon"] for s in spots) + pad_deg

    query = f"""
    [out:json][timeout:60];
    way["highway"~"^(motorway|trunk|primary|secondary)$"]({south},{west},{north},{east});
    out geom;
    """

    for url in OVERPASS_URLS:
        try:
            print(f"Querying {url} ...")
            resp = requests.post(url, data={"data": query}, headers=HEADERS, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            points = [
                (pt["lat"], pt["lon"])
                for el in data.get("elements", [])
                for pt in el.get("geometry", [])
            ]
            if points:
                print(f"Fetched {len(points)} road geometry points.")
                return points
        except Exception as e:
            print(f"Failed on {url}: {e}")

    raise RuntimeError("All Overpass mirrors failed. Try again in a minute.")


def main():
    with open("spots_raw.json", "r", encoding="utf-8") as f:
        spots = json.load(f)

    road_points = fetch_all_major_road_points(spots)

    updated_spots = []
    for spot in spots:
        min_dist = min(
            haversine_m(spot["lat"], spot["lon"], rlat, rlon)
            for rlat, rlon in road_points
        )
        buffer_m = round(min_dist)
        enriched = {**spot, "road_buffer_m": buffer_m}
        updated_spots.append(enriched)
        print(f"{spot['name']} -> road_buffer_m: {buffer_m}m")

    with open("data/spots.json", "w", encoding="utf-8") as f:
        json.dump(updated_spots, f, indent=2)

    print("Saved data/spots.json")


if __name__ == "__main__":
    main()