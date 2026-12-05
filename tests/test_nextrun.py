from datetime import datetime
from zoneinfo import ZoneInfo

from cron_explain import next_runs, parse

UTC = ZoneInfo("UTC")


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def stamps(runs):
    return [r.strftime("%Y-%m-%d %H:%M") for r in runs]


def test_every_15_minutes():
    runs = next_runs(parse("*/15 * * * *"), at("2026-01-01T00:07"), 3)
    assert stamps(runs) == ["2026-01-01 00:15", "2026-01-01 00:30",
                            "2026-01-01 00:45"]


def test_strictly_after_start():
    # A start time that itself matches is not returned again.
    runs = next_runs(parse("0 12 * * *"), at("2026-01-01T12:00"), 1)
    assert stamps(runs) == ["2026-01-02 12:00"]


def test_leap_day():
    runs = next_runs(parse("0 0 29 2 *"), at("2023-03-01T00:00"), 2)
    assert stamps(runs) == ["2024-02-29 00:00", "2028-02-29 00:00"]


def test_weekday_only_skips_weekend():
    # 2026-01-03 is a Saturday.
    runs = next_runs(parse("0 9 * * 1-5"), at("2026-01-03T00:00"), 3)
    assert stamps(runs) == ["2026-01-05 09:00", "2026-01-06 09:00",
                            "2026-01-07 09:00"]


def test_dom_dow_or_semantics():
    # The 15th OR any Friday — not "Fridays that are the 15th".
    runs = next_runs(parse("0 3 15 * 5"), at("2026-01-01T00:00"), 5)
    assert stamps(runs) == [
        "2026-01-02 03:00",  # Friday
        "2026-01-09 03:00",  # Friday
        "2026-01-15 03:00",  # the 15th (a Thursday)
        "2026-01-16 03:00",  # Friday
        "2026-01-23 03:00",  # Friday
    ]


def test_dom_only_when_dow_is_star():
    runs = next_runs(parse("0 3 15 * *"), at("2026-01-01T00:00"), 2)
    assert stamps(runs) == ["2026-01-15 03:00", "2026-02-15 03:00"]


def test_month_lengths():
    # No 31st in February or April.
    runs = next_runs(parse("0 0 31 * *"), at("2026-02-01T00:00"), 2)
    assert stamps(runs) == ["2026-03-31 00:00", "2026-05-31 00:00"]


def test_step_over_range():
    runs = next_runs(parse("1-30/2 * * * *"), at("2026-01-01T00:00"), 4)
    assert stamps(runs) == ["2026-01-01 00:01", "2026-01-01 00:03",
                            "2026-01-01 00:05", "2026-01-01 00:07"]
    runs = next_runs(parse("1-30/2 * * * *"), at("2026-01-01T00:29"), 1)
    assert stamps(runs) == ["2026-01-01 01:01"]


def test_month_names_and_year_rollover():
    runs = next_runs(parse("0 0 1 jan *"), at("2026-06-15T00:00"), 1)
    assert stamps(runs) == ["2027-01-01 00:00"]


def test_last_day_of_month():
    runs = next_runs(parse("0 0 L * *"), at("2026-02-01T00:00"), 2)
    assert stamps(runs) == ["2026-02-28 00:00", "2026-03-31 00:00"]


def test_nth_weekday():
    runs = next_runs(parse("0 0 * * 5#3"), at("2026-01-01T00:00"), 2)
    assert stamps(runs) == ["2026-01-16 00:00", "2026-02-20 00:00"]


def test_last_weekday_of_month():
    runs = next_runs(parse("0 0 * * 1L"), at("2026-01-01T00:00"), 1)
    assert stamps(runs) == ["2026-01-26 00:00"]  # last Monday of Jan 2026


def test_impossible_schedule_returns_empty():
    runs = next_runs(parse("0 0 31 2 *"), at("2026-01-01T00:00"), 3)
    assert runs == []


def test_timezone_is_respected():
    tz = ZoneInfo("Asia/Shanghai")
    start = datetime(2026, 1, 1, 0, 0, tzinfo=tz)
    runs = next_runs(parse("0 9 * * *"), start, 1)
    assert runs[0].utcoffset().total_seconds() == 8 * 3600
    assert stamps(runs) == ["2026-01-01 09:00"]


def test_full_range_dom_still_uses_or():
    # '1-31' covers every day but is written out, so croniter (and cron)
    # treat it as restricted: with a restricted dow the rule is OR,
    # which here means the job runs every day.
    runs = next_runs(parse("0 0 1-31 * 5"), at("2026-01-01T00:00"), 3)
    assert stamps(runs) == ["2026-01-02 00:00", "2026-01-03 00:00",
                            "2026-01-04 00:00"]


def test_full_range_dow_collapses_when_dom_has_a_star():
    # dow '1-7' covers the whole week, and because the dom field
    # contains a '*', croniter collapses dow to '*' -> AND semantics,
    # so only the */4 days run.
    runs = next_runs(parse("0 0 */4 * 1-7"), at("2026-01-01T00:00"), 3)
    assert stamps(runs) == ["2026-01-05 00:00", "2026-01-09 00:00",
                            "2026-01-13 00:00"]


def test_full_range_dow_with_plain_dom_uses_or():
    runs = next_runs(parse("0 0 15 * 0-6"), at("2026-01-01T00:00"), 3)
    assert stamps(runs) == ["2026-01-02 00:00", "2026-01-03 00:00",
                            "2026-01-04 00:00"]
