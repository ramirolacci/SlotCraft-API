from datetime import UTC, datetime


def ensure_utc(dt: datetime) -> datetime:
    """Normalize any datetime to timezone-aware UTC.

    SQLite returns naive datetimes even for DateTime(timezone=True) columns,
    whereas PostgreSQL returns timezone-aware datetimes. Normalizing here keeps
    all overlap and cancellation window calculations consistent across engines.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)
