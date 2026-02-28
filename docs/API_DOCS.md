# API Endpoints

## POST /assets/upload

- Multipart form data:
  - `file` (required)
  - `is_private` (optional boolean, default false)
- Returns `201` with asset and initial immutable version metadata.

## GET /assets/{id}/download

- Supports `If-None-Match`.
- Returns:
  - `200` with file body and cache headers
  - `304` with empty body when ETag matches

## HEAD /assets/{id}/download

- Returns metadata-only headers (`ETag`, `Last-Modified`, `Cache-Control`, `Content-*`).

## POST /assets/{id}/publish

- JSON body:
  - `new_content_key` (optional object storage key)
- Creates a new immutable `AssetVersion` and updates current mutable metadata.
- Triggers CDN invalidation hook for mutable asset URL.

## GET /assets/public/{version_id}

- Serves immutable public content.
- Cache-Control:
  - `public, max-age=31536000, immutable`

## POST /assets/{id}/tokens

- Creates short-lived access token for private assets.

## GET /assets/private/{token}

- Returns private content when token is valid and non-expired.
- Returns `401` for invalid token, `403` for expired token.
- Cache-Control:
  - `private, no-store, no-cache, must-revalidate`
