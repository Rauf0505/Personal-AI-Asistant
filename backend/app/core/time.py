from __future__ import annotations

from datetime import datetime, timezone, timedelta
from dateutil import rrule
from dateutil.relativedelta import relativedelta
from zoneinfo import ZoneInfo

UTC = timezone.utc


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime | None, tz: str = "Asia/Karachi") -> datetime | None:
    """Interpret a naive datetime as local time in tz and return UTC-aware."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo(tz)).astimezone(UTC)
    return dt.astimezone(UTC)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC (all DB timestamps are UTC)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def to_local(dt: datetime | None, tz: str = "Asia/Karachi") -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(ZoneInfo(tz))


def recurrence_occurrences(
    start: datetime,
    rule: str,
    tz: str = "Asia/Karachi",
    count: int = 10,
    until: datetime | None = None,
) -> list[datetime]:
    """Compute upcoming local occurrences for a recurrence rule.

    Supported rules: none, daily, weekdays, weekly, monthly, yearly,
    or interval syntax like 'daily:2', 'weekly:2', 'monthly:3'.
    All returned datetimes are UTC-aware.
    """
    base = to_local(start, tz)
    assert base is not None
    kind, _, interval_s = rule.partition(":")
    interval = max(1, int(interval_s)) if interval_s.isdigit() else 1
    freq_map = {
        "daily": rrule.DAILY,
        "weekly": rrule.WEEKLY,
        "monthly": rrule.MONTHLY,
        "yearly": rrule.YEARLY,
    }
    until_local = to_local(until, tz) if until else None
    if kind == "weekdays":
        rule_obj = rrule.rrule(
            rrule.WEEKLY,
            byweekday=(rrule.MO, rrule.TU, rrule.WE, rrule.TH, rrule.FR),
            dtstart=base,
            until=until_local,
        )
    elif kind in freq_map:
        rule_obj = rrule.rrule(
            freq_map[kind],
            interval=interval,
            dtstart=base,
            until=until_local,
        )
    else:
        return []
    out = []
    for d in rule_obj:
        if until_local is None and len(out) >= count:
            break
        out.append(d.astimezone(UTC))
    return out


def next_occurrence(after: datetime, start: datetime, rule: str, tz: str = "Asia/Karachi") -> datetime | None:
    """Next occurrence strictly after `after` for a recurring rule."""
    if rule == "none" or not rule:
        return None
    horizon = after + timedelta(days=400)
    candidates = recurrence_occurrences(start, rule, tz, count=500, until=horizon)
    for c in candidates:
        if c > after:
            return c
    return None
