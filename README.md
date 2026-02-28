# High-Performance Content Delivery API

A production-grade FastAPI service for asset upload, versioning, secure private access, and CDN-optimized delivery with HTTP caching.

## What this project implements

- Strong ETags (SHA-256 content hash) on upload/publish
- Conditional requests (`If-None-Match`) returning `304 Not Modified`
- Correct cache policy per content type:
  - Public immutable versions: `public, max-age=31536000, immutable`
  - Public mutable assets: `public, s-maxage=3600, max-age=60`
  - Private assets: `private, no-store, no-cache, must-revalidate`
- `Last-Modified` on content responses
- Immutable version publishing (`/assets/{id}/publish`)
- Short-lived cryptographically secure private access tokens
- CDN invalidation hook for mutable asset URLs
- Optional origin shielding with `x-cdn-origin-secret`

## Repository layout

- `app/` API source code
- `tests/` unit + integration tests
- `scripts/run_benchmark.py` benchmark script
- `openapi.yaml` API specification file
- `ARCHITECTURE.md` architecture flow + diagram
- `PERFORMANCE.md` benchmark report
- `submission.yml` evaluator commands

## Prerequisites

- Python 3.12+

## Environment variables

Create `.env` (copy from `.env.example`) and set:

- `APP_NAME`
- `API_PREFIX`
- `DATABASE_URL` (e.g., `sqlite:///./content_delivery.db` or Postgres DSN)
- `STORAGE_BACKEND` (`local` or `s3`)
- `LOCAL_STORAGE_ROOT` (required for local backend)
- `S3_ENDPOINT_URL`
- `S3_REGION`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_BUCKET`
- `S3_SECURE`
- `CDN_PROVIDER` (`none`, `cloudflare`, `fastly`)
- `CDN_API_BASE_URL`
- `CDN_API_TOKEN`
- `PUBLIC_BASE_URL`
- `ACCESS_TOKEN_TTL_SECONDS`
- `ENFORCE_CDN_ORIGIN_SHIELD` (`true`/`false`)
- `CDN_ORIGIN_SECRET`

## Local setup

```bash
python -m pip install -r requirements.txt
```

Run app:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open interactive docs:

- http://localhost:8000/docs

## Run tests

```bash
python -m pytest -q
```

## Run benchmark

```bash
python scripts/run_benchmark.py
```

The benchmark runs in-process and prints JSON metrics including hit ratio and latency.
