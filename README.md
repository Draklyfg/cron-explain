# cron-explain

**English** | [简体中文](README.zh-CN.md)

[![CI](https://github.com/Draklyfg/cron-explain/actions/workflows/ci.yml/badge.svg)](https://github.com/Draklyfg/cron-explain/actions/workflows/ci.yml)

**Read a cron expression like a sentence — in English and Chinese — and see when it will actually run.**

```console
$ cron-explain "0 3 * * 1-5" --from 2026-12-05T12:00 --tz Asia/Shanghai
EN: At 03:00, Monday through Friday
中文：在 03:00，周一至周五
Next 5 runs / 接下来 5 次运行 (from 2026-12-05 12:00, Asia/Shanghai):
  2026-12-07 03:00 Mon
  2026-12-08 03:00 Tue
  2026-12-09 03:00 Wed
  2026-12-10 03:00 Thu
  2026-12-11 03:00 Fri
```

## Why this exists

Everyone who has written a crontab has stared at something like
`0 3 * * 1-5` and guessed. Half the time the guess is wrong, and the
mistake is only discovered when a job runs at 3 AM on a Sunday — or
doesn't run at all. The worst offender is the day-of-month /
day-of-week rule (see below), which surprises even experienced users.

`cron-explain` turns an expression into a plain sentence, in English
and in Chinese, and lists the next times it will fire, so you can
check what you wrote before cron does it for real. It also tries hard
to tell you *what you did wrong* when an expression doesn't parse —
which field, which value, and what would be valid there.

## Install

```bash
pip install .
```

Pure Python 3.11+, standard library only, no dependencies. (On
Windows, time zone names come from the `tzdata` package if Windows
itself has no zone database — `pip install tzdata` fixes that.)

## Usage

```console
$ cron-explain "*/15 9-17 * * *" --from 2026-12-05T12:00 --tz Asia/Shanghai --count 4
EN: Every 15 minutes, at hours 9 through 17
中文：9 点到 17 点每小时的每 15 分钟
Next 4 runs / 接下来 4 次运行 (from 2026-12-05 12:00, Asia/Shanghai):
  2026-12-05 12:15 Sat
  2026-12-05 12:30 Sat
  2026-12-05 12:45 Sat
  2026-12-05 13:00 Sat
```

Options:

- `--count N` — how many next runs to show (default 5)
- `--from ISO` — start from this moment instead of now,
  e.g. `--from 2026-01-01T09:00`
- `--tz ZONE` — an IANA time zone name like `Asia/Shanghai` or `UTC`
  (default: your local zone)
- `--lang en|zh|both` — output language (default `both`). Error
  messages follow the same choice.

The expression can also be given unquoted, field by field
(`cron-explain 0 3 '*' '*' 1-5`), and stray surrounding quotes from a
copy-paste are forgiven.

## What it understands

Standard 5-field cron, plus the parts of Quartz syntax people
actually paste:

- lists `1,15`, ranges `1-5`, steps `*/15`, `1-30/2`, `5/15`
- month and weekday names, any case: `jan-mar`, `mon-fri`, `Friday`
- aliases `@daily`, `@hourly`, `@weekly`, `@monthly`, `@yearly`,
  `@midnight`
- day-of-week `0` and `7` both mean Sunday
- Quartz specials where they are legal: `L`, `L-3`, `15W`, `LW` in
  day-of-month; `5L`, `5#3`, `?` in day-of-week (and `?` in
  day-of-month). These are **flagged in the output** — standard cron
  will not accept them, and you should know that before pasting them
  into a real crontab.

`@reboot` gets an explanation too (it runs at daemon startup), rather
than a confusing error.

## The day-of-month / day-of-week rule

When both fields are restricted, cron does **not** wait for both to
match — it runs when **either** matches:

```console
$ cron-explain "0 3 15 * 5"
EN: At 03:00, on day 15 of the month, and also Friday
Note: day-of-month and day-of-week are both set, so cron uses OR: ...
中文：在 03:00，每月 15 日，以及周五
注意：日期和星期同时设置时，cron 用的是「或」：...
```

`0 3 15 * 5` runs on the 15th *and* on every Friday — not only on
Fridays that fall on the 15th. cron-explain prints this warning
whenever it applies. The exact rule for when a field counts as
"restricted" follows croniter's expansion semantics (a field that
covers its whole range can still count as restricted; see
*Semantics notes* below).

## Mistakes it catches

The error messages name the field, the offending value and what is
valid — in both languages:

```console
$ cron-explain "0 25 * * *"
Error: field 2 (hour): '25' is out of range 0-23
错误：第 2 个字段（小时）：'25' 超出范围 0-23
```

Built in, among others:

- **6 or 7 fields.** A leading seconds field or a trailing year field
  (Quartz / Spring style) is detected, named, and the corrected
  5-field version is shown.
- **Names in the wrong field.** `jan` in the day-of-week field is
  called out as a month name, and vice versa.
- **Quotes and whitespace** from pasting are stripped automatically.
- **Quartz-only characters** (`?`, `L`, `W`, `#`) are explained, not
  just rejected.
- **Impossible schedules.** `0 0 31 2 *` parses fine but never fires;
  you get told, with a hint when February is the problem.

No error is ever a Python traceback.

## Semantics notes

Next-run results were verified against the reference `croniter`
library over thousands of generated expressions. Two deliberate
differences:

- **Degenerate ranges.** `19-19` (or `19-19/9`) means just `{19}`
  here, as in real cron. croniter currently expands such a field to
  `*` by mistake, which changes the schedule entirely; we follow
  cron instead.
- **Day-of-week steps.** `1/6` walks 1..6 (croniter semantics), so it
  is just Monday; a plain `7` in a value or range still means Sunday,
  and `7/2` is normalized to `0/2` before walking, again like
  croniter.

## Limitations

- Standard 5 fields only — no seconds or year field (the tool tells
  you if you paste one).
- Quartz specials are explained and computed, but they remain
  Quartz-only; the warning in the output is the point.
- Around DST transitions, run times are computed in wall-clock time
  in the chosen zone; a job scheduled inside the spring-forward gap
  is shown at its nominal local time, and in the fall-back repeated
  hour each wall-clock time is listed once — the first pass through
  that hour — not twice.
- The search window for next runs is generous (a Feb-29 schedule is
  found years ahead), but a schedule that can never fire returns an
  explicit "no run times found" message instead of hanging.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/python -m pytest -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
