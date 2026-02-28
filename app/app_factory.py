from dataclasses import dataclass

from app.cdn import CdnInvalidationClient
from app.config import Settings
from app.database import Base, create_engine_and_session_factory
from app.storage import LocalStorageService, S3StorageService, StorageService


@dataclass
class AppContext:
    settings: Settings
    engine: object
    session_factory: object
    storage: StorageService
    cdn: CdnInvalidationClient


def build_storage(settings: Settings) -> StorageService:
    if settings.storage_backend.lower() == 's3':
        return S3StorageService(
            endpoint_url=settings.s3_endpoint_url,
            region=settings.s3_region,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            bucket=settings.s3_bucket,
            secure=settings.s3_secure,
        )
    return LocalStorageService(settings.local_storage_root)


def create_app_context(settings: Settings) -> AppContext:
    engine, session_factory = create_engine_and_session_factory(settings.database_url)
    Base.metadata.create_all(bind=engine)

    storage = build_storage(settings)
    cdn = CdnInvalidationClient(
        provider=settings.cdn_provider,
        api_base_url=settings.cdn_api_base_url,
        api_token=settings.cdn_api_token,
    )
    return AppContext(settings=settings, engine=engine, session_factory=session_factory, storage=storage, cdn=cdn)
