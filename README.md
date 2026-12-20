# Breathe Smart

- **Demo Video:** https://youtu.be/rs8JktPNtsk
- **Live demo:** https://breathe-smart-aws.onrender.com/
- The hosted demo runs without the S3 cache. Caching and offline fallback are demonstrated locally (see below).

Breathe Smart is an air quality and outdoor activity planner built for Noida. While tackling air pollution is critical, people cannot simply stop going outside. Many daily routines, errands, and activities are only possible outdoors. Breathe Smart helps you make the safest choice for the trips you have to take.

## Problem Statement

Most air quality apps only give a single daily AQI number and tell you to stay indoors. That is not realistic, because people still need to step outside for activities that can only happen outdoors. In cities like Noida, pollution levels shift hour by hour and vary sharply between busy roads and greener pockets. On top of air quality, choosing *when* and *where* to go out also depends on personal safety, especially safe hours and well-lit areas for women, which standard AQI apps completely ignore. Meanwhile, live weather apps can also fail when external APIs rate-limit, lag, or go offline.

## Solution

Breathe Smart recommends the **best possible time window** and **safest nearby locations** for going outside by combining:
- **Hourly Air Quality & Weather:** Tracks US AQI, wind speed, rain, and daylight hour by hour to suggest lower-exposure times instead of just a daily average.
- **Safety for Women & Well-Lit Areas:** Factors in safe daylight/active hours and prioritizes well-lit locations.
- **Greenery & Distance from Road Pollution:** Ranks outdoor spots (`spots.json`) that have more greenery and sit farther away from heavy traffic and road emissions using Overpass API proximity buffers.
- **Resilient S3 Snapshot Caching:** Wraps live API fetches with S3 caching (tested on LocalStack) so the app gracefully falls back to the latest 24-hour snapshot instead of crashing when live fetches fail.

## Features

- **Hourly Air Quality & Weather Fetching (`fetcher.py`):** Pulls hourly US AQI, wind speed, rain, and daylight data from the Open-Meteo APIs for Noida (`28.5355, 77.3910`).
- **S3 Snapshot Caching & Offline Fallback:** Wraps live fetches with `fetch_with_s3_cache` using `boto3` and S3 (`breath-smart-snapshots-noida`). Every successful fetch saves both a timestamped snapshot and `snapshots/latest.json`. If the live API fails or times out, it automatically falls back to the latest cached snapshot.
- **Activity-Adjusted Exposure & Safety Scoring:** Scores hourly conditions against user profile ceilings, safe hours, and daylight, and ranks outdoor locations (`spots.json`) based on road distance, greenery, lighting/safety, and activity suitability.
- **Road Proximity Buffers:** Uses Overpass API data (`fetch_road_buffers.py`) to penalize spots close to heavy road pollution.
- **Web Interface:** FastAPI/Uvicorn backend (`api.py`) paired with a lightweight HTML/CSS/JavaScript frontend.

## Tech Stack

- **Backend:** Python, FastAPI / Uvicorn, `requests`, `boto3`
- **Frontend:** HTML, CSS, JavaScript
- **APIs & Services:** Open-Meteo (Air Quality & Weather), Overpass API, Amazon S3 API (via LocalStack)

## AWS Integration (Amazon S3, tested on LocalStack)

Breathe Smart uses the Amazon S3 API to cache data snapshots, so the app keeps working when the live weather and air-quality API is slow or down.

> **Note:** The S3 layer runs against **LocalStack**, an open-source AWS emulator, in Docker. No resources are deployed in a live AWS account. The code uses the standard S3 API through `boto3`, so it can point at real Amazon S3 by changing configuration only.

### What it does
- **Every successful live fetch** saves two objects to the bucket `breath-smart-snapshots-noida` (region `ap-south-1`):
  - `snapshots/YYYY-MM-DDTHH-MMZ.json`, a timestamped snapshot (minute precision) for history
  - `snapshots/latest.json`, the most recent snapshot
- **If the live API fails or times out**, the backend reads `snapshots/latest.json` and serves the cached 24-hour data instead of crashing.
- S3 calls use `boto3` (`put_object` / `get_object`) with `ClientError` / `BotoCoreError` handling. The bucket must already exist, because the code does not create it.

