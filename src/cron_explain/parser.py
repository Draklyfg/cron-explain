"""Parsing and validation for 5-field cron expressions.

A parsed expression is a :class:`CronExpression` holding one
:class:`Field` per cron field.  Each field keeps the set of matching
values (for the plain syntax) plus any Quartz-style specials that apply
to the day-of-month / day-of-week fields (``L``, ``W``, ``#``, ``?``).

Every validation failure raises :class:`CronError` carrying the message
in English *and* Chinese, naming the field, the offending value and
what would be valid.  The CLI picks which language(s) to show.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field


class CronError(ValueError):
    """A parse/validation failure, with the message in both languages."""

    def __init__(self, en: str, zh: str | None = None):
        super().__init__(en)
        self.en = en
        self.zh = zh if zh is not None else en


MONTH_NAMES = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

# Cron day-of-week numbering: Sunday=0 .. Saturday=6 (7 is also Sunday).
DOW_NAMES = {
    "sun": 0, "sunday": 0,
    "mon": 1, "monday": 1,
    "tue": 2, "tuesday": 2,
    "wed": 3, "wednesday": 3,
    "thu": 4, "thursday": 4,
    "fri": 5, "friday": 5,
    "sat": 6, "saturday": 6,
}

ALIASES = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


@dataclass
class Item:
    """One comma-separated piece of a field, kept for explanations."""

    kind: str  # "all" | "value" | "range" | "step"
    start: int | None = None  # value, or range start
    end: int | None = None    # range end (for "step": the range it walks)
    step: int | None = None


@dataclass
class Field:
    index: int          # 1..5
    label: str          # "minute", "hour", "day of month", ...
    label_zh: str       # "分钟", "小时", "日期", ...
    raw: str
    lo: int
    hi: int
    values: frozenset[int] = frozenset()
    items: list[Item] = dc_field(default_factory=list)
    star: bool = False  # exactly "*" or "?" — drives the dom/dow OR rule
    # day-of-month specials
    dom_last_offsets: list[int] = dc_field(default_factory=list)  # L, L-3
    dom_nearest_weekdays: list[int] = dc_field(default_factory=list)  # 15W
    dom_last_weekday: bool = False  # LW
    # day-of-week specials
    dow_lasts: list[int] = dc_field(default_factory=list)   # 5L (cron numbering)
    dow_nths: list[tuple[int, int]] = dc_field(default_factory=list)  # 5#3


@dataclass
class CronExpression:
    raw: str
    minute: Field
    hour: Field
    dom: Field
    month: Field
    dow: Field
    alias: str | None = None

    @property
    def fields(self) -> tuple[Field, Field, Field, Field, Field]:
        return (self.minute, self.hour, self.dom, self.month, self.dow)


def expanded_is_star(f: "Field", other: "Field") -> bool:
    """Whether this field collapses to '*' for the dom/dow OR decision.

    Mirrors croniter's expansion rule: a field whose values cover the
    whole range still counts as *restricted* (so the OR rule applies)
    unless the other field's raw text contains a '*', in which case it
    collapses to '*' and the day rule becomes AND.
    """
    if f.raw in ("*", "?"):
        return True
    if f.index == 3:
        full = frozenset(range(1, 32))
    elif f.index == 5:
        full = frozenset(range(7))
    else:
        return False
    return f.values == full and "*" in other.raw


# (label_en, label_zh, lo, hi, names-or-None)
_FIELD_DEFS = [
    ("minute", "分钟", 0, 59, None),
    ("hour", "小时", 0, 23, None),
    ("day of month", "日期", 1, 31, None),
    ("month", "月份", 1, 12, MONTH_NAMES),
    ("day of week", "星期", 0, 7, DOW_NAMES),
]


def _fail(f: Field, en: str, zh: str) -> CronError:
    return CronError(
        f"field {f.index} ({f.label}): {en}",
        f"第 {f.index} 个字段（{f.label_zh}）：{zh}",
    )


def _is_uint(text: str) -> bool:
    """True only for plain ASCII digits.

    ``str.isdigit`` also accepts characters ``int()`` then rejects
    (superscripts like '²') — which used to leak a raw ValueError out
    of the parser — and digit characters from other scripts, which
    real cron would not accept either.
    """
    return text.isascii() and text.isdigit()


# Far above anything a cron field can mean, far below the interpreter's
# own limit on int() string conversion (which raises a bare ValueError
# for a few thousand digits — that used to leak out as a traceback).
_MAX_DIGITS = 18


def _capped_int(f: Field, text: str) -> int:
    """int() for user-supplied digits, with a sane digit-count cap.

    Leading zeros do not count towards the cap, so '0005' is just 5.
    The offending text is not echoed back: it may be thousands of
    digits long.
    """
    significant = text.lstrip("0") or "0"
    if len(significant) > _MAX_DIGITS:
        raise _fail(f,
                    "a number here has far too many digits — no cron "
                    "value or step is anywhere near that large",
                    "这里有个数字的位数太多了——cron 的值和步长都不可能"
                    "有这么大")
    return int(significant)


def _append_unique(values: list, value) -> None:
    if value not in values:
        values.append(value)


def _resolve(f: Field, token: str, names: dict | None,
             hint_en: str, hint_zh: str) -> int:
    """Turn one endpoint token (number or name) into an int, or fail well."""
    token = token.strip()
    if not token:
        raise _fail(f,
                    "empty value in list (check for doubled or trailing commas)",
                    "列表里有空值（检查一下有没有连续的逗号，或者结尾多了个逗号）")
    if _is_uint(token):
        value = _capped_int(f, token)
    elif token.isalpha():
        if names is None:
            raise _fail(f,
                        f"{token!r} is not a number; this field does not take names",
                        f"{token!r} 不是数字；这个字段不能填名字")
        value = names.get(token.lower())
        if value is None:
            other = ""
            other_zh = ""
            if names is MONTH_NAMES and token.lower() in DOW_NAMES:
                other = f"; {token!r} is a day-of-week name — wrong field?"
                other_zh = f"；{token!r} 是星期的名字，填错字段了？"
            elif names is DOW_NAMES and token.lower() in MONTH_NAMES:
                other = f"; {token!r} is a month name — wrong field?"
                other_zh = f"；{token!r} 是月份的名字，填错字段了？"
            raise _fail(f,
                        f"unknown name {token!r} (expected {hint_en}){other}",
                        f"不认识的名字 {token!r}（这里应该填{hint_zh}）{other_zh}")
    else:
        raise _fail(f, f"could not parse {token!r}", f"无法解析 {token!r}")
    if not (f.lo <= value <= f.hi):
        raise _fail(f,
                    f"{token!r} is out of range {f.lo}-{f.hi}",
                    f"{token!r} 超出范围 {f.lo}-{f.hi}")
    return value


def _parse_step(f: Field, item: str) -> tuple[str, int | None]:
    """Split 'base/step'.  Returns (base, step-or-None)."""
    if "/" not in item:
        return item, None
    base, _, step_text = item.partition("/")
    if not _is_uint(step_text):
        raise _fail(f,
                    f"bad step in {item!r} (expected something like '*/15' or '1-30/2')",
                    f"{item!r} 里的步长写错了（应该是 '*/15' 或 '1-30/2' 这种形式）")
    step = _capped_int(f, step_text)
    if step <= 0:
        raise _fail(f,
                    f"step in {item!r} must be a positive integer, got {step}",
                    f"{item!r} 的步长必须是正整数，你写的是 {step}")
    return base, step


def _parse_numeric_item(f: Field, item: str, names: dict | None,
                        hint_en: str, hint_zh: str) -> tuple[Item, set[int]]:
    """Parse one plain item: '*', 'a', 'a-b', each with an optional '/step'."""
    base, step = _parse_step(f, item)
    if base == "*":
        start, end = f.lo, f.hi
        kind = "step" if step is not None else "all"
        values = set(range(start, end + 1, step or 1))
        return Item(kind, start, end, step), values
    if "-" in base:
        a_text, _, b_text = base.partition("-")
        a = _resolve(f, a_text, names, hint_en, hint_zh)
        b = _resolve(f, b_text, names, hint_en, hint_zh)
        if a > b:
            raise _fail(f,
                        f"{base!r} is not a valid range (start {a} is greater than end {b})",
                        f"{base!r} 不是合法的范围（起点 {a} 比终点 {b} 还大）")
        values = set(range(a, b + 1, step or 1))
        kind = "step" if step is not None else "range"
        return Item(kind, a, b, step), values
    value = _resolve(f, base, names, hint_en, hint_zh)
    if step is not None:
        # '5/15' walks from 5 to the top of the field, like cronie does.
        values = set(range(value, f.hi + 1, step))
        return Item("step", value, f.hi, step), values
    return Item("value", value), {value}


def _split_items(f: Field) -> list[str]:
    items = f.raw.split(",")
    for item in items:
        if item == "":
            raise _fail(f,
                        "empty value in list (check for doubled or trailing commas)",
                        "列表里有空值（检查一下有没有连续的逗号，或者结尾多了个逗号）")
    return items


def _make_field(index: int, raw: str) -> Field:
    label, label_zh, lo, hi, _ = _FIELD_DEFS[index - 1]
    return Field(index=index, label=label, label_zh=label_zh, raw=raw, lo=lo, hi=hi)


def _parse_plain_field(index: int, raw: str) -> Field:
    _, _, _, _, names = _FIELD_DEFS[index - 1]
    hint_en = "jan-dec" if index == 4 else "0-7"
    hint_zh = "月份名 jan-dec" if index == 4 else "0-7"
    f = _make_field(index, raw)
    if raw in ("*", "?"):
        if raw == "?" and index not in (3, 5):
            raise _fail(f,
                        "'?' is only allowed in the day of month and day of week fields",
                        "'?' 只能用在日期和星期字段")
        f.star = True
        f.values = frozenset(range(f.lo, f.hi + 1))
        f.items = [Item("all", f.lo, f.hi)]
        return f
    values: set[int] = set()
    for item_text in _split_items(f):
        try:
            item, item_values = _parse_numeric_item(f, item_text, names, hint_en, hint_zh)
        except CronError:
            if (not item_text.isalpha() or item_text.upper() in ("L", "W", "LW")) \
                    and any(c in item_text.upper() for c in "LW#"):
                raise _fail(
                    f,
                    f"{item_text!r}: 'L', 'W' and '#' are Quartz extensions that "
                    "only appear in the day of month and day of week fields",
                    f"{item_text!r}：'L'、'W'、'#' 是 Quartz 扩展，只能出现在"
                    "日期和星期字段")
            raise
        f.items.append(item)
        values |= item_values
    f.values = frozenset(values)
    return f


def _parse_dom(index: int, raw: str) -> Field:
    f = _make_field(index, raw)
    if raw in ("*", "?"):
        f.star = True
        f.values = frozenset(range(f.lo, f.hi + 1))
        f.items = [Item("all", f.lo, f.hi)]
        return f
    values: set[int] = set()
    for item_text in _split_items(f):
        upper = item_text.upper()
        if upper == "L":
            _append_unique(f.dom_last_offsets, 0)
            continue
        if upper == "LW":
            f.dom_last_weekday = True
            continue
        m = re.fullmatch(r"L-([0-9]+)", upper)
        if m:
            offset = _capped_int(f, m.group(1))
            if offset > 30:
                raise _fail(f,
                            f"{item_text!r}: the offset in 'L-n' must be between 0 and 30",
                            f"{item_text!r}：'L-n' 里的 n 要在 0 到 30 之间")
            _append_unique(f.dom_last_offsets, offset)
            continue
        m = re.fullmatch(r"([0-9]+)W", upper)
        if m:
            day = _capped_int(f, m.group(1))
            if not (1 <= day <= 31):
                raise _fail(f,
                            f"{item_text!r}: the day in 'dW' must be between 1 and 31",
                            f"{item_text!r}：'dW' 里的日期要在 1 到 31 之间")
            _append_unique(f.dom_nearest_weekdays, day)
            continue
        try:
            item, item_values = _parse_numeric_item(f, item_text, None, "", "")
        except CronError:
            if (not item_text.isalpha() or item_text.upper() in ("L", "W", "LW")) \
                    and any(c in upper for c in "LW#"):
                raise _fail(
                    f,
                    f"could not parse {item_text!r} (day of month specials look "
                    "like 'L', 'L-3', '15W' or 'LW')",
                    f"无法解析 {item_text!r}（日期字段的特殊写法是 'L'、'L-3'、"
                    "'15W'、'LW'）")
            raise
        f.items.append(item)
        values |= item_values
    f.values = frozenset(values)
    return f


def _parse_dow(index: int, raw: str) -> Field:
    _, _, _, _, names = _FIELD_DEFS[index - 1]
    f = _make_field(index, raw)
    if raw in ("*", "?"):
        f.star = True
        f.values = frozenset(range(7))
        f.items = [Item("all", 0, 6)]
        return f
    values: set[int] = set()
    for item_text in _split_items(f):
        upper = item_text.upper()
        if upper == "L":
            values.add(6)  # a bare 'L' in day-of-week means Saturday
            f.items.append(Item("value", 6))
            continue
        m = re.fullmatch(r"([A-Za-z]+|[0-9]+)#([0-9]+)", item_text)
        if m:
            weekday = _resolve(f, m.group(1), names, "sun-sat", "星期名 sun-sat") % 7
            n = _capped_int(f, m.group(2))
            if not (1 <= n <= 5):
                raise _fail(f,
                            f"{item_text!r}: the number in 'd#n' must be between 1 and 5",
                            f"{item_text!r}：'d#n' 里的 n 要在 1 到 5 之间")
            _append_unique(f.dow_nths, (weekday, n))
            continue
        m = re.fullmatch(r"([A-Za-z]+|[0-9]+)L", item_text, re.IGNORECASE)
        if m and "/" not in item_text and "-" not in item_text \
            and item_text.lower() not in MONTH_NAMES:
            weekday = _resolve(f, m.group(1), names, "sun-sat", "星期名 sun-sat") % 7
            _append_unique(f.dow_lasts, weekday)
            continue
        if "#" in item_text:
            raise _fail(
                f,
                f"could not parse {item_text!r} (the '#' form looks like '5#3' "
                "for the third Friday)",
                f"无法解析 {item_text!r}（'#' 的写法像 '5#3'，表示第三个周五）")
        if re.fullmatch(r"[0-9]+W|LW", upper):
            raise _fail(f,
                        f"{item_text!r}: 'W' is only allowed in the day of month field",
                        f"{item_text!r}：'W' 只能用在日期字段")
        m = re.fullmatch(r"([A-Za-z]+|[0-9]+)/([0-9]+)", item_text)
        if m:
            # 'mon/2' style: walk from the value to Saturday (6), the same
            # cap croniter uses; a leading 7 is Sunday and is normalized
            # to 0 before walking, so '7/2' means {0, 2, 4, 6}.
            start = _resolve(f, m.group(1), names, "sun-sat", "星期名 sun-sat")
            step = _capped_int(f, m.group(2))
            if step <= 0:
                raise _fail(f,
                            f"step in {item_text!r} must be a positive integer, "
                            f"got {step}",
                            f"{item_text!r} 的步长必须是正整数，你写的是 {step}")
            walked = set(range(start % 7, 7, step))
            f.items.append(Item("step", start % 7, 6, step))
            values |= walked
            continue
        item, item_values = _parse_numeric_item(f, item_text, names, "sun-sat", "星期名 sun-sat")
        f.items.append(item)
        values |= {v % 7 for v in item_values}
    f.values = frozenset(values)
    return f


def _parse_five(parts: list[str], original: str, alias: str | None) -> CronExpression:
    minute = _parse_plain_field(1, parts[0])
    hour = _parse_plain_field(2, parts[1])
    dom = _parse_dom(3, parts[2])
    month = _parse_plain_field(4, parts[3])
    dow = _parse_dow(5, parts[4])
    return CronExpression(
        raw=original, minute=minute, hour=hour, dom=dom,
        month=month, dow=dow, alias=alias,
    )


def _try_five(parts: list[str]) -> bool:
    try:
        _parse_five(parts, " ".join(parts), None)
        return True
    except CronError:
        return False


def _looks_like_year(token: str) -> bool:
    for piece in token.split(","):
        base = piece.split("/")[0]
        for endpoint in base.split("-"):
            if not (_is_uint(endpoint) and len(endpoint) == 4
                    and 1970 <= int(endpoint) <= 2099):
                return False
    return True


def _field_count_error(parts: list[str], original: str) -> CronError:
    n = len(parts)
    fields_en = "minute hour day-of-month month day-of-week"
    fields_zh = "分钟 小时 日期 月份 星期"
    if n == 6:
        if _try_five(parts[1:]):
            rest = " ".join(parts[1:])
            return CronError(
                f"this looks like a 6-field expression with a seconds field "
                f"({parts[0]!r}) at the front — Quartz/Spring style. This tool "
                f"takes the standard 5 fields; drop the seconds field: '{rest}'",
                f"这看起来是带秒的 6 字段表达式（Quartz / Spring 风格），最前面的 "
                f"{parts[0]!r} 是秒。这个工具用的是标准 5 字段，把秒去掉就行：'{rest}'")
        if _try_five(parts[:5]) and _looks_like_year(parts[5]):
            rest = " ".join(parts[:5])
            return CronError(
                f"this looks like a 5-field expression plus a year field "
                f"({parts[5]!r}) at the end. Standard cron has no year field; "
                f"drop it: '{rest}'",
                f"这看起来是 5 字段表达式末尾多了一个年份字段（{parts[5]!r}）。"
                f"标准 cron 没有年份字段，去掉它就行：'{rest}'")
        return CronError(
            f"expected 5 fields ({fields_en}), got 6 in {original!r}. If the "
            "first field is seconds or the last one is a year, remove it — "
            "this tool uses the standard 5 fields",
            f"需要 5 个字段（{fields_zh}），你给了 6 个：{original!r}。如果第一个"
            "是秒、最后一个是年份，去掉它就行——这个工具用的是标准 5 字段")
    if n == 7:
        if _try_five(parts[1:6]):
            rest = " ".join(parts[1:6])
            return CronError(
                f"this looks like a 7-field Quartz expression with both a "
                f"seconds field ({parts[0]!r}) and a year field ({parts[6]!r}). "
                f"This tool takes the standard 5 fields; drop both: '{rest}'",
                f"这看起来是 7 字段的 Quartz 表达式，带了秒（{parts[0]!r}）和年份"
                f"（{parts[6]!r}）。这个工具用的是标准 5 字段，两个都去掉：'{rest}'")
        return CronError(
            f"expected 5 fields ({fields_en}), got 7 in {original!r}. Seven "
            "fields usually means a Quartz expression with seconds and year — "
            "this tool uses the standard 5 fields",
            f"需要 5 个字段（{fields_zh}），你给了 7 个：{original!r}。7 个字段"
            "通常是带秒和年份的 Quartz 写法——这个工具用的是标准 5 字段")
    missing_en = "; a field seems to be missing" if n < 5 else ""
    missing_zh = "；是不是漏了一个字段" if n < 5 else ""
    return CronError(
        f"expected 5 fields ({fields_en}), got {n} in {original!r}{missing_en}",
        f"需要 5 个字段（{fields_zh}），你给了 {n} 个：{original!r}{missing_zh}")


_QUOTE_PAIRS = {'"': '"', "'": "'", "“": "”", "‘": "’"}


def _clean_input(expression: str) -> str:
    """Forgive the usual paste accidents: quotes, odd spaces, full-width spaces."""
    text = expression.replace("\u3000", " ").strip()
    if len(text) >= 2 and text[0] in _QUOTE_PAIRS and text[-1] == _QUOTE_PAIRS[text[0]]:
        text = text[1:-1].strip()
    return text


def parse(expression: str) -> CronExpression:
    """Parse a cron expression (or an @alias) into a CronExpression."""
    text = _clean_input(expression)
    if not text:
        raise CronError(
            "empty expression (expected 5 fields like '0 3 * * 1-5')",
            "表达式为空（需要 5 个字段，例如 '0 3 * * 1-5'）")
    alias = None
    if text.startswith("@"):
        key = text.lower()
        if key == "@reboot":
            raise CronError(
                "@reboot runs when the cron daemon starts (for example after "
                "a reboot); it is not a time-based schedule, so there are no "
                "next run times",
                "@reboot 是在 cron 服务启动时运行（比如开机之后），不是按时间的"
                "计划，所以没有「下一次运行时间」")
        if key not in ALIASES:
            known = ", ".join(sorted(ALIASES))
            raise CronError(
                f"unknown alias {text!r} (known aliases: {known})",
                f"不认识的别名 {text!r}（可用的别名有：{known}）")
        alias = key
        text = ALIASES[key]
    parts = text.split()
    if len(parts) != 5:
        raise _field_count_error(parts, text)
    return _parse_five(parts, _clean_input(expression), alias)
