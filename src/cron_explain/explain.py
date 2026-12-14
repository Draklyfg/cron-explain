"""Plain-language explanations of a parsed cron expression.

:func:`explain` returns an :class:`Explanation` with the sentence in
English and in Chinese, plus any notes worth calling out — most
importantly the day-of-month / day-of-week OR trap, which is the single
most common cron misunderstanding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field

from .parser import CronExpression, Field, expanded_is_star

MONTHS_EN = ["January", "February", "March", "April", "May", "June",
             "July", "August", "September", "October", "November", "December"]
WEEKDAYS_EN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday",
               "Friday", "Saturday"]  # cron order: 0=Sunday
WEEKDAYS_ZH = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"]
ORDINALS_EN = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
ORDINALS_ZH = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五"}


@dataclass
class Explanation:
    en: str
    zh: str
    notes_en: list[str] = dc_field(default_factory=list)
    notes_zh: list[str] = dc_field(default_factory=list)


def _join_en(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _join_zh(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    if len(parts) == 2:
        return f"{parts[0]}和{parts[1]}"
    return "、".join(parts[:-1]) + "和" + parts[-1]


def _full_set(f: Field) -> frozenset[int]:
    if f.index == 5:
        return frozenset(range(7))
    return frozenset(range(f.lo, f.hi + 1))


def _is_all(f: Field) -> bool:
    return (f.values == _full_set(f) and not f.dom_last_offsets
            and not f.dom_nearest_weekdays and not f.dom_last_weekday
            and not f.dow_lasts and not f.dow_nths)


def _single(f: Field) -> int | None:
    """The only value, however it was written ('5', '5-5', '*/100')."""
    if len(f.values) == 1:
        return next(iter(f.values))
    return None


# Length of one full cycle per field; day-of-month has none, because
# months do not all have the same number of days.
_CYCLE = {1: 60, 2: 24, 4: 12, 5: 7}


def _item_values(item) -> list[int]:
    return list(range(item.start, item.end + 1, item.step or 1))


def _covers_full(f: Field, item) -> bool:
    """Whether a step item walks the field's whole range ('*/n', '0-59/n')."""
    # for day-of-week the natural top is 7, values live in 0..6
    return item.start == f.lo and item.end in (f.hi, f.hi - 1)


def _step_regular(f: Field, step: int) -> bool:
    """Whether 'every n' stays true across the field's cycle boundary.

    '*/15' minutes really is every 15 minutes, but '*/7' minutes is
    0, 7, ..., 56 and then 0 again four minutes later, and '*/100'
    is just minute 0 — calling either 'every n' would mislead.
    Day-of-month steps reset every month, so they are never regular
    in this sense ('*/2' is the odd days, not a 2-day rhythm).
    """
    cycle = _CYCLE.get(f.index)
    return cycle is not None and cycle % step == 0


def _step_full(f: Field) -> int | None:
    """The step if the field is exactly a regular full-range '*/n', n > 1."""
    if len(f.items) == 1:
        item = f.items[0]
        if item.kind == "step" and item.step and item.step > 1 \
                and _covers_full(f, item) and _step_regular(f, item.step):
            return item.step
    return None


def _full_step_irregular(f: Field) -> bool:
    """A lone full-range step that 'every n' would misdescribe."""
    if len(f.items) == 1:
        item = f.items[0]
        return (item.kind == "step" and item.step is not None
                and item.step > 1 and _covers_full(f, item)
                and not _step_regular(f, item.step))
    return False


def _contiguous_arc(values: frozenset[int], cycle: int | None = None) -> tuple[int, int] | None:
    """(start, end) if the sorted values form one unbroken run of >= 3.

    With `cycle` set (day-of-week), the run may wrap around the week.
    """
    vals = sorted(values)
    if len(vals) < 3:
        return None
    if all(vals[i] + 1 == vals[i + 1] for i in range(len(vals) - 1)):
        return vals[0], vals[-1]
    if cycle:
        for start in vals:
            arc = {(start + i) % cycle for i in range(len(vals))}
            if arc == set(vals):
                return start, (start + len(vals) - 1) % cycle
    return None


# ---------------------------------------------------------------------------
# English fragments
# ---------------------------------------------------------------------------

