"""The built-in Europe/Kyiv rule (used where there is no tzdata, e.g. the Pyodide browser build) agrees with the
system tz database on every instant, including the October hour that repeats and the March hour that is skipped."""
from datetime import datetime, timedelta, timezone

import pytest

from kit_the_cat import tz

zoneinfo = pytest.importorskip("zoneinfo")


def _instants(year: int):
    for month, day in ((3, 31), (10, 31)):  # the last Sunday is within the last week of the month
        t = datetime(year, month, day - 7, tzinfo=timezone.utc)
        while t < datetime(year, month, day, 23, tzinfo=timezone.utc):
            yield t
            t += timedelta(minutes=15)


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027, 2030])
def test_builtin_rule_matches_tzdata_around_the_switches(year):
    kyiv, real = tz._Kyiv(), zoneinfo.ZoneInfo("Europe/Kyiv")
    for t in _instants(year):
        a, b = t.astimezone(kyiv), t.astimezone(real)
        assert a.replace(tzinfo=None) == b.replace(tzinfo=None), t
        assert a.utcoffset() == b.utcoffset(), t          # was +2 in the repeated hour of October
        assert a.fold == b.fold, t
        assert a.timestamp() == t.timestamp(), t           # round trip: local time back to the same instant


def test_skipped_and_repeated_wall_times_follow_pep_495():
    kyiv = tz._Kyiv()
    gap = datetime(2026, 3, 29, 3, 30, tzinfo=kyiv)        # does not exist: 03:00 EET jumps to 04:00 EEST
    assert gap.utcoffset() == timedelta(hours=2) and gap.replace(fold=1).utcoffset() == timedelta(hours=3)
    twice = datetime(2026, 10, 25, 3, 30, tzinfo=kyiv)     # shown twice: first in summer time, then in winter time
    assert twice.utcoffset() == timedelta(hours=3) and twice.replace(fold=1).utcoffset() == timedelta(hours=2)
