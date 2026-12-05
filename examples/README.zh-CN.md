# 示例

[English](README.md) | **简体中文**

下面都是工具的真实运行结果。时间是用命令里给出的 `--from` 和
`--tz` 算出来的，可以复现。

## 简单的：工作日凌晨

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

2026-12-05 是周六，所以第一次运行是周一 7 号——这种地方正是
靠眼睛最容易看错的。

## 步长和范围：工作时间里每 15 分钟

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

## 最经典的坑：15 日「和」每个周五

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

看运行列表：周五都在，另外还有一个周四——15 日。如果想要的是
「只在恰好是周五的 15 日运行」，一行 cron 写不出来，只能在任务
脚本里自己判断日期。

## 罕见的计划：闰日

```console
$ cron-explain "0 0 29 2 *" --from 2026-01-01T00:00 --tz UTC --count 3
EN: At 00:00, on day 29 of the month, in February
中文：在 00:00，每月 29 日，仅在 2月
Next 3 runs / 接下来 3 次运行 (from 2026-01-01 00:00, UTC):
  2028-02-29 00:00 Tue
  2032-02-29 00:00 Sun
  2036-02-29 00:00 Fri
```

## 一个错误示范：粘来了带秒的 Quartz 表达式

```console
$ cron-explain "30 0 3 * * 1-5"
Error: this looks like a 6-field expression with a seconds field ('30') at the front — Quartz/Spring style. This tool takes the standard 5 fields; drop the seconds field: '0 3 * * 1-5'
错误：这看起来是带秒的 6 字段表达式（Quartz / Spring 风格），最前面的 '30' 是秒。这个工具用的是标准 5 字段，把秒去掉就行：'0 3 * * 1-5'
```

（退出码 2，信息输出到 stderr）
