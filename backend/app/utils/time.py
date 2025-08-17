from __future__ import annotations

from datetime import datetime, timedelta, timezone


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def pad_acq_time(acq_time: str) -> str:
    s = str(acq_time).strip()
    s = s.zfill(4)
    return s


def acq_time_to_hhmm(acq_time: str) -> str:
    s = pad_acq_time(acq_time)
    return f"{s[:2]}:{s[2:]}"


def parse_firms_datetime(acq_date: str, acq_time: str) -> datetime:
    # acq_date usually 'YYYY-MM-DD' (sometimes with '/')
    date_str = acq_date.replace("/", "-")
    hhmm = pad_acq_time(acq_time)
    return datetime.strptime(f"{date_str} {hhmm}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)


def is_within_last_hours(dt: datetime, hours: int, reference: datetime | None = None) -> bool:
    ref = reference or now_utc()
    return dt >= ref - timedelta(hours=hours)