### Architecture
```text
Open-Meteo API ──► FastAPI backend ──► scoring + recommendations ──► user
                        │  ▲
          put_object    │  │   get_object (fallback)
                        ▼  │
              S3 (LocalStack, ap-south-1)
```

### Hosted demo vs local
The `S3_ENDPOINT_URL` setting defaults to `http://localhost:4566`, which doesn't exist on the hosted Render service. There, snapshot uploads are skipped and the S3 fallback is unavailable, so the app serves live Open-Meteo data only. The full cache and offline fallback run locally with LocalStack.

### Switching to real Amazon S3
1. Point `S3_ENDPOINT_URL` at real S3 (or remove the override in `fetcher.py`).
2. Provide real credentials (environment variables or an IAM role) instead of the dummy `test` credentials used locally.
3. Create `breath-smart-snapshots-noida` in `ap-south-1` (this region needs `LocationConstraint='ap-south-1'`).
4. Keep the same `snapshots/` keys. No scoring or API changes are needed.

### Why LocalStack
It lets the S3 caching and fallback logic be built and tested without cloud billing or account setup, while keeping the code compatible with the real S3 API.

## Project Structure

```text
Breathe-Smart/
│
├── data/
│   └── spots.json              # Outdoor location metadata
│
├── web/
│   ├── img/                    # Website images and assets
│   ├── app.js                  # Main frontend logic
│   ├── home.js                 # Homepage functionality
│   ├── index.html              # Main homepage
│   ├── planner.html            # Outdoor activity planner
│   └── styles.css              # Frontend styling
│
├── api.py                      # FastAPI backend
├── fetch_road_buffers.py       # Road proximity data via Overpass API
├── fetcher.py                  # Open-Meteo fetching and S3 caching
├── requirements.txt            # Python dependencies
├── score.py                    # Activity and location scoring logic
├── spots_raw.json              # Raw outdoor location data
└── test.py                     # Testing scripts
```

## Prerequisites

- Python 3.13+
- Docker Desktop (for running LocalStack S3)
- AWS CLI (only to create the bucket)
- Python packages: `requests`, `boto3`, `fastapi`, `uvicorn`

## Setup & Running Locally

### 1. Start LocalStack (S3)
Make sure Docker Desktop is running, then start LocalStack (or verify that it's healthy on port `4566`):

```bash
docker run -d --name localstack -p 4566:4566 localstack/localstack
docker ps --filter "name=localstack"
```

### 2. Create the bucket
The app expects the bucket to exist already:

```bash
AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=ap-south-1 \
  aws --endpoint-url=http://localhost:4566 s3 mb s3://breath-smart-snapshots-noida
```

### 3. Run the App
```bash
uvicorn api:app --reload
```

Keep the terminal running and open the local URL printed by Uvicorn in your browser.

## Verifying S3 Caching & Offline Fallback

### Test Live Fetch & S3 Upload
```bash
python3 -c 'import boto3, fetcher; rows = fetcher.fetch_hourly_data(); print("rows:", len(rows)); s3 = boto3.client("s3", endpoint_url="http://localhost:4566", region_name="ap-south-1", aws_access_key_id="test", aws_secret_access_key="test"); print([o["Key"] for o in s3.list_objects_v2(Bucket="breath-smart-snapshots-noida").get("Contents", [])])'
```

### Test Offline Fallback
Force the live Open-Meteo request to time out immediately so the app serves `snapshots/latest.json` from LocalStack:

```bash
OPEN_METEO_TIMEOUT=0.001 uvicorn api:app --reload
```

You should see `[fetcher] live fetch failed (...), trying S3 snapshot fallback` in the terminal, and the UI will continue rendering the 24 cached hourly records. Press `Ctrl + C` and restart with `uvicorn api:app --reload` to return to normal mode.

## Roadmap

- Deploy snapshot caching to production AWS S3.
- Add a subtle UI indicator showing when cached snapshot data is being served.
- Expand location, greenery, lighting, and road-buffer coverage to additional cities.
