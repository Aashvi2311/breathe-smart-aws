# Breath Smart

Breath Smart is an air quality and outdoor activity planner built for Noida. While tackling air pollution is critical, people cannot simply stop going outside—many daily routines, errands, and activities are only possible outdoors. Breath Smart helps you make the safest choice for the trips you have to take.

## Problem Statement

Most air quality apps only give a single daily AQI number and tell you to stay indoors. That is not realistic—people still need to step outside for activities that can only happen outdoors. In cities like Noida, pollution levels shift hour by hour and vary sharply between busy roads and greener pockets. On top of air quality, choosing *when* and *where* to go out also depends on personal safety—especially safe hours and well-lit areas for women—which standard AQI apps completely ignore. Meanwhile, live weather apps can also fail when external APIs rate-limit, lag, or go offline.

## Solution

Breath Smart recommends the **best possible time window** and **safest nearby locations** for going outside by combining:
- **Hourly Air Quality & Weather:** Tracks US AQI, wind speed, rain, and daylight hour by hour to suggest lower-exposure times instead of just a daily average.
- **Safety for Women & Well-Lit Areas:** Factors in safe daylight/active hours and prioritizes well-lit locations.
- **Greenery & Distance from Road Pollution:** Ranks outdoor spots (`spots.json`) that have more greenery and sit farther away from heavy traffic and road emissions using Overpass API proximity buffers.
- **Resilient S3 Snapshot Caching:** Wraps live API fetches with LocalStack S3 caching so the app gracefully falls back to the latest 24-hour snapshot instead of crashing when live fetches fail.

## Features

- **Hourly Air Quality & Weather Fetching (`fetcher.py`):** Pulls hourly US AQI, wind speed, rain, and daylight data from the Open-Meteo APIs for Noida (`28.5355, 77.3910`).
- **S3 Snapshot Caching & Offline Fallback:** Wraps live fetches with `fetch_with_s3_cache` using `boto3` and LocalStack S3 (`breath-smart-snapshots-noida`). Every successful fetch saves both a timestamped snapshot and `snapshots/latest.json`. If the live API fails or times out, it automatically falls back to the latest cached snapshot.
- **Activity-Adjusted Exposure & Safety Scoring:** Scores hourly conditions against user profile ceilings, safe hours, and daylight, and ranks outdoor locations (`spots.json`) based on road distance, greenery, lighting/safety, and activity suitability.
- **Road Proximity Buffers:** Uses Overpass API data (`fetch_road_buffers.py`) to penalize spots close to heavy road pollution.
- **Web Interface:** FastAPI/Uvicorn backend (`api.py`) paired with a lightweight HTML/CSS frontend.

## Tech Stack

- **Backend:** Python, FastAPI / Uvicorn, `requests`, `boto3`
- **Frontend:** HTML, CSS
- **APIs & Services:** Open-Meteo (Air Quality & Weather), Overpass API, LocalStack (local S3 emulation)

## Project Structure

.
├── api.py                  # Backend API serving hourly scores and rankings
├── fetcher.py              # Open-Meteo fetcher wrapped with S3 snapshot caching
├── fetch_road_buffers.py   # Fetches road proximity data via Overpass API
├── spots.json              # Outdoor location metadata (greenery, lighting/safety, suitability)
└── ...                     # HTML/CSS frontend assets

## Prerequisites

- Python 3.13+
- Docker Desktop (for running LocalStack S3)
- Python packages: `requests`, `boto3`, `fastapi`, `uvicorn`

## Setup & Running Locally

### 1. Start LocalStack (S3)
Make sure Docker Desktop is running, then verify the LocalStack container is healthy on port `4566`:

docker ps --filter "name=localstack"

### 2. Environment Variables (Optional)
`fetcher.py` includes sensible defaults for local development, which you can override via environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `S3_ENDPOINT_URL` | `http://localhost:4566` | LocalStack or AWS S3 endpoint |
| `S3_BUCKET_NAME` | `breath-smart-snapshots-noida` | S3 bucket for JSON snapshots |
| `AWS_DEFAULT_REGION` | `ap-south-1` | AWS region |
| `AWS_ACCESS_KEY_ID` | `test` | Dummy credential for LocalStack |
| `AWS_SECRET_ACCESS_KEY` | `test` | Dummy credential for LocalStack |
| `OPEN_METEO_TIMEOUT` | `10` | Timeout (seconds) for live Open-Meteo requests |

### 3. Run the App
Start the backend server with Uvicorn:

uvicorn api:app --reload

Keep the terminal running and open your HTML/CSS frontend (or the local URL printed by Uvicorn) in your browser.

## Verifying S3 Caching & Offline Fallback

### Test Live Fetch & S3 Upload
python3 -c 'import boto3, fetcher; rows = fetcher.fetch_hourly_data(); print("rows:", len(rows)); s3 = boto3.client("s3", endpoint_url="http://localhost:4566", region_name="ap-south-1", aws_access_key_id="test", aws_secret_access_key="test"); print([o["Key"] for o in s3.list_objects_v2(Bucket="breath-smart-snapshots-noida").get("Contents", [])])'

### Test Offline Fallback
Force the live Open-Meteo request to time out immediately so the app serves `snapshots/latest.json` from LocalStack:

OPEN_METEO_TIMEOUT=0.001 uvicorn api:app --reload

You should see `[fetcher] live fetch failed (...), trying S3 snapshot fallback` in the terminal, and the UI will continue rendering the 24 cached hourly records. Press `Ctrl + C` and restart with `uvicorn api:app --reload` to return to normal mode.

## Roadmap

- Deploy snapshot caching to production AWS S3.
- Add a subtle UI indicator showing when cached snapshot data is being served.
- Expand location, greenery, lighting, and road-buffer coverage to additional cities.
