import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.app_factory import AppContext
from app.cache import (
    CACHE_PRIVATE,
    CACHE_PUBLIC_MUTABLE,
    CACHE_PUBLIC_VERSIONED,
    if_none_match_matches,
    last_modified_header,
    to_etag_header,
)
from app.models import AccessToken, Asset, AssetVersion
from app.schemas import AccessTokenOut, AssetOut, PublishRequest, PublishResponse, UploadResponse
from app.security import compute_expiration, generate_secure_token


router = APIRouter(tags=['assets'])


def get_context(request: Request) -> AppContext:
    return request.app.state.ctx


def get_db(request: Request):
    ctx = get_context(request)
    db = ctx.session_factory()
    try:
        yield db
    finally:
        db.close()


def ensure_origin_shield(request: Request, ctx: AppContext) -> None:
    if not ctx.settings.enforce_cdn_origin_shield:
        return
    secret = request.headers.get('x-cdn-origin-secret')
    if secret != ctx.settings.cdn_origin_secret:
        raise HTTPException(status_code=403, detail='Direct origin access forbidden')


def hash_content(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def build_asset_headers(etag: str, last_modified: datetime, cache_control: str, mime_type: str, content_length: int) -> dict[str, str]:
    return {
        'ETag': to_etag_header(etag),
        'Last-Modified': last_modified_header(last_modified),
        'Cache-Control': cache_control,
        'Content-Type': mime_type,
        'Content-Length': str(content_length),
    }


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _immutable_key(asset_id: str, version_number: int, filename: str) -> str:
    safe_filename = Path(filename).name
    return f'assets/{asset_id}/versions/v{version_number}/{safe_filename}'


def _mutable_key(asset_id: str, filename: str) -> str:
    safe_filename = Path(filename).name
    return f'assets/{asset_id}/current/{safe_filename}'


@router.post('/upload', response_model=UploadResponse, status_code=201)
async def upload_asset(
    request: Request,
    file: UploadFile = File(...),
    is_private: bool = Form(default=False),
    db: Session = Depends(get_db),
):
    ctx = get_context(request)

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail='Empty files are not allowed')

    asset_id = str(uuid.uuid4())
    current_version_number = 1
    mutable_key = _mutable_key(asset_id, file.filename)
    immutable_key = _immutable_key(asset_id, current_version_number, file.filename)

    mime_type = file.content_type or 'application/octet-stream'
    etag = hash_content(content)

    ctx.storage.put_bytes(mutable_key, content, mime_type)
    ctx.storage.put_bytes(immutable_key, content, mime_type)

    asset = Asset(
        id=asset_id,
        object_storage_key=mutable_key,
        filename=file.filename,
        mime_type=mime_type,
        size_bytes=len(content),
        etag=etag,
        current_version_number=current_version_number,
        is_private=is_private,
    )

    version = AssetVersion(
        asset_id=asset_id,
        version_number=current_version_number,
        object_storage_key=immutable_key,
        etag=etag,
    )
    db.add(asset)
    db.add(version)
    db.flush()

    asset.current_version_id = version.id
    db.commit()
    db.refresh(asset)
    db.refresh(version)

    return UploadResponse(asset=asset, initial_version=version)


@router.get('/{asset_id}/download')
async def download_asset(asset_id: str, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)
    ensure_origin_shield(request, ctx)

    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')

    if_none_match = request.headers.get('if-none-match')
    cache_control = CACHE_PRIVATE if asset.is_private else CACHE_PUBLIC_MUTABLE

    if if_none_match_matches(if_none_match, asset.etag):
        headers = build_asset_headers(asset.etag, asset.updated_at, cache_control, asset.mime_type, asset.size_bytes)
        return Response(status_code=304, headers=headers)

    content = ctx.storage.get_bytes(asset.object_storage_key)
    headers = build_asset_headers(asset.etag, asset.updated_at, cache_control, asset.mime_type, len(content))
    return Response(content=content, status_code=200, headers=headers, media_type=asset.mime_type)


