# Architecture

## System Diagram

```mermaid
flowchart LR
    Client[Client / Browser / App] --> CDN[CDN Edge Cache]
    CDN -->|Cache miss or revalidation| API[FastAPI Origin API]
    API --> DB[(PostgreSQL / SQLite)]
    API --> OBJ[(S3 / MinIO Object Storage)]
    API --> PURGE[CDN Purge API]
    PURGE --> CDN
    CDN -->|Cache hit| Client
```

## Detailed request flow

1. Client requests content URL.
2. CDN checks edge cache key.
3. If cache hit for immutable public content, CDN serves directly from edge.
4. If miss/revalidation, CDN forwards to API origin.
5. API resolves metadata from DB (`Asset`, `AssetVersion`, `AccessToken`).
6. API validates conditional headers (`If-None-Match`) against stored strong ETag.
7. API returns:
   - `304 Not Modified` when ETag matches (no body), or
   - `200 OK` with object bytes from object storage.
8. API sets cache policy headers (`Cache-Control`, `ETag`, `Last-Modified`).
9. CDN stores/updates cache entry based on response headers.
10. On mutable publish, API updates current metadata and calls CDN purge API for the mutable URL.

## Security and shielding

- Private content requires short-lived cryptographic token (`/assets/private/{token}`).
- Optional origin shielding requires `x-cdn-origin-secret` on origin download routes.
- Without valid shield header (when enabled), origin returns `403`.

## Why this achieves high cache ratio

- Immutable version URLs eliminate stale-cache invalidation for versioned content.
- Mutable URLs still cache at edge but use short TTL + revalidation for freshness.
- Strong ETag + conditional GET minimizes origin payload transfer during revalidation.
