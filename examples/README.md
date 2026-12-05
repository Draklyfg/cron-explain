# Examples

**English** | [简体中文](README.zh-CN.md)

Real runs of the tool. Times were produced with the `--from` and
`--tz` values shown, so the output is reproducible.

## A simple one: weekday mornings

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

2026-12-05 is a Saturday, so the first run is Monday the 7th —
exactly the kind of thing that is easy to get wrong by eye.

## Steps and ranges: every 15 minutes during work hours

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

## The classic trap: the 15th *and* every Friday

```console
$ cron-explain "0 3 15 * 5" --from 2026-01-01T00:00 --tz UTC --count 4
EN: At 03:00, on day 15 of the month, and also Friday
Note: day-of-month and day-of-week are both set, so cron uses OR: the job runs when either one matches, not only when both do. This is the classic cron trap — '0 3 15 * 5' runs on the 15th AND on every Friday, not just on Fridays that fall on the 15th.
中文：在 03:00，每月 15 日，以及周五
注意：日期和星期同时设置时，cron 用的是「或」：任意一个满足就会运行，不是两个都满足才运行。这是 cron 最经典的坑——'0 3 15 * 5' 是在每月 15 日和每个周五都运行，而不是只在「15 日恰好是周五」时运行。
Next 4 runs / 接下来 4 次运行 (from 2026-01-01 00:00, UTC):
  2026-01-02 03:00 Fri
  2026-01-09 03:00 Fri
  2026-01-15 03:00 Thu
  2026-01-16 03:00 Fri
```

Look at the run list: Fridays *and* Thursday the 15th. If you wanted
"only Fridays that are the 15th", cron cannot say that in one line —
you have to test the date inside the job itself.

## Rare schedules: leap day

```console
$ cron-explain "0 0 29 2 *" --from 2026-01-01T00:00 --tz UTC --count 3
EN: At 00:00, on day 29 of the month, in February
中文：在 00:00，每月 29 日，仅在 2月
Next 3 runs / 接下来 3 次运行 (from 2026-01-01 00:00, UTC):
  2028-02-29 00:00 Tue
  2032-02-29 00:00 Sun
  2036-02-29 00:00 Fri
```

## A mistake: a seconds field pasted from Quartz

```console
$ cron-explain "30 0 3 * * 1-5"
Error: this looks like a 6-field expression with a seconds field ('30') at the front — Quartz/Spring style. This tool takes the standard 5 fields; drop the seconds field: '0 3 * * 1-5'
错误：这看起来是带秒的 6 字段表达式（Quartz / Spring 风格），最前面的 '30' 是秒。这个工具用的是标准 5 字段，把秒去掉就行：'0 3 * * 1-5'
```

(exit code 2, message on stderr)
