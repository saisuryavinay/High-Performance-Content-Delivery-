# High-Performance Content Delivery API

A production-oriented content API optimized for CDN caching and low-latency global delivery.

## Features

- Asset upload with strong content-based ETags (SHA-256)
- Conditional GET and HEAD support using `If-None-Match` and `ETag`
- Immutable version publishing and public versioned delivery
- Private asset access via short-lived cryptographically secure tokens
- Granular cache headers for mutable/public, immutable/public, and private content
- Last-Modified header support
- CDN invalidation hook for mutable content updates
- Origin shielding using a shared CDN-origin secret header
- Object storage support (S3/MinIO or local backend for testing)

## Quick Start

1. Copy env file:

```bash
cp .env.example .env
```

2. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

3. Run locally:

```bash
uvicorn app.main:app --reload
```

4. Open docs:

- http://localhost:8000/docs

## Docker

```bash
docker-compose up --build
```

## Test

```bash
pytest -q
```

## Benchmark

```bash
python scripts/run_benchmark.py
```

The benchmark script prints JSON with `cache_hit_ratio` and latency statistics.