def _num_clause_en(f: Field, singular: str, plural: str, fmt=str) -> str | None:
    """Describe a plain numeric field's values, e.g. 'minutes 1 and 15'."""
    if _is_all(f):
        return None
    step = _step_full(f)
    if step is not None:
        return f"every {step} {plural}"
    single = _single(f)
    if single is not None:
        return f"{singular} {fmt(single)}"
    if len(f.items) == 1 and f.items[0].kind == "range":
        item = f.items[0]
        return f"{plural} {fmt(item.start)} through {fmt(item.end)}"
    if len(f.items) == 1 and f.items[0].kind == "step":
        item = f.items[0]
        if _covers_full(f, item):
            # '*/7' / '*/100': 'every n' would lie across the cycle
            # boundary, so name the values that actually occur.
            return f"{plural} {_join_en([fmt(v) for v in _item_values(item)])}"
        return (f"every {item.step} {plural} from {singular} "
                f"{fmt(item.start)} through {fmt(item.end)}")
    if any(item.kind == "step" for item in f.items):
        phrases = []
        for item in f.items:
            if item.kind == "value":
                phrases.append(f"{singular} {fmt(item.start)}")
            elif item.kind == "range":
                if item.start == item.end:
                    phrases.append(f"{singular} {fmt(item.start)}")
                else:
                    phrases.append(
                        f"{plural} {fmt(item.start)} through {fmt(item.end)}")
            elif item.kind == "step":
                values = _item_values(item)
                if len(values) == 1:
                    phrases.append(f"{singular} {fmt(values[0])}")
                elif _covers_full(f, item) and _step_regular(f, item.step):
                    phrases.append(f"every {item.step} {plural}")
                elif _covers_full(f, item):
                    phrases.append(
                        f"{plural} {_join_en([fmt(v) for v in values])}")
                else:
                    # A bounded step must keep its upper bound:
                    # '0-10/3' is not 'every 3 hours'.
                    phrases.append(
                        f"every {item.step} {plural} from {singular} "
                        f"{fmt(item.start)} through {fmt(item.end)}")
        return _join_en(phrases)
    arc = _contiguous_arc(f.values)
    if arc is not None:
        return f"{plural} {fmt(arc[0])} through {fmt(arc[1])}"
    return f"{plural} {_join_en([fmt(v) for v in sorted(f.values)])}"


def _time_en(expr: CronExpression) -> str:
    m, h = expr.minute, expr.hour
    m_single, h_single = _single(m), _single(h)
    if m_single is not None and h_single is not None:
        return f"At {h_single:02d}:{m_single:02d}"
    if _is_all(m) and _is_all(h):
        return "Every minute"
    m_step = _step_full(m)
    if m_step is not None and _is_all(h):
        return f"Every {m_step} minutes"
    if _is_all(h):
        if m_single is not None:
            unit = "minute" if m_single == 1 else "minutes"
            return f"At {m_single} {unit} past the hour"
        clause = _num_clause_en(m, "minute", "minutes")
        if clause.startswith("every"):
            return f"{clause[0].upper() + clause[1:]} past the hour"
        return f"At {clause} past the hour"
    h_clause = _num_clause_en(h, "hour", "hours")
    if _is_all(m):
        return f"Every minute, at {h_clause}"
    if m_single is not None:
        return f"At minute {m_single}, at {h_clause}"
    m_clause = _num_clause_en(m, "minute", "minutes")
    if m_clause.startswith("every"):
        return f"{m_clause[0].upper() + m_clause[1:]}, at {h_clause}"
    return f"At {m_clause}, at {h_clause}"


def _dow_clause_en(f: Field) -> str | None:
    parts: list[str] = []
    if f.values and not _is_all(f):
        arc = _contiguous_arc(f.values, cycle=7)
        if arc is not None:
            parts.append(f"{WEEKDAYS_EN[arc[0]]} through {WEEKDAYS_EN[arc[1]]}")
        else:
            parts.append(_join_en([WEEKDAYS_EN[v] for v in sorted(f.values)]))
    for last in f.dow_lasts:
        parts.append(f"the last {WEEKDAYS_EN[last]} of the month")
    for weekday, n in f.dow_nths:
        parts.append(f"the {ORDINALS_EN[n]} {WEEKDAYS_EN[weekday]} of the month")
    if not parts:
        return None
    return _join_en(parts)