@router.head('/{asset_id}/download')
async def head_asset(asset_id: str, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)
    ensure_origin_shield(request, ctx)

    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')

    cache_control = CACHE_PRIVATE if asset.is_private else CACHE_PUBLIC_MUTABLE
    headers = build_asset_headers(asset.etag, asset.updated_at, cache_control, asset.mime_type, asset.size_bytes)
    return Response(status_code=200, headers=headers)


@router.post('/{asset_id}/publish', response_model=PublishResponse)
async def publish_asset(asset_id: str, payload: PublishRequest, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)

    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')

    source_key = payload.new_content_key or asset.object_storage_key
    content = ctx.storage.get_bytes(source_key)
    etag = hash_content(content)

    next_version = asset.current_version_number + 1
    immutable_key = _immutable_key(asset.id, next_version, asset.filename)

    ctx.storage.put_bytes(immutable_key, content, asset.mime_type)
    ctx.storage.put_bytes(asset.object_storage_key, content, asset.mime_type)

    version = AssetVersion(
        asset_id=asset.id,
        version_number=next_version,
        object_storage_key=immutable_key,
        etag=etag,
    )
    db.add(version)
    db.flush()

    asset.current_version_id = version.id
    asset.current_version_number = next_version
    asset.etag = etag
    asset.size_bytes = len(content)
    asset.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(asset)
    db.refresh(version)

    mutable_url = f"{ctx.settings.public_base_url.rstrip('/')}/assets/{asset.id}/download"
    ctx.cdn.purge_url(mutable_url)

    return PublishResponse(asset=asset, version=version)


@router.get('/public/{version_id}')
async def download_public_version(version_id: str, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)

    version = db.scalar(select(AssetVersion).where(AssetVersion.id == version_id))
    if not version:
        raise HTTPException(status_code=404, detail='Version not found')

    asset = db.scalar(select(Asset).where(Asset.id == version.asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')

    if_none_match = request.headers.get('if-none-match')
    if if_none_match_matches(if_none_match, version.etag):
        headers = build_asset_headers(version.etag, version.created_at, CACHE_PUBLIC_VERSIONED, asset.mime_type, asset.size_bytes)
        return Response(status_code=304, headers=headers)

    content = ctx.storage.get_bytes(version.object_storage_key)
    headers = build_asset_headers(version.etag, version.created_at, CACHE_PUBLIC_VERSIONED, asset.mime_type, len(content))
    return Response(content=content, status_code=200, headers=headers, media_type=asset.mime_type)


@router.post('/{asset_id}/tokens', response_model=AccessTokenOut)
async def create_access_token(asset_id: str, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)
    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')
    if not asset.is_private:
        raise HTTPException(status_code=400, detail='Tokens can only be created for private assets')

    token = generate_secure_token()
    expires_at = compute_expiration(ctx.settings.access_token_ttl_seconds)

    access_token = AccessToken(token=token, asset_id=asset.id, expires_at=expires_at)
    db.add(access_token)
    db.commit()

    return AccessTokenOut(token=token, asset_id=asset.id, expires_at=expires_at)


@router.get('/private/{token}')
async def download_private_token(token: str, request: Request, db: Session = Depends(get_db)):
    ctx = get_context(request)

    access_token = db.scalar(select(AccessToken).where(AccessToken.token == token))
    if not access_token:
        raise HTTPException(status_code=401, detail='Invalid access token')
    if _as_utc(access_token.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(status_code=403, detail='Access token expired')

    asset = db.scalar(select(Asset).where(Asset.id == access_token.asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')

    if_none_match = request.headers.get('if-none-match')
    if if_none_match_matches(if_none_match, asset.etag):
        headers = build_asset_headers(asset.etag, asset.updated_at, CACHE_PRIVATE, asset.mime_type, asset.size_bytes)
        return Response(status_code=304, headers=headers)

    content = ctx.storage.get_bytes(asset.object_storage_key)
    headers = build_asset_headers(asset.etag, asset.updated_at, CACHE_PRIVATE, asset.mime_type, len(content))
    return Response(content=content, status_code=200, headers=headers, media_type=asset.mime_type)


@router.get('/{asset_id}', response_model=AssetOut)
async def get_asset(asset_id: str, db: Session = Depends(get_db)):
    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail='Asset not found')
    return asset
