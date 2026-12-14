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


@pytest.mark.parametrize("expression", [
    "0 0 1-31 * 5", "0 0 15 * 0-6", "0 0 */1 * 5",
    "0 0 15 * */1", "0 0 *,15 * 5", "0 0 L * 0-6",
])
def test_full_coverage_side_of_or_rule_means_every_day(expression):
    # Regression: the full-coverage side was silently dropped from
    # the sentence, so a daily job was explained as e.g. Fridays only.
    exp = explain(parse(expression))
    assert exp.en == "At 00:00, every day"
    assert exp.zh == "在 00:00，每天"


def test_collapsed_full_range_is_not_every_day():
    # When the other field contains a '*', a full-coverage field
    # collapses to '*' (AND semantics) — no "every day" here.
    exp = explain(parse("0 0 1-31 * */2"))
    assert "every day" not in exp.en
    assert "Sunday" in exp.en
    exp = explain(parse("0 0 */4 * 1-7"))
    assert "every day" not in exp.en


@pytest.mark.parametrize("expression,en,zh", [
    ("0 0-10/3,20 * * *",
     "At minute 0, at every 3 hours from hour 0 through 10 and hour 20",
     "0 到 10 每 3 小时和20的第 0 分钟"),
    ("0 0 1-10/3,20 * *",
     "At 00:00, every 3 days from day 1 through 10 of the month "
     "and day 20 of the month",
     "在 00:00，每月 1 日至 10 日 每 3 天和每月 20 日"),
    ("0 0 * 1-6/2,12 *",
     "At 00:00, every 2 months from month January through June "
     "and month December",
     "在 00:00，1月 到 6月 每 2 个月和12月"),
    ("0-30/10,45 * * * *",
     "Every 10 minutes from minute 0 through 30 and minute 45 "
     "past the hour",
     "每小时的0 到 30 每 10 分钟和45"),
])
def test_list_step_keeps_its_upper_bound(expression, en, zh):
    # Regression: a step item starting at the field minimum was
    # shortened to "every n", dropping the range it walks.
    exp = explain(parse(expression))
    assert exp.en == en
    assert exp.zh == zh


@pytest.mark.parametrize("expression,en,zh", [
    ("*/100 * * * *", "At 0 minutes past the hour", "每小时整点"),
    ("0 0 */31 * *", "At 00:00, on day 1 of the month",
     "在 00:00，每月 1 日"),
    ("0 0 * */13 *", "At 00:00, in January", "在 00:00，仅在 1月"),
    ("0 0 */2 * *", "At 00:00, on odd-numbered days of the month",
     "在 00:00，每月奇数日"),
    ("*/7 * * * *",
     "At minutes 0, 7, 14, 21, 28, 35, 42, 49 and 56 past the hour",
     "每小时的第 0、7、14、21、28、35、42、49和56 分钟"),
    ("0 */5 * * *", "At minute 0, at hours 0, 5, 10, 15 and 20",
     "0、5、10、15和20 点的第 0 分钟"),
    ("0 0 * */5 *", "At 00:00, in January, June and November",
     "在 00:00，仅在 1月、6月和11月"),
])
def test_step_phrasing_never_claims_a_false_rhythm(expression, en, zh):
    # Steps larger than the cycle, or not dividing it, do not repeat
    # every n units across the boundary — name the real values.
    exp = explain(parse(expression))
    assert exp.en == en
    assert exp.zh == zh


def test_bare_l_in_dow_gets_quartz_note():
    exp = explain(parse("0 0 * * L"))
    assert any("Quartz" in n for n in exp.notes_en)
    assert any("Quartz" in n for n in exp.notes_zh)


def test_seven_note_follows_the_written_token():
    # '*/2' expands over a range ending at 7, but no 7 was written.
    for expression in ["0 0 * * */2", "0 0 * * */7"]:
        exp = explain(parse(expression))
        assert not any("7 means Sunday" in n for n in exp.notes_en)
    # These write a 7 that normalization hides from the items.
    for expression in ["0 0 * * 7/2", "0 0 * * 7#2", "0 0 * * 7L"]:
        exp = explain(parse(expression))
        assert any("7 means Sunday" in n for n in exp.notes_en)
        assert any("7 表示周日" in n for n in exp.notes_zh)


def test_repeated_specials_explained_once():
    exp = explain(parse("0 0 L,L * *"))
    assert exp.en == "At 00:00, the last day of the month"
    assert exp.zh == "在 00:00，每月最后一天"
    exp = explain(parse("0 0 * * 5L,5L"))
    assert exp.en == "At 00:00, the last Friday of the month"


@pytest.mark.parametrize("expression,en,zh", [
    ("5-5 * * * *", "At 5 minutes past the hour", "每小时的第 5 分钟"),
    ("0 5-5 * * *", "At 05:00", "在 05:00"),
    ("* 5-5 * * *", "Every minute, at hour 5", "5 点这一小时的每分钟"),
    ("0 0 5-5 * *", "At 00:00, on day 5 of the month",
     "在 00:00，每月 5 日"),
    ("0 0 * 5-5 *", "At 00:00, in May", "在 00:00，仅在 5月"),
])
def test_degenerate_range_is_a_single_value(expression, en, zh):
    exp = explain(parse(expression))
    assert exp.en == en
    assert exp.zh == zh
