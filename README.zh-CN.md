# cron-explain

[English](README.md) | **简体中文**

[![CI](https://github.com/Draklyfg/cron-explain/actions/workflows/ci.yml/badge.svg)](https://github.com/Draklyfg/cron-explain/actions/workflows/ci.yml)

**把 cron 表达式读成一句话——英文、中文各一份——再看看它到底会在什么时候运行。**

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

## 为什么做这个

写过 crontab 的人都对着 `0 3 * * 1-5` 这样的表达式猜过意思。猜对的
概率大概一半，另一半要等到任务在某个周日凌晨 3 点跑起来——或者压根
没跑——才发现写错了。其中最坑的是日期和星期的关系（见下文），老手
也经常栽。

`cron-explain` 把表达式翻译成一句人话，英文和中文各一份，再列出它
接下来几次的运行时间，让你在 cron 真的照着执行之前先核对一遍。表达
式写错的时候，它也会尽量说清楚错在哪：哪个字段、哪个值、那里应该填
什么。

## 安装

```bash
pip install .
```

纯 Python 3.11+，只用标准库，没有依赖。（Windows 上如果系统没有时区
数据库，时区名由 `tzdata` 包提供，`pip install tzdata` 即可。）

## 用法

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

选项：

- `--count N`——显示接下来几次运行（默认 5 次）
- `--from ISO`——从这个时间点开始算，而不是现在，
  例如 `--from 2026-01-01T09:00`
- `--tz ZONE`——IANA 时区名，例如 `Asia/Shanghai` 或 `UTC`
  （默认是本地时区）
- `--lang en|zh|both`——输出语言（默认 `both`）。报错信息跟随
  同一选择。

表达式也可以不加引号、一个字段一个字段地传
（`cron-explain 0 3 '*' '*' 1-5`），复制粘贴时多带的一层引号会
被自动去掉。

## 支持的写法

标准 5 字段 cron，加上大家经常粘过来的 Quartz 语法：

- 列表 `1,15`、范围 `1-5`、步长 `*/15`、`1-30/2`、`5/15`
- 月份和星期的英文名，不分大小写：`jan-mar`、`mon-fri`、`Friday`
- 别名 `@daily`、`@hourly`、`@weekly`、`@monthly`、`@yearly`、
  `@midnight`
- 星期字段里 `0` 和 `7` 都表示周日
- Quartz 特殊写法（只在合法的字段里）：日期字段的 `L`、`L-3`、
  `15W`、`LW`；星期字段的 `5L`、`5#3`、`?`（日期字段也可以用 `?`）。
  这些在输出里会被**专门标注**——标准 cron 不认它们，你在粘到真正的
  crontab 之前应该先知道。

`@reboot` 也会得到一句解释（它在 cron 服务启动时运行），而不是一个
让人摸不着头脑的错误。

## 日期和星期的关系（最重要的坑）

两个字段都受限时，cron **不是**等两个都满足——任意一个满足就会
运行：

```console
$ cron-explain "0 3 15 * 5"
EN: At 03:00, on day 15 of the month, and also Friday
Note: day-of-month and day-of-week are both set, so cron uses OR: ...
中文：在 03:00，每月 15 日，以及周五
注意：日期和星期同时设置时，cron 用的是「或」：...
```

`0 3 15 * 5` 是在每月 15 日**和**每个周五都运行，而不是只在
「15 日恰好是周五」时运行。只要这种情况出现，cron-explain 就会
打印这条提醒。字段到底怎样才算「受限」，遵循 croniter 的展开
语义（一个字段即使覆盖了全部取值，也可能仍然算受限，见下面的
「语义说明」）。

## 它能抓出的错误

报错信息会写明哪个字段、哪个值不对、应该填什么——中英双语：

```console
$ cron-explain "0 25 * * *"
Error: field 2 (hour): '25' is out of range 0-23
错误：第 2 个字段（小时）：'25' 超出范围 0-23
```

内置的处理包括但不限于：

- **6 个或 7 个字段。** 开头多出的秒字段、末尾多出的年份字段
  （Quartz / Spring 风格）会被识别、点名，并给出改好的 5 字段版本。
- **名字填错字段。** `jan` 填进星期字段会被指出是月份的名字，
  反过来也一样。
- **引号和多余空格**会在粘贴时被自动清理。
- **Quartz 专属字符**（`?`、`L`、`W`、`#`）会被解释清楚，而不是
  简单地拒绝。
- **永远不会触发的计划。** `0 0 31 2 *` 语法没错，但永远不会运行；
  工具会告诉你，二月是问题所在时还会专门点明。

任何错误都不会以 Python 堆栈的形式出现。

## 语义说明

下一次运行时间的计算结果已经和参考实现 `croniter` 做过数千个生成
表达式的对比验证。有两处刻意的不同：

- **退化范围。** `19-19`（或 `19-19/9`）在这里就是 `{19}`，和真正的
  cron 一致。croniter 目前会把这种字段错误地展开成 `*`，整个计划
  都会变样；我们以 cron 为准。
- **星期的步长。** `1/6` 是从 1 走到 6（croniter 的语义），所以它
  只是周一；普通值和范围里的 `7` 仍然表示周日，`7/2` 会先把 7
  换算成 0 再走，同样与 croniter 一致。

## 局限

- 只支持标准 5 字段——没有秒和年份字段（粘进来时工具会告诉你）。
- Quartz 特殊写法能解释、能算时间，但它们始终是 Quartz 专属的；
  输出里的那条警告正是重点所在。
- 夏令时切换前后，运行时间按所选时区的墙上时间计算；落在
  「跳过的一小时」里的任务按名义本地时间显示。
- 找下一次运行的搜索窗口给得很宽（2 月 29 日的计划能找到好几年
  之后），但永远不会触发的计划会明确返回「找不到运行时间」，
  而不是一直挂住。

## 开发

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/python -m pytest -q
```

见 [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)。

## 许可证

MIT
