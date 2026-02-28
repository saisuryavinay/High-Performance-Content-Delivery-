from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    object_storage_key: str
    filename: str
    mime_type: str
    size_bytes: int
    etag: str
    current_version_number: int
    current_version_id: str | None
    is_private: bool
    created_at: datetime
    updated_at: datetime


class AssetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    version_number: int
    object_storage_key: str
    etag: str
    created_at: datetime


class PublishRequest(BaseModel):
    new_content_key: str | None = None


class PublishResponse(BaseModel):
    asset: AssetOut
    version: AssetVersionOut


class AccessTokenOut(BaseModel):
    token: str
    asset_id: str
    expires_at: datetime


class UploadResponse(BaseModel):
    asset: AssetOut
    initial_version: AssetVersionOut