def _dom_clause_en(f: Field) -> str | None:
    parts: list[str] = []
    if f.values and not _is_all(f):
        if any(item.kind == "step" for item in f.items):
            phrases = []
            for item in f.items:
                if item.kind == "value":
                    phrases.append(f"day {item.start} of the month")
                elif item.kind == "range":
                    if item.start == item.end:
                        phrases.append(f"day {item.start} of the month")
                    else:
                        phrases.append(
                            f"days {item.start} through {item.end} of the month")
                elif item.kind == "step":
                    values = _item_values(item)
                    if len(values) == 1:
                        phrases.append(f"day {values[0]} of the month")
                    elif _covers_full(f, item) and item.step == 1:
                        phrases.append("every day")
                    elif _covers_full(f, item) and item.step == 2:
                        # Resets each month: the odd days, not a rhythm.
                        phrases.append("odd-numbered days of the month")
                    elif _covers_full(f, item):
                        phrases.append(
                            f"days {_join_en([str(v) for v in values])} "
                            "of the month")
                    else:
                        phrases.append(
                            f"every {item.step} days from day {item.start} "
                            f"through {item.end} of the month")
            parts.extend(phrases)
        else:
            single = _single(f)
            arc = _contiguous_arc(f.values)
            if single is not None:
                parts.append(f"day {single} of the month")
            elif arc is not None:
                parts.append(f"days {arc[0]} through {arc[1]} of the month")
            else:
                parts.append(
                    f"days {_join_en([str(v) for v in sorted(f.values)])} of the month")
    for offset in f.dom_last_offsets:
        if offset == 0:
            parts.append("the last day of the month")
        elif offset == 1:
            parts.append("1 day before the last day of the month")
        else:
            parts.append(f"{offset} days before the last day of the month")
    for day in f.dom_nearest_weekdays:
        parts.append(f"the weekday nearest day {day} of the month")
    if f.dom_last_weekday:
        parts.append("the last weekday of the month")
    if not parts:
        return None
    joined = _join_en(parts)
    if all(p.startswith(("day ", "days ")) for p in parts):
        return f"on {joined}"
    return joined if joined.startswith(("the ", "every ")) or "the " in joined[:6] \
        else f"on {joined}"


def _month_clause_en(f: Field) -> str | None:
    if _is_all(f):
        return None
    step = _step_full(f)
    if step is not None:
        return f"every {step} months"
    fmt = lambda v: MONTHS_EN[v - 1]  # noqa: E731
    single = _single(f)
    if single is not None:
        return f"in {fmt(single)}"
    if len(f.items) == 1 and f.items[0].kind == "range":
        item = f.items[0]
        return f"in {fmt(item.start)} through {fmt(item.end)}"
    if len(f.items) == 1 and f.items[0].kind == "step":
        item = f.items[0]
        if _covers_full(f, item):
            return f"in {_join_en([fmt(v) for v in _item_values(item)])}"
        return f"in {fmt(item.start)} through {fmt(item.end)}, every {item.step} months"
    if any(item.kind == "step" for item in f.items):
        return _num_clause_en(f, "month", "months", fmt)
    arc = _contiguous_arc(f.values)
    if arc is not None:
        return f"in {fmt(arc[0])} through {fmt(arc[1])}"
    return f"in {_join_en([fmt(v) for v in sorted(f.values)])}"


# ---------------------------------------------------------------------------
# Chinese fragments
# ---------------------------------------------------------------------------

