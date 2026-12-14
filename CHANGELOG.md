# Changelog

**English** | [简体中文](CHANGELOG.zh-CN.md)

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.2] - 2026-12-14

### Fixed

- Explanations no longer contradict the schedule when one side of
  the day-of-month / day-of-week OR rule is written out in full:
  `0 0 1-31 * 5` and `0 0 15 * 0-6` run every day, and now say so
  instead of naming only the Friday / only the 15th.
- Step phrases keep their bounds and stop claiming a rhythm that
  does not exist: `0-10/3` in a list is no longer plain "every 3
  hours", `*/100` minutes is minute 0, `*/31` day-of-month is
  day 1, `*/13` months is January, non-dividing steps such as
  `*/7` minutes list the values that actually occur, and `*/2`
  day-of-month is described as the odd-numbered days (it resets
  every month).
- A field with thousands of digits (value, step, `L-n`, `dW`,
  `d#n`, day-of-week step) now gets the normal bilingual parse
  error instead of leaking the interpreter's int-conversion limit
  as a traceback. Non-ASCII digits in Quartz specials (`L-٢`,
  `١٥W`, `٥#٢`, ...) are rejected like everywhere else.
- The next-run search window is 40 years instead of 10, so rare
  schedules such as the fifth Saturday of February
  (`0 0 * 2 6#5`, next in 2048) are found instead of being
  reported as possibly never firing. Impossible schedules still
  return promptly.
- `--from` near the end of the calendar (year 9999), including
  time-zone conversions that would land in year 10000, now gets a
  bilingual error instead of an `OverflowError` traceback; the
  search horizon is clamped so late-9900s start times work.
- Notes follow what was actually written: a bare `L` in
  day-of-week now carries the Quartz-extension warning, `*/2`
  no longer triggers the "7 means Sunday" note, and `7/2` /
  `7#2` / `7L` now do.
- Repeated specials (`L,L`, `5L,5L`, ...) are explained once, and
  degenerate ranges (`5-5`) are described as the single value.
- The README now documents the fall-back repeated hour: each
  wall-clock time is listed once, not twice.

## [0.1.1] - 2026-12-07

### Fixed

- Non-ASCII digit characters in an expression (a superscript like
  `²`, Arabic-Indic or full-width digits) no longer escape the
  parser as a raw `ValueError`: `str.isdigit()` accepts characters
  that `int()` then rejects, and the CLI printed a Python traceback
  for input like `² * * * *`, breaking the "no error is ever a
  traceback" promise. Such input now gets the normal bilingual
  parse error, in field values, in steps, and in the year-field
  detector for 6-field expressions. Next-run results were also
  re-verified against croniter over roughly 6,500 generated
  expressions (numeric and name-based fields); the only differences
  remain the two deliberate ones documented in the README.

## [0.1.0] - 2026-12-05

### Added

- Plain-language explanations of 5-field cron expressions in English
  and Chinese, plus the next run times (`--count`, `--from`, `--tz`,
  `--lang`).
- Full field syntax: lists, ranges, steps (`*/15`, `1-30/2`, `5/15`),
  month/weekday names in any case, and the `@daily` / `@hourly` /
  `@weekly` / `@monthly` / `@yearly` / `@midnight` aliases.
- Quartz specials where they are legal (`L`, `L-3`, `15W`, `LW`,
  `5L`, `5#3`, `?`), with an explicit note that standard cron does
  not accept them.
- The day-of-month / day-of-week OR rule, implemented with
  croniter-compatible expansion semantics and called out in the
  output whenever both fields are restricted.
- Foolproof validation: bilingual error messages that name the
  field, the value and the valid range; detection of 6- and 7-field
  expressions (seconds / year fields) with the corrected 5-field
  version; names in the wrong field called out by name; pasted
  quotes and stray whitespace forgiven; `@reboot` explained instead
  of rejected; impossible schedules (e.g. February 31) reported
  instead of hanging.
- Next-run computation verified against croniter over thousands of
  generated expressions, including leap years and month ends. The
  two deliberate differences (degenerate ranges like `19-19`, and
  day-of-week step caps) are documented in the README.
