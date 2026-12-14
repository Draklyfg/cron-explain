"""Command-line interface: explain a cron expression in both languages.

Usage:
    cron-explain "0 3 * * 1-5"
    cron-explain "*/15 * * * *" --count 3 --from 2026-01-01T09:00 --tz Asia/Shanghai
    cron-explain @daily --lang zh

Output language is chosen with --lang: 'en', 'zh' or 'both' (default).
Errors are printed in the same language(s) — never as a traceback.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .explain import explain
from .nextrun import next_runs
from .parser import CronError, parse

_WEEKDAY_ABBR_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_WEEKDAY_ZH = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _err(lang: str, en: str, zh: str) -> None:
    if lang in ("en", "both"):
        print(f"Error: {en}", file=sys.stderr)
    if lang in ("zh", "both"):
        print(f"错误：{zh}", file=sys.stderr)


def _parse_from(text: str, tz: ZoneInfo, lang: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        _err(lang,
             f"could not parse --from {text!r} (expected an ISO datetime "
             "like 2026-01-01T09:00)",
             f"--from 的时间 {text!r} 解析不了（应该是 ISO 格式，例如 2026-01-01T09:00）")
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    try:
        return dt.astimezone(tz)
    except OverflowError:
        # e.g. 9999-12-31T23:59+00:00 converted to a zone ahead of UTC
        # lands in year 10000, which datetime cannot represent.
        _err(lang,
             f"--from {text!r} is too close to the end of the calendar "
             "(year 9999) to convert to the chosen time zone; pick an "
             "earlier time",
             f"--from 的时间 {text!r} 太接近日历的尽头（9999 年），换算到"
             "所选时区时会超出可表示的范围；请选一个更早的时间")
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cron-explain",
        description="Explain a cron expression in plain English and Chinese, "
                    "and show its next run times.")
    parser.add_argument(
        "expression", nargs="+",
        help="the cron expression, e.g. '0 3 * * 1-5' (quote it so the "
             "shell does not expand the '*'s; unquoted fields also work)")
    parser.add_argument("--count", type=int, default=5,
                        help="how many next runs to show (default: 5)")
    parser.add_argument("--from", dest="from_dt", default=None, metavar="ISO",
                        help="start time for the next runs, ISO format "
                             "(default: now)")
    parser.add_argument("--tz", default=None, metavar="ZONE",
                        help="time zone name like Asia/Shanghai (default: local)")
    parser.add_argument("--lang", choices=["en", "zh", "both"], default="both",
                        help="output language (default: both)")
    args = parser.parse_args(argv)
    lang = args.lang

    if args.count < 1:
        _err(lang, "--count must be at least 1", "--count 至少是 1")
        return 2

    if args.tz:
        try:
            tz = ZoneInfo(args.tz)
        except (ZoneInfoNotFoundError, ValueError):
            _err(lang,
                 f"unknown time zone {args.tz!r} (use an IANA name like "
                 "Asia/Shanghai or UTC; on Windows, installing the 'tzdata' "
                 "package provides the zone database)",
                 f"不认识的时区 {args.tz!r}（要用 IANA 时区名，例如 Asia/Shanghai "
                 "或 UTC；Windows 上可能需要安装 tzdata 包提供时区数据）")
            return 2
        tz_name = args.tz
    else:
        local = datetime.now().astimezone()
        tz = local.tzinfo
        tz_name = str(tz)

    # Forgiving input handling: fields may arrive as separate arguments,
    # and a pasted "@reboot" gets an explanation instead of an error.
    raw = " ".join(args.expression).strip()
    if raw.lower() == "@reboot":
        if lang in ("en", "both"):
            print("EN: @reboot runs when the cron daemon starts (for example "
                  "after a reboot). It is not a time schedule, so there are "
                  "no next run times.")
        if lang in ("zh", "both"):
            print("中文：@reboot 是在 cron 服务启动时运行（比如开机之后）。"
                  "它不是按时间的计划，所以没有「下一次运行时间」。")
        return 0

    try:
        expr = parse(raw)
    except CronError as e:
        _err(lang, e.en, e.zh)
        return 2

    if args.from_dt:
        start = _parse_from(args.from_dt, tz, lang)
        if start is None:
            return 2
    else:
        start = datetime.now(tz)

    exp = explain(expr)
    if expr.alias:
        expanded = " ".join(f.raw for f in expr.fields)
        if lang in ("en", "both"):
            print(f"{expr.alias} = {expanded}")
        if lang in ("zh", "both"):
            print(f"{expr.alias} 等同于 {expanded}")
    if lang in ("en", "both"):
        print(f"EN: {exp.en}")
        for note in exp.notes_en:
            print(f"Note: {note}")
    if lang in ("zh", "both"):
        print(f"中文：{exp.zh}")
        for note in exp.notes_zh:
            print(f"注意：{note}")

    try:
        runs = next_runs(expr, start, args.count)
    except OverflowError:
        _err(lang,
             "the start time is too close to the end of the calendar "
             "(year 9999) to compute next runs; pick an earlier --from",
             "起始时间太接近日历的尽头（9999 年），算不出接下来的运行"
             "时间；请把 --from 选得更早一些")
        return 2
    except ValueError as e:  # pragma: no cover - defensive
        _err(lang, str(e), str(e))
        return 2
    from_text = start.strftime("%Y-%m-%d %H:%M")
    if lang == "zh":
        print(f"接下来 {args.count} 次运行（从 {from_text} 起，时区 {tz_name}）：")
    elif lang == "en":
        print(f"Next {args.count} runs (from {from_text}, {tz_name}):")
    else:
        print(f"Next {args.count} runs / 接下来 {args.count} 次运行 "
              f"(from {from_text}, {tz_name}):")
    if not runs:
        hint_en = hint_zh = ""
        if expr.month.values == frozenset({2}) and expr.dom.values \
                and all(d > 29 for d in expr.dom.values) \
                and not expr.dom.dom_last_offsets \
                and not expr.dom.dom_nearest_weekdays \
                and not expr.dom.dom_last_weekday:
            hint_en = " February never has 30 or 31 days."
            hint_zh = " 二月永远不会有 30 日或 31 日。"
        _err(lang,
             "no run times found in the next 40 years — the schedule may "
             f"never fire.{hint_en}",
             f"未来 40 年里一次都不会运行——这个计划可能永远不会触发。{hint_zh}")
        return 1
    for run in runs:
        if lang == "zh":
            label = _WEEKDAY_ZH[run.weekday()]
        else:
            label = _WEEKDAY_ABBR_EN[run.weekday()]
        print(f"  {run.strftime('%Y-%m-%d %H:%M')} {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
