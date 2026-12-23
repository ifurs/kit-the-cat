"""Game time zone: Europe/Kyiv.

Uses the system tz database when present; otherwise (Pyodide/browser, minimal containers) a built-in rule:
EET (UTC+2) / EEST (UTC+3), summer time from the last Sunday of March 01:00 UTC to the last Sunday of October.
"""
from datetime import datetime, timedelta, tzinfo

_STD, _DST = timedelta(hours=2), timedelta(hours=3)


def _last_sunday(year: int, month: int) -> datetime:
    d = datetime(year, month + 1, 1) - timedelta(days=1) if month < 12 else datetime(year, 12, 31)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _is_summer_utc(utc: datetime) -> bool:
    start = _last_sunday(utc.year, 3).replace(hour=1)
    end = _last_sunday(utc.year, 10).replace(hour=1)
    return start <= utc.replace(tzinfo=None) < end


class _Kyiv(tzinfo):
    """PEP 495: in October 03:00–04:00 happens twice (fold=0 is the summer one, fold=1 the winter one); in March
    03:00–04:00 does not exist (fold=0 reads it with the winter offset, fold=1 with the summer one)."""

    def utcoffset(self, dt):
        if dt is None:
            return _STD
        local = dt.replace(tzinfo=None)  # wall time: try both offsets to find the UTC instant
        as_std, as_dst = _is_summer_utc(local - _STD), _is_summer_utc(local - _DST)
        if as_std == as_dst:
            return _DST if as_std else _STD
        if as_std:  # the spring gap
            return _DST if dt.fold else _STD
        return _STD if dt.fold else _DST  # the autumn hour that repeats

    def dst(self, dt):
        return self.utcoffset(dt) - _STD

    def tzname(self, dt):
        return "EEST" if self.dst(dt) else "EET"

    def fromutc(self, dt):
        utc = dt.replace(tzinfo=None)
        summer = _is_summer_utc(utc)
        local = utc + (_DST if summer else _STD)
        second = not summer and _is_summer_utc(local - _DST)  # the same wall time was already shown in summer time
        return local.replace(tzinfo=self, fold=int(second))


def _zone() -> tzinfo:
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Europe/Kyiv")
    except Exception:  # no tzdata (browser) — use the built-in rule
        return _Kyiv()


TZ = _zone()
