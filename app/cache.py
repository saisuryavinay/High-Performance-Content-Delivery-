from datetime import datetime, timezone
from email.utils import format_datetime


CACHE_PUBLIC_VERSIONED = 'public, max-age=31536000, immutable'
CACHE_PUBLIC_MUTABLE = 'public, s-maxage=3600, max-age=60'
CACHE_PRIVATE = 'private, no-store, no-cache, must-revalidate'


def to_etag_header(etag: str) -> str:
    return etag if etag.startswith('"') and etag.endswith('"') else f'"{etag}"'


def if_none_match_matches(if_none_match: str | None, current_etag: str) -> bool:
    if not if_none_match:
        return False

    normalized = to_etag_header(current_etag)
    values = [v.strip() for v in if_none_match.split(',')]
    for value in values:
        if value == '*':
            return True
        clean_value = value[2:] if value.startswith('W/') else value
        if clean_value == normalized or clean_value.strip('"') == normalized.strip('"'):
            return True
    return False


def last_modified_header(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return format_datetime(value.astimezone(timezone.utc), usegmt=True)