def _num_clause_zh(f: Field, unit: str, fmt=str) -> str | None:
    """Describe a plain numeric field, e.g. '第 1、15 分钟' style pieces."""
    if _is_all(f):
        return None
    step = _step_full(f)
    if step is not None:
        return f"每 {step} {unit}"
    single = _single(f)
    if single is not None:
        return fmt(single)
    if len(f.items) == 1 and f.items[0].kind == "range":
        item = f.items[0]
        return f"{fmt(item.start)} 到 {fmt(item.end)}"
    if len(f.items) == 1 and f.items[0].kind == "step":
        item = f.items[0]
        if _covers_full(f, item):
            return _join_zh([fmt(v) for v in _item_values(item)])
        return f"{fmt(item.start)} 到 {fmt(item.end)} 每 {item.step} {unit}"
    if any(item.kind == "step" for item in f.items):
        phrases = []
        for item in f.items:
            if item.kind == "value":
                phrases.append(fmt(item.start))
            elif item.kind == "range":
                if item.start == item.end:
                    phrases.append(fmt(item.start))
                else:
                    phrases.append(f"{fmt(item.start)} 到 {fmt(item.end)}")
            elif item.kind == "step":
                values = _item_values(item)
                if len(values) == 1:
                    phrases.append(fmt(values[0]))
                elif _covers_full(f, item) and _step_regular(f, item.step):
                    phrases.append(f"每 {item.step} {unit}")
                elif _covers_full(f, item):
                    phrases.append(_join_zh([fmt(v) for v in values]))
                else:
                    phrases.append(
                        f"{fmt(item.start)} 到 {fmt(item.end)} "
                        f"每 {item.step} {unit}")
        return _join_zh(phrases)
    arc = _contiguous_arc(f.values)
    if arc is not None:
        return f"{fmt(arc[0])} 到 {fmt(arc[1])}"
    return _join_zh([fmt(v) for v in sorted(f.values)])


def _minute_clause_zh(f: Field) -> str:
    step = _step_full(f)
    if step is not None:
        return f"每 {step} 分钟"
    single = _single(f)
    if single is not None:
        return f"第 {single} 分钟"
    body = _num_clause_zh(f, "分钟")
    if _full_step_irregular(f):
        return f"第 {body} 分钟"
    if any(item.kind == "step" for item in f.items):
        return body
    return f"第 {body} 分钟"


def _time_zh(expr: CronExpression) -> str:
    m, h = expr.minute, expr.hour
    m_single, h_single = _single(m), _single(h)
    if m_single is not None and h_single is not None:
        return f"在 {h_single:02d}:{m_single:02d}"
    if _is_all(m) and _is_all(h):
        return "每分钟"
    m_clause = _minute_clause_zh(m)
    if _is_all(h):
        if _step_full(m) is not None:
            return m_clause
        if m_single == 0:
            return "每小时整点"
        return f"每小时的{m_clause}"
    # hour is restricted
    h_step = _step_full(h)
    if h_step is not None:
        if _is_all(m):
            return f"每 {h_step} 小时的每一分钟"
        return f"每 {h_step} 小时的{m_clause}"
    if len(h.items) == 1 and h.items[0].kind == "range" \
            and h.items[0].start != h.items[0].end:
        item = h.items[0]
        if _is_all(m):
            return f"{item.start} 点到 {item.end} 点的每一分钟"
        if m_single == 0:
            return f"{item.start} 点到 {item.end} 点每小时整点"
        return f"{item.start} 点到 {item.end} 点每小时的{m_clause}"
    h_body = _num_clause_zh(h, "小时")
    if _full_step_irregular(h) and _single(h) is None:
        h_body = f"{h_body} 点"
    if _is_all(m):
        return f"{h_body} 点这一小时的每分钟" if _single(h) is not None \
            else f"{h_body}的每一分钟"
    if _single(h) is not None:
        if m_single == 0:
            return f"{h_body} 点整"
        return f"{h_body} 点的{m_clause}"
    return f"{h_body}的{m_clause}"


def _dow_clause_zh(f: Field) -> str | None:
    parts: list[str] = []
    if f.values and not _is_all(f):
        arc = _contiguous_arc(f.values, cycle=7)
        if arc is not None:
            parts.append(f"{WEEKDAYS_ZH[arc[0]]}至{WEEKDAYS_ZH[arc[1]]}")
        else:
            parts.append(_join_zh([WEEKDAYS_ZH[v] for v in sorted(f.values)]))
    for last in f.dow_lasts:
        parts.append(f"每月最后一个{WEEKDAYS_ZH[last]}")
    for weekday, n in f.dow_nths:
        parts.append(f"每月第{ORDINALS_ZH[n]}个{WEEKDAYS_ZH[weekday]}")
    if not parts:
        return None
    return _join_zh(parts)


