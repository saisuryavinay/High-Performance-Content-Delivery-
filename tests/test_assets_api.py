from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import get_settings
from app.main import create_app
from app.models import AccessToken


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / 'test.db'
    storage_path = tmp_path / 'storage'

    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{db_path}')
    monkeypatch.setenv('STORAGE_BACKEND', 'local')
    monkeypatch.setenv('LOCAL_STORAGE_ROOT', str(storage_path))
    monkeypatch.setenv('ENFORCE_CDN_ORIGIN_SHIELD', 'false')

    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def _upload(client: TestClient, content: bytes = b'hello world', is_private: bool = False):
    files = {'file': ('hello.txt', content, 'text/plain')}
    response = client.post('/assets/upload', files=files, data={'is_private': str(is_private).lower()})
    assert response.status_code == 201
    return response.json()


def test_upload_returns_asset_metadata(client: TestClient):
    data = _upload(client)
    assert data['asset']['id']
    assert data['asset']['etag']
    assert data['asset']['current_version_number'] == 1
    assert data['initial_version']['version_number'] == 1


def test_download_and_conditional_get_304(client: TestClient):
    uploaded = _upload(client)
    asset_id = uploaded['asset']['id']
    etag = uploaded['asset']['etag']

    response = client.get(f'/assets/{asset_id}/download')
    assert response.status_code == 200
    assert response.headers['etag'] == f'"{etag}"'
    assert response.headers['cache-control'] == 'public, s-maxage=3600, max-age=60'
    assert response.headers.get('last-modified')

    conditional = client.get(f'/assets/{asset_id}/download', headers={'If-None-Match': f'"{etag}"'})
    assert conditional.status_code == 304
    assert conditional.content == b''


def test_head_metadata(client: TestClient):
    uploaded = _upload(client)
    asset_id = uploaded['asset']['id']

    response = client.head(f'/assets/{asset_id}/download')
    assert response.status_code == 200
    assert response.content == b''
    assert response.headers.get('etag')
    assert response.headers.get('last-modified')
    assert response.headers.get('content-length')


def test_publish_creates_new_immutable_version(client: TestClient):
    uploaded = _upload(client)
    asset_id = uploaded['asset']['id']

    publish = client.post(f'/assets/{asset_id}/publish', json={})
    assert publish.status_code == 200
    payload = publish.json()
    assert payload['asset']['current_version_number'] == 2

    version_id = payload['version']['id']
    public_resp = client.get(f'/assets/public/{version_id}')
    assert public_resp.status_code == 200
    assert public_resp.headers['cache-control'] == 'public, max-age=31536000, immutable'


def test_private_access_requires_valid_token(client: TestClient):
    uploaded = _upload(client, content=b'secret', is_private=True)
    asset_id = uploaded['asset']['id']

    create_token = client.post(f'/assets/{asset_id}/tokens')
    assert create_token.status_code == 200
    token = create_token.json()['token']

    ok = client.get(f'/assets/private/{token}')
    assert ok.status_code == 200
    assert ok.headers['cache-control'] == 'private, no-store, no-cache, must-revalidate'

    invalid = client.get('/assets/private/not-a-token')
    assert invalid.status_code == 401


def test_expired_private_token_rejected(client: TestClient):
    uploaded = _upload(client, content=b'secret', is_private=True)
    asset_id = uploaded['asset']['id']

    app_ctx = client.app.state.ctx
    with app_ctx.session_factory() as db:
        db.add(
            AccessToken(
                token='expired-token',
                asset_id=asset_id,
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            )
        )
        db.commit()

    response = client.get('/assets/private/expired-token')
    assert response.status_code == 403


def test_origin_shield_blocks_direct_access(tmp_path, monkeypatch):
    db_path = tmp_path / 'shield.db'
    storage_path = tmp_path / 'shield-storage'

    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{db_path}')
    monkeypatch.setenv('STORAGE_BACKEND', 'local')
    monkeypatch.setenv('LOCAL_STORAGE_ROOT', str(storage_path))
    monkeypatch.setenv('ENFORCE_CDN_ORIGIN_SHIELD', 'true')
    monkeypatch.setenv('CDN_ORIGIN_SECRET', 'shield-secret-value')

    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as shield_client:
        uploaded = _upload(shield_client)
        asset_id = uploaded['asset']['id']

        blocked = shield_client.get(f'/assets/{asset_id}/download')
        assert blocked.status_code == 403

        allowed = shield_client.get(
            f'/assets/{asset_id}/download', headers={'x-cdn-origin-secret': 'shield-secret-value'}
        )
        assert allowed.status_code == 200
