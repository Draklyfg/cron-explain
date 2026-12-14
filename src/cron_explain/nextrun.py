"""Computing the next run times of a parsed cron expression.

The search walks field by field instead of minute by minute: when the
month is wrong it jumps to the first of the next month, when the day is
wrong it jumps to the next day, and so on.  Even a schedule that fires
once every four years (``0 0 29 2 *``) is found in a few hundred steps.

Day matching follows the standard cron rule for day-of-month versus
day-of-week: when both fields are restricted, a day matches if *either*
field matches (OR).  When at least one of them is a star, both must
match (which for a star is automatic).
"""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta

from .parser import CronExpression, Field, expanded_is_star

_ONE_MINUTE = timedelta(minutes=1)
_ONE_HOUR = timedelta(hours=1)
_ONE_DAY = timedelta(days=1)
# Generous bound.  A Feb-29 schedule repeats at least every 8 years
# (2096 -> 2104 across a non-leap century year), but rarer schedules
# exist: the fifth Saturday of February ('0 0 * 2 6#5') needs a leap
# February whose 29th is a Saturday, which can be decades apart —
# from 2026 the next one is 2048-02-29.  40 years covers that with
# room to spare, and an impossible schedule still exhausts the window
# quickly because the search jumps month by month, not minute by
# minute.
_SEARCH_YEARS = 40


def _cron_dow(dt: datetime) -> int:
    """Python weekday (Mon=0..Sun=6) -> cron weekday (Sun=0..Sat=6)."""
    return (dt.weekday() + 1) % 7


def _nearest_weekday(year: int, month: int, day: int) -> int | None:
    """The weekday (Mon-Fri) nearest to `day` inside the same month.

    Saturday moves back to Friday (or forward to Monday the 3rd when the
    1st is a Saturday); Sunday moves forward to Monday (or back to
    Friday when the day is the last of the month).  Returns None when
    the requested day does not exist in the month.
    """
    days_in_month = calendar.monthrange(year, month)[1]
    if day > days_in_month:
        return None
    weekday = calendar.weekday(year, month, day)  # Mon=0..Sun=6
    if weekday == 5:  # Saturday
        return day - 1 if day > 1 else day + 2
    if weekday == 6:  # Sunday
        return day + 1 if day < days_in_month else day - 2
    return day


def _dom_matches(f: Field, dt: datetime) -> bool:
    if dt.day in f.values:
        return True
    days_in_month = calendar.monthrange(dt.year, dt.month)[1]
    for offset in f.dom_last_offsets:
        if dt.day == days_in_month - offset:
            return True
    if f.dom_last_weekday:
        last = days_in_month
        while calendar.weekday(dt.year, dt.month, last) >= 5:
            last -= 1
        if dt.day == last:
            return True
    for day in f.dom_nearest_weekdays:
        if _nearest_weekday(dt.year, dt.month, day) == dt.day:
            return True
    return False


def _dow_matches(f: Field, dt: datetime) -> bool:
    dow = _cron_dow(dt)
    if dow in f.values:
        return True
    days_in_month = calendar.monthrange(dt.year, dt.month)[1]
    for last in f.dow_lasts:
        if dow == last and dt.day + 7 > days_in_month:
            return True
    for weekday, n in f.dow_nths:
        if dow == weekday and (dt.day - 1) // 7 + 1 == n:
            return True
    return False


def _day_matches(expr: CronExpression, dt: datetime) -> bool:
    dom, dow = expr.dom, expr.dow
    if not expanded_is_star(dom, dow) and not expanded_is_star(dow, dom):
        # Neither field collapses to '*': the classic cron OR rule.
        return _dom_matches(dom, dt) or _dow_matches(dow, dt)
    return _dom_matches(dom, dt) and _dow_matches(dow, dt)


def _first_of_next_month(dt: datetime) -> datetime:
    if dt.month == 12:
        return dt.replace(year=dt.year + 1, month=1, day=1, hour=0, minute=0)
    return dt.replace(month=dt.month + 1, day=1, hour=0, minute=0)


def _start_of_next_hour(dt: datetime) -> datetime:
    return dt.replace(minute=0) + _ONE_HOUR


def _deadline(cand: datetime) -> datetime:
    """The search horizon after `cand`, clamped to the calendar's end.

    Without the clamp, a start time in the 990s plus the search
    window overflows datetime's year-9999 limit.
    """
    try:
        return cand + timedelta(days=366 * _SEARCH_YEARS)
    except OverflowError:
        return datetime.max.replace(tzinfo=cand.tzinfo)


def next_runs(expr: CronExpression, from_dt: datetime, count: int = 5) -> list[datetime]:
    """The next `count` run times strictly after `from_dt`.

    `from_dt` must be timezone-aware; results carry the same tzinfo.
    Returns fewer than `count` entries (possibly none) when the schedule
    has no match inside the search window.  Raises OverflowError when
    `from_dt` is so close to year 9999 that not even the search can be
    represented; if some runs were already found before the calendar
    ran out, those are returned instead.
    """
    if from_dt.tzinfo is None:
        raise ValueError("from_dt must be timezone-aware")
    hours = sorted(expr.hour.values)
    minutes = sorted(expr.minute.values)
    results: list[datetime] = []
    try:
        cand = from_dt.replace(second=0, microsecond=0) + _ONE_MINUTE
        deadline = _deadline(cand)
        while len(results) < count and cand <= deadline:
            if cand.month not in expr.month.values:
                cand = _first_of_next_month(cand)
                continue
            if not _day_matches(expr, cand):
                cand = (cand + _ONE_DAY).replace(hour=0, minute=0)
                continue
            if cand.hour not in expr.hour.values:
                later = [h for h in hours if h > cand.hour]
                if later:
                    cand = cand.replace(hour=later[0], minute=0)
                else:
                    cand = (cand + _ONE_DAY).replace(hour=0, minute=0)
                continue
            if cand.minute not in expr.minute.values:
                later = [m for m in minutes if m > cand.minute]
                if later:
                    cand = cand.replace(minute=later[0])
                else:
                    cand = _start_of_next_hour(cand)
                continue
            results.append(cand)
            # Push the window out: a rare schedule fires years apart,
            # so asking for several runs legitimately spans more than
            # one search window.
            deadline = max(deadline, _deadline(cand))
            cand = cand + _ONE_MINUTE
    except OverflowError:
        if results:
            return results
        raise
    return results