def _dom_clause_zh(f: Field) -> str | None:
    parts: list[str] = []
    if f.values and not _is_all(f):
        if any(item.kind == "step" for item in f.items):
            for item in f.items:
                if item.kind == "value":
                    parts.append(f"每月 {item.start} 日")
                elif item.kind == "range":
                    if item.start == item.end:
                        parts.append(f"每月 {item.start} 日")
                    else:
                        parts.append(
                            f"每月 {item.start} 日至 {item.end} 日")
                elif item.kind == "step":
                    values = _item_values(item)
                    if len(values) == 1:
                        parts.append(f"每月 {values[0]} 日")
                    elif _covers_full(f, item) and item.step == 1:
                        parts.append("每天")
                    elif _covers_full(f, item) and item.step == 2:
                        parts.append("每月奇数日")
                    elif _covers_full(f, item):
                        parts.append("每月 " + _join_zh(
                            [f"{v} 日" for v in values]))
                    else:
                        parts.append(
                            f"每月 {item.start} 日至 {item.end} 日 "
                            f"每 {item.step} 天")
                elif item.kind == "step":
                    parts.append(
                        f"每月 {item.start} 日至 {item.end} 日每 {item.step} 天")
        else:
            single = _single(f)
            arc = _contiguous_arc(f.values)
            if single is not None:
                parts.append(f"每月 {single} 日")
            elif arc is not None:
                parts.append(f"每月 {arc[0]} 日至 {arc[1]} 日")
            else:
                parts.append(
                    "每月 " + _join_zh([f"{v} 日" for v in sorted(f.values)]))
    for offset in f.dom_last_offsets:
        if offset == 0:
            parts.append("每月最后一天")
        else:
            parts.append(f"每月最后一天之前 {offset} 天")
    for day in f.dom_nearest_weekdays:
        parts.append(f"每月 {day} 日最近的工作日")
    if f.dom_last_weekday:
        parts.append("每月最后一个工作日")
    if not parts:
        return None
    return _join_zh(parts)


def _month_clause_zh(f: Field) -> str | None:
    if _is_all(f):
        return None
    step = _step_full(f)
    if step is not None:
        return f"每 {step} 个月"
    fmt = lambda v: f"{v}月"  # noqa: E731
    single = _single(f)
    if single is not None:
        return f"仅在 {fmt(single)}"
    if len(f.items) == 1 and f.items[0].kind == "range":
        item = f.items[0]
        return f"仅在 {fmt(item.start)}至{fmt(item.end)}"
    if len(f.items) == 1 and f.items[0].kind == "step":
        item = f.items[0]
        if _covers_full(f, item):
            return "仅在 " + _join_zh(
                [fmt(v) for v in _item_values(item)])
        return f"仅在 {fmt(item.start)}至{fmt(item.end)}，每 {item.step} 个月"
    if any(item.kind == "step" for item in f.items):
        return _num_clause_zh(f, "个月", fmt)
    arc = _contiguous_arc(f.values)
    if arc is not None:
        return f"仅在 {fmt(arc[0])}至{fmt(arc[1])}"
    return f"仅在 {_join_zh([fmt(v) for v in sorted(f.values)])}"


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def _uses_quartz_extensions(expr: CronExpression) -> list[str]:
    used = []
    raws = {f.index: f.raw for f in expr.fields}
    if any("?" in r for r in raws.values()):
        used.append("?")
    # A bare 'L' in day-of-week (Saturday) leaves no special behind in
    # the parsed field, so it has to be spotted in the raw text.
    dow_bare_l = any(item.upper() == "L"
                     for item in expr.dow.raw.split(","))
    if expr.dom.dom_last_offsets or expr.dom.dom_last_weekday \
            or expr.dow.dow_lasts or dow_bare_l:
        used.append("L")
    if expr.dom.dom_nearest_weekdays or expr.dom.dom_last_weekday:
        used.append("W")
    if expr.dow.dow_nths:
        used.append("#")
    return used


def _uses_seven_for_sunday(expr: CronExpression) -> bool:
    """Whether the user actually wrote a 7 meaning Sunday.

    Judged on the raw tokens, not the expanded items: '*/2' expands
    over a range ending at 7 without the user writing one, while
    '7/2' and '7#2' normalize the 7 away before it reaches an item.
    Only the part before any '/' counts, so a step of 7 ('*/7')
    does not trigger it either.
    """
    for item in expr.dow.raw.split(","):
        base = item.split("/")[0]
        if re.search(r"(?<![0-9])0*7(?=$|[-#Ll])", base):
            return True
    return False


