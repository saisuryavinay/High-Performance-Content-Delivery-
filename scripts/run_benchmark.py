from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


ROUNDS = int(os.getenv('BENCHMARK_ROUNDS', '200'))


@dataclass
class BenchResult:
    total_requests: int
    hits: int
    misses: int
    avg_latency_ms: float
    p95_latency_ms: float
    origin_200_responses: int
    origin_304_responses: int

    @property
    def hit_ratio(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.hits / self.total_requests


def upload_sample_asset(client: TestClient) -> tuple[str, str]:
    payload = b'benchmark-content-v1'
    files = {'file': ('bench.txt', payload, 'text/plain')}
    response = client.post('/assets/upload', files=files)
    response.raise_for_status()
    data = response.json()
    return data['asset']['id'], data['asset']['etag']


def run_public_cache_simulation(client: TestClient, asset_id: str, etag: str) -> BenchResult:
    latencies = []
    hits = 0
    misses = 0
    origin_200 = 0
    origin_304 = 0

    warmup = client.get(f'/assets/{asset_id}/download')
    warmup.raise_for_status()
    origin_200 += 1

    headers = {'If-None-Match': f'"{etag}"'}
    for _ in range(ROUNDS):
        start = time.perf_counter()
        response = client.get(f'/assets/{asset_id}/download', headers=headers)
        end = time.perf_counter()
        latency_ms = (end - start) * 1000.0
        latencies.append(latency_ms)

        if response.status_code == 304:
            hits += 1
            origin_304 += 1
        elif response.status_code == 200:
            misses += 1
            origin_200 += 1
        else:
            response.raise_for_status()

        time.sleep(random.uniform(0.001, 0.003))

    p95 = statistics.quantiles(latencies, n=100)[94] if len(latencies) >= 20 else max(latencies)
    return BenchResult(
        total_requests=ROUNDS,
        hits=hits,
        misses=misses,
        avg_latency_ms=statistics.mean(latencies),
        p95_latency_ms=p95,
        origin_200_responses=origin_200,
        origin_304_responses=origin_304,
    )


def main() -> None:
    output_dir = os.getenv('BENCHMARK_STORAGE_DIR', './.benchmark-storage')
    os.environ['STORAGE_BACKEND'] = 'local'
    os.environ['LOCAL_STORAGE_ROOT'] = output_dir
    os.environ['DATABASE_URL'] = 'sqlite:///./.benchmark.db'
    os.environ['ENFORCE_CDN_ORIGIN_SHIELD'] = 'false'
    get_settings.cache_clear()

    app = create_app()
    with TestClient(app) as client:
        asset_id, etag = upload_sample_asset(client)
        result = run_public_cache_simulation(client, asset_id, etag)

    simulated_cdn_requests = result.total_requests + 1

    output = {
        'total_requests': result.total_requests,
        'simulated_cdn_requests': simulated_cdn_requests,
        'cache_hits': result.hits,
        'cache_misses': result.misses,
        'cache_hit_ratio': round(result.hit_ratio * 100, 2),
        'avg_latency_ms': round(result.avg_latency_ms, 2),
        'p95_latency_ms': round(result.p95_latency_ms, 2),
        'origin_payload_requests': result.origin_200_responses,
        'origin_revalidation_requests': result.origin_304_responses,
        'target_hit_ratio_passed': result.hit_ratio >= 0.95,
    }
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
