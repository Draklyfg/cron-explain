import pytest

from cron_explain import CronError, parse


def err(expression):
    with pytest.raises(CronError) as excinfo:
        parse(expression)
    return excinfo.value


def test_out_of_range_names_field_and_value():
    e = err("0 25 * * *")
    assert "field 2 (hour)" in e.en and "'25' is out of range 0-23" in e.en
    assert "第 2 个字段（小时）" in e.zh and "超出范围 0-23" in e.zh


def test_minute_out_of_range():
    e = err("99 * * * *")
    assert "field 1 (minute)" in e.en and "0-59" in e.en


def test_wrong_field_count():
    e = err("0 3 * *")
    assert "expected 5 fields" in e.en and "got 4" in e.en
    assert "需要 5 个字段" in e.zh and "漏了一个字段" in e.zh


def test_six_fields_with_seconds():
    e = err("30 0 3 * * 1-5")
    assert "seconds field" in e.en and "'0 3 * * 1-5'" in e.en
    assert "是秒" in e.zh


def test_six_fields_with_year():
    e = err("0 3 * * 1-5 2027")
    assert "year field" in e.en and "'0 3 * * 1-5'" in e.en
    assert "年份字段" in e.zh


def test_seven_fields_quartz():
    e = err("0 0 3 * * 1-5 2027")
    assert "7-field Quartz" in e.en
    assert "标准 5 字段" in e.zh


def test_month_name_in_dow_field_points_out_the_mistake():
    e = err("0 3 * * jan")
    assert "field 5 (day of week)" in e.en
    assert "'jan' is a month name" in e.en
    assert "填错字段" in e.zh


def test_dow_name_in_month_field_points_out_the_mistake():
    e = err("0 3 * mon *")
    assert "field 4 (month)" in e.en
    assert "'mon' is a day-of-week name" in e.en
    assert "填错字段" in e.zh


def test_unknown_name():
    e = err("0 3 * foo *")
    assert "unknown name 'foo'" in e.en and "jan-dec" in e.en


def test_name_in_numeric_field():
    e = err("abc * * * *")
    assert "field 1 (minute)" in e.en and "does not take names" in e.en


def test_step_must_be_positive():
    e = err("*/0 * * * *")
    assert "positive integer" in e.en
    assert "正整数" in e.zh


def test_reversed_range():
    e = err("5-1 * * * *")
    assert "not a valid range" in e.en


def test_empty_list_item():
    e = err("0 3 * * 1,,5")
    assert "empty value in list" in e.en


def test_special_in_wrong_field():
    e = err("L * * * *")
    assert "field 1 (minute)" in e.en and "Quartz" in e.en
    e = err("0 0 * * 15W")
    assert "field 5 (day of week)" in e.en and "'W' is only allowed" in e.en


def test_nth_out_of_range():
    e = err("0 0 * * 5#7")
    assert "between 1 and 5" in e.en


def test_reboot_is_explained_not_cryptic():
    e = err("@reboot")
    assert "runs when the cron daemon starts" in e.en
    assert "开机" in e.zh


def test_unknown_alias():
    e = err("@sometimes")
    assert "unknown alias" in e.en and "@daily" in e.en


def test_empty_expression():
    e = err("   ")
    assert "empty expression" in e.en


def test_non_ascii_digits_are_clean_errors_not_tracebacks():
    # Regression: str.isdigit() accepts characters int() rejects
    # (superscript '²') and non-ASCII digits real cron would not take;
    # these used to escape parse() as a raw ValueError, so the CLI
    # printed a Python traceback instead of an error message.
    for expression in ["² * * * *", "* * * * ²", "*/² * * * *",
                       "١٢ * * * *", "５ * * * *", "0 0 * * ٥/٢"]:
        e = err(expression)
        assert "field" in e.en


def test_field_count_error_with_non_ascii_year_token():
    # Regression: the year-field detector had the same isdigit() hole.
    e = err("0 3 * * 1-5 ²⁰²⁶")
    assert "expected 5 fields" in e.en and "got 6" in e.en


def test_huge_digit_counts_are_clean_errors_not_tracebacks():
    # Regression: a few thousand digits hit the interpreter's int()
    # conversion limit and leaked a raw ValueError.  Every path that
    # turns user digits into an int must cap the digit count first:
    # value, step, L-n, dW, d#n and the day-of-week step forms.
    big = "9" * 5000
    for expression in [f"{big} * * * *", f"*/{big} * * * *",
                       f"0 0 L-{big} * *", f"0 0 {big}W * *",
                       f"0 0 * * 5#{big}", f"0 0 * * 5/{big}",
                       f"0 0 * * {big}/2", f"0 0 * * {big}#2",
                       f"0 0 * * {big}L"]:
        e = err(expression)
        assert "too many digits" in e.en
        assert "位数太多" in e.zh
        assert big not in e.en  # the huge token is not echoed back


def test_non_ascii_digits_in_quartz_specials_are_rejected():
    # Regression: the special-form patterns used \d, which matches
    # non-ASCII digits, so these were accepted while the same digits
    # in a plain field were rejected.
    for expression in ["0 0 L-٢ * *", "0 0 ١٥W * *", "0 0 * * ٥#٢",
                       "0 0 * * ٥L", "0 0 * * ٥/٢"]:
        e = err(expression)
        assert "field" in e.en
