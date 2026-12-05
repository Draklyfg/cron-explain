import pytest

from cron_explain import explain, parse


@pytest.mark.parametrize("expression,en,zh", [
    ("* * * * *", "Every minute", "每分钟"),
    ("*/15 * * * *", "Every 15 minutes", "每 15 分钟"),
    ("0 3 * * 1-5", "At 03:00, Monday through Friday", "在 03:00，周一至周五"),
    ("0 * * * *", "At 0 minutes past the hour", "每小时整点"),
    ("30 * * * *", "At 30 minutes past the hour", "每小时的第 30 分钟"),
    ("0 9 * * *", "At 09:00", "在 09:00"),
    ("0 9-17 * * *", "At minute 0, at hours 9 through 17", "9 点到 17 点每小时整点"),
    ("0 0 1 1 *", "At 00:00, on day 1 of the month, in January",
     "在 00:00，每月 1 日，仅在 1月"),
    ("30 4 1,15 * *", "At 04:30, on days 1 and 15 of the month",
     "在 04:30，每月 1 日和15 日"),
    ("0 0 29 2 *", "At 00:00, on day 29 of the month, in February",
     "在 00:00，每月 29 日，仅在 2月"),
    ("0 0 * * 0", "At 00:00, Sunday", "在 00:00，周日"),
    ("0 0 * * 7", "At 00:00, Sunday", "在 00:00，周日"),
    ("0 0 L * *", "At 00:00, the last day of the month", "在 00:00，每月最后一天"),
    ("0 0 * * 5L", "At 00:00, the last Friday of the month",
     "在 00:00，每月最后一个周五"),
    ("0 0 * * 5#3", "At 00:00, the third Friday of the month",
     "在 00:00，每月第三个周五"),
    ("0 0 15W * *", "At 00:00, the weekday nearest day 15 of the month",
     "在 00:00，每月 15 日最近的工作日"),
    ("0 0 3 * 5", "At 00:00, on day 3 of the month, and also Friday",
     "在 00:00，每月 3 日，以及周五"),
])
def test_explanations(expression, en, zh):
    exp = explain(parse(expression))
    assert exp.en == en
    assert exp.zh == zh


def test_or_trap_note():
    exp = explain(parse("0 3 15 * 5"))
    assert any("either one matches" in n for n in exp.notes_en)
    assert any("「或」" in n for n in exp.notes_zh)


def test_no_or_note_when_one_side_is_star():
    exp = explain(parse("0 3 15 * *"))
    assert exp.notes_en == []
    exp = explain(parse("0 3 * * 5"))
    assert exp.notes_en == []


def test_quartz_note():
    exp = explain(parse("0 0 L * *"))
    assert any("Quartz" in n for n in exp.notes_en)
    assert any("Quartz" in n for n in exp.notes_zh)
    exp = explain(parse("0 0 ? * 5"))
    assert any("'?" in n for n in exp.notes_en)


def test_seven_means_sunday_note():
    exp = explain(parse("0 0 * * 7"))
    assert any("7 means Sunday" in n for n in exp.notes_en)
    assert any("7 表示周日" in n for n in exp.notes_zh)
    exp = explain(parse("0 0 * * 0"))
    assert exp.notes_en == []


def test_alias_explanation():
    exp = explain(parse("@weekly"))
    assert exp.en == "At 00:00, Sunday"
    assert exp.zh == "在 00:00，周日"
