# Changelog

**English** | [简体中文](CHANGELOG.zh-CN.md)

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
