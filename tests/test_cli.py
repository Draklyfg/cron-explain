from cron_explain.cli import main

FROM = ["--from", "2026-12-05T12:00", "--tz", "UTC"]


def test_basic_run(capsys):
    rc = main(["0 3 * * 1-5", *FROM])
    out = capsys.readouterr().out
    assert rc == 0
    assert "At 03:00, Monday through Friday" in out
    assert "在 03:00，周一至周五" in out
    assert "2026-12-07 03:00" in out  # 2026-12-05 is a Saturday


def test_unquoted_fields_are_joined(capsys):
    rc = main(["0", "3", "*", "*", "1-5", *FROM])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Monday through Friday" in out


def test_lang_zh_only(capsys):
    rc = main(["0 3 * * *", "--lang", "zh", *FROM])
    out = capsys.readouterr().out
    assert rc == 0
    assert "中文" in out and "EN:" not in out


def test_lang_en_only(capsys):
    rc = main(["0 3 * * *", "--lang", "en", *FROM])
    out = capsys.readouterr().out
    assert rc == 0
    assert "EN:" in out and "中文" not in out


def test_reboot_gets_an_explanation(capsys):
    rc = main(["@reboot"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "cron daemon starts" in out
    assert "开机" in out


def test_invalid_expression_exit_code_and_message(capsys):
    rc = main(["0 25 * * *"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "field 2 (hour)" in captured.err
    assert "第 2 个字段（小时）" in captured.err


def test_unknown_timezone(capsys):
    rc = main(["0 3 * * *", "--tz", "Not/AZone"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "unknown time zone" in captured.err


def test_bad_from_value(capsys):
    rc = main(["0 3 * * *", "--from", "next tuesday-ish"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "could not parse --from" in captured.err


def test_impossible_schedule(capsys):
    rc = main(["0 0 31 2 *", *FROM])
    captured = capsys.readouterr()
    assert rc == 1
    assert "February never has 30 or 31 days" in captured.err
    assert "二月永远不会有" in captured.err


def test_count_must_be_positive(capsys):
    rc = main(["0 3 * * *", "--count", "0"])
    assert rc == 2


def test_non_ascii_digit_input_is_an_error_not_a_traceback(capsys):
    # Regression: '²' passed str.isdigit() but not int(), escaping
    # main() as a raw ValueError and printing a traceback.
    rc = main(["² * * * *"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "Error:" in captured.err and "Traceback" not in captured.err


def test_from_at_calendar_end_is_an_error_not_a_traceback(capsys):
    rc = main(["0 0 * * *", "--from", "9999-12-31T23:59", "--tz", "UTC"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "year 9999" in captured.err
    assert "9999 年" in captured.err
    assert "Traceback" not in captured.err


def test_from_conversion_past_calendar_end_is_an_error(capsys):
    # 9999-12-31T23:59+00:00 in Asia/Shanghai is already year 10000.
    rc = main(["0 0 * * *", "--from", "9999-12-31T23:59+00:00",
               "--tz", "Asia/Shanghai"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "year 9999" in captured.err
    assert "Traceback" not in captured.err


def test_from_in_the_9900s_works(capsys):
    rc = main(["0 0 * * *", "--from", "9990-01-01", "--tz", "UTC"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "9990-01-02 00:00" in out


def test_impossible_schedule_message_names_the_window(capsys):
    rc = main(["0 0 31 2 *", *FROM])
    captured = capsys.readouterr()
    assert rc == 1
    assert "next 40 years" in captured.err
    assert "未来 40 年" in captured.err


def test_huge_digit_input_is_an_error_not_a_traceback(capsys):
    rc = main(["9" * 5000 + " * * * *"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "too many digits" in captured.err
    assert "Traceback" not in captured.err