def _dom_every_day(f: Field) -> bool:
    """Whether the day-of-month side matches every calendar day."""
    if f.values == frozenset(range(1, 32)):
        return True
    # Days 1-30 plus 'L' also cover the 31st of a long month.
    return 0 in f.dom_last_offsets and \
        frozenset(range(1, 31)) <= f.values


def _dow_every_day(f: Field) -> bool:
    return f.values == frozenset(range(7))


def explain(expr: CronExpression) -> Explanation:
    time_en = _time_en(expr)
    time_zh = _time_zh(expr)
    dom_en, dow_en = _dom_clause_en(expr.dom), _dow_clause_en(expr.dow)
    dom_zh, dow_zh = _dom_clause_zh(expr.dom), _dow_clause_zh(expr.dow)
    month_en = _month_clause_en(expr.month)
    month_zh = _month_clause_zh(expr.month)

    both_restricted = not expanded_is_star(expr.dom, expr.dow) \
        and not expanded_is_star(expr.dow, expr.dom)

    # Both sides restricted means OR — so if one side, though written
    # out in full ('1-31', '0-6', '*/1', ...), actually matches every
    # day, the job runs every day.  Naming only the other side
    # ('Friday', 'day 15') would state the opposite of the truth.
    every_day = both_restricted and (_dom_every_day(expr.dom)
                                     or _dow_every_day(expr.dow))

    en_parts = [time_en]
    zh_parts = [time_zh]
    if every_day:
        en_parts.append("every day")
        zh_parts.append("每天")
    elif dom_en and dow_en:
        en_parts.append(f"{dom_en}, and also {dow_en}")
        zh_parts.append(f"{dom_zh}，以及{dow_zh}")
    elif dom_en:
        en_parts.append(dom_en)
        zh_parts.append(dom_zh)
    elif dow_en:
        en_parts.append(dow_en)
        zh_parts.append(dow_zh)
    if month_en:
        en_parts.append(month_en)
        zh_parts.append(month_zh)

    notes_en: list[str] = []
    notes_zh: list[str] = []
    if both_restricted and (dom_en or expr.dom.values or expr.dom.dom_last_offsets
                             or expr.dom.dom_nearest_weekdays or expr.dom.dom_last_weekday) \
            and (dow_en or expr.dow.values or expr.dow.dow_lasts or expr.dow.dow_nths):
        notes_en.append(
            "day-of-month and day-of-week are both set, so cron uses OR: the "
            "job runs when either one matches, not only when both do. This is "
            "the classic cron trap — '0 3 15 * 5' runs on the 15th AND on "
            "every Friday, not just on Fridays that fall on the 15th.")
        notes_zh.append(
            "日期和星期同时设置时，cron 用的是「或」：任意一个满足就会运行，"
            "不是两个都满足才运行。这是 cron 最经典的坑——'0 3 15 * 5' 是在"
            "每月 15 日和每个周五都运行，而不是只在「15 日恰好是周五」时运行。")
    quartz = _uses_quartz_extensions(expr)
    if quartz:
        chars = ", ".join(f"'{c}'" for c in quartz)
        chars_zh = "、".join(f"'{c}'" for c in quartz)
        notes_en.append(
            f"this expression uses Quartz extensions ({chars}) that are not "
            "part of standard cron — Vixie cron / cronie and most system "
            "crontabs will reject them.")
        notes_zh.append(
            f"这个表达式用到了 Quartz 扩展（{chars_zh}），它们不属于标准 cron"
            "——Vixie cron / cronie 和大多数系统 crontab 都会拒绝这种写法。")
    if _uses_seven_for_sunday(expr):
        notes_en.append(
            "day-of-week 7 means Sunday — in cron, 0 and 7 are the same day.")
        notes_zh.append("星期字段里的 7 表示周日——在 cron 里 0 和 7 是同一天。")

    return Explanation(
        en=", ".join(en_parts),
        zh="，".join(zh_parts),
        notes_en=notes_en,
        notes_zh=notes_zh,
    )
