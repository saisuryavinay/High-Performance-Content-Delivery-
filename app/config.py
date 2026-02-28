from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False)

    app_name: str = 'high-performance-content-delivery'
    api_prefix: str = '/assets'

    database_url: str = 'sqlite:///./content_delivery.db'

    storage_backend: str = 'local'
    local_storage_root: str = './data/storage'

    s3_endpoint_url: str = 'http://minio:9000'
    s3_region: str = 'us-east-1'
    s3_access_key: str = 'minioadmin'
    s3_secret_key: str = 'minioadmin'
    s3_bucket: str = 'assets'
    s3_secure: bool = False

    cdn_provider: str = 'none'
    cdn_api_base_url: str = ''
    cdn_api_token: str = ''
    public_base_url: str = 'http://localhost:8000'

    access_token_ttl_seconds: int = 300

    enforce_cdn_origin_shield: bool = False
    cdn_origin_secret: str = Field(default='change-me', min_length=8)


@lru_cache
def get_settings() -> Settings:
    return Settings()
