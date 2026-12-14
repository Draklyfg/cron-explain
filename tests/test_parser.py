import pytest

from cron_explain import CronError, parse


def test_list():
    expr = parse("1,15 * * * *")
    assert expr.minute.values == {1, 15}


def test_range():
    expr = parse("0 1-5 * * *")
    assert expr.hour.values == {1, 2, 3, 4, 5}


def test_step_over_whole_field():
    expr = parse("*/15 * * * *")
    assert expr.minute.values == {0, 15, 30, 45}


def test_step_over_range():
    expr = parse("1-30/2 * * * *")
    assert expr.minute.values == set(range(1, 31, 2))


def test_step_from_value():
    expr = parse("5/15 * * * *")
    assert expr.minute.values == {5, 20, 35, 50}


def test_month_names_case_insensitive():
    assert parse("0 0 * JAN *").month.values == {1}
    assert parse("0 0 * jan-mar *").month.values == {1, 2, 3}
    assert parse("0 0 * December *").month.values == {12}


def test_dow_names_case_insensitive():
    assert parse("0 0 * * Mon-Fri").dow.values == {1, 2, 3, 4, 5}
    assert parse("0 0 * * fri").dow.values == {5}
    assert parse("0 0 * * SUN").dow.values == {0}


def test_dow_seven_is_sunday():
    assert parse("0 0 * * 7").dow.values == {0}
    assert parse("0 0 * * 5-7").dow.values == {5, 6, 0}


def test_question_mark_is_star():
    expr = parse("0 0 ? * 5")
    assert expr.dom.star is True
    assert expr.dom.values == set(range(1, 32))


def test_star_flags_for_or_rule():
    # Only a bare "*" (or "?") counts as unrestricted for the OR rule;
    # "*/2" is restricted, matching croniter and the cron man page.
    assert parse("0 0 */2 * *").dom.star is False
    assert parse("0 0 15 * *").dom.star is False
    assert parse("0 0 * * *").dow.star is True
    assert parse("0 0 ? * *").dom.star is True


def test_dom_specials():
    assert parse("0 0 L * *").dom.dom_last_offsets == [0]
    assert parse("0 0 L-3 * *").dom.dom_last_offsets == [3]
    assert parse("0 0 15W * *").dom.dom_nearest_weekdays == [15]
    assert parse("0 0 LW * *").dom.dom_last_weekday is True


def test_dow_specials():
    assert parse("0 0 * * 5L").dow.dow_lasts == [5]
    assert parse("0 0 * * fri#2").dow.dow_nths == [(5, 2)]
    assert parse("0 0 * * L").dow.values == {6}  # bare L = Saturday


@pytest.mark.parametrize("alias,expansion", [
    ("@daily", "0 0 * * *"),
    ("@midnight", "0 0 * * *"),
    ("@hourly", "0 * * * *"),
    ("@weekly", "0 0 * * 0"),
    ("@monthly", "0 0 1 * *"),
    ("@yearly", "0 0 1 1 *"),
    ("@annually", "0 0 1 1 *"),
])
def test_aliases(alias, expansion):
    expr = parse(alias)
    other = parse(expansion)
    assert expr.alias == alias
    for a, b in zip(expr.fields, other.fields):
        assert a.values == b.values


def test_quotes_and_whitespace_are_forgiven():
    assert parse('"0 3 * * 1-5"').hour.values == {3}
    assert parse("'0 3 * * 1-5'").hour.values == {3}
    assert parse("   0    3  *  *  1-5  ").minute.values == {0}


def test_names_that_contain_special_letters():
    # Regression: 'wed' contains a 'W' and 'jul' an 'L' — they are names,
    # not Quartz specials.
    assert parse("0 0 * * wed").dow.values == {3}
    assert parse("0 0 * * WED").dow.values == {3}
    assert parse("0 0 * JUL *").month.values == {7}


def test_dow_value_step_caps_at_saturday():
    # '1/6' walks 1..6 (croniter semantics); the 7 alias for Sunday only
    # applies to plain values and ranges like '5-7'.
    assert parse("0 0 * * 1/6").dow.values == {1}
    assert parse("0 0 * * 2/3").dow.values == {2, 5}
    assert parse("0 0 * * 5-7").dow.values == {5, 6, 0}


def test_degenerate_range_is_a_single_value():
    # '19-19' means just 19 (croniter expands it to '*' — see README).
    assert parse("0 19-19 * * *").hour.values == {19}
    assert parse("0 19-19/9 * * *").hour.values == {19}
    assert parse("0 0 * 12-12 *").month.values == {12}
    assert parse("0 0 * * 7/2").dow.values == {0, 2, 4, 6}
    assert parse("0 0 * * 7/6").dow.values == {0, 6}


def test_repeated_specials_are_deduplicated():
    assert parse("0 0 L,L * *").dom.dom_last_offsets == [0]
    assert parse("0 0 L-3,L-3 * *").dom.dom_last_offsets == [3]
    assert parse("0 0 15W,15W * *").dom.dom_nearest_weekdays == [15]
    assert parse("0 0 * * 5L,5L").dow.dow_lasts == [5]
    assert parse("0 0 * * 5#3,5#3").dow.dow_nths == [(5, 3)]
