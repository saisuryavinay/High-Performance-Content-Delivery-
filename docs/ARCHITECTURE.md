# Architecture

## Components

- **FastAPI API service**: request handling, authz checks, caching headers, versioning logic.
- **PostgreSQL**: asset metadata, immutable version records, and private access tokens.
- **Object Storage (S3/MinIO)**: stores mutable current object and immutable version objects.
- **CDN**: caches public assets; receives purge calls for mutable paths.

## Core Data Model

- `assets`
  - Current mutable object key, metadata, `etag`, `current_version_number`, `current_version_id`
- `asset_versions`
  - Immutable per-version object key + `etag`
- `access_tokens`
  - Cryptographically secure token + expiration + asset reference

## Request Flow

1. **Upload**
   - Hash file bytes with SHA-256 and persist strong ETag.
   - Store mutable + immutable v1 object in object storage.
   - Save `Asset` and `AssetVersion` records.

2. **Download / HEAD**
   - Optional origin-shield validation (`x-cdn-origin-secret`).
   - Compare `If-None-Match` with current ETag.
   - Return `304` when matched, otherwise `200` with body (HEAD returns headers only).

3. **Publish**
   - Build new immutable version from source key.
   - Update asset current version pointer and ETag.
   - Trigger CDN purge for mutable URL.

4. **Public immutable endpoint**
   - Serves by `version_id` with `Cache-Control: public, max-age=31536000, immutable`.

5. **Private endpoint**
   - Validate token existence and expiry.
   - Serve with `Cache-Control: private, no-store, no-cache, must-revalidate`.

## Caching Strategy

- **Public mutable**: `public, s-maxage=3600, max-age=60`
- **Public immutable**: `public, max-age=31536000, immutable`
- **Private**: `private, no-store, no-cache, must-revalidate`
- **Validators**: `ETag` + `Last-Modified`
