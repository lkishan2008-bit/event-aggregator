from datetime import timezone


def aware(dt):
    """Return dt as a UTC-aware datetime (SQLite gives naive, Postgres gives aware)."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt