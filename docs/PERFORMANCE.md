# Performance Notes

## Cache Hit Objective

The design targets >95% cache hit ratio for public assets by combining:

- Immutable versioned URLs for long-lived edge caching.
- Short-lived mutable caching plus validator revalidation.
- Strong ETag support with conditional GET (`304`) to reduce origin payload.

## Benchmark Method

Run:

```bash
python scripts/run_benchmark.py
```

The script:

1. Uploads a sample asset.
2. Sends repeated conditional GET requests with `If-None-Match`.
3. Measures hit ratio (`304` responses as cache hits) and latency stats.

## Interpreting Output

- `cache_hit_ratio >= 95` indicates target met.
- `avg_latency_ms` and `p95_latency_ms` provide baseline response timings.

## Production Recommendations

- Enable CDN shield/origin pull restrictions at edge.
- Enforce TLS everywhere and rotate CDN-origin secret.
- Route all public immutable traffic to `/assets/public/{version_id}`.
- Keep mutable endpoint as revalidation fallback.
