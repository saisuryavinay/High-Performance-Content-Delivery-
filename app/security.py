from datetime import datetime, timedelta, timezone
import secrets


def generate_secure_token(length_bytes: int = 32) -> str:
    return secrets.token_urlsafe(length_bytes)


def compute_expiration(ttl_seconds: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
