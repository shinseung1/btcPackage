from datetime import datetime, timezone


def now_utc() -> datetime:
    """현재 UTC 시각 반환"""
    return datetime.now(tz=timezone.utc)


def now_kst() -> datetime:
    """현재 KST 시각 반환 (UTC+9)"""
    from datetime import timedelta
    kst = timezone(timedelta(hours=9))
    return datetime.now(tz=kst)


def to_timestamp_ms(dt: datetime) -> int:
    """datetime → Unix 밀리초 타임스탬프"""
    return int(dt.timestamp() * 1000)


def from_timestamp_ms(ms: int) -> datetime:
    """Unix 밀리초 타임스탬프 → UTC datetime"""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
