# 参与贡献

[English](CONTRIBUTING.md) | **简体中文**

谢谢你点进来。这是个只用标准库的小工具，下面是参与之前值得
知道的几件事。

## 开发环境

```bash
git clone https://github.com/Draklyfg/cron-explain
cd cron-explain
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/python -m pytest -q
```

需要 Python 3.11 或更新。项目没有运行时依赖，而且希望保持
这样——如果某个改动看起来需要第三方包，请先开 issue 商量。

## 代码结构

- `parser.py`——表达式解析和校验。所有错误都是 `CronError`，
  同时带英文和中文信息；新增错误时请两种都写。
- `explain.py`——把解析结果拼成句子。英文和中文的拼法是刻意
  做成平行的，改措辞通常两边都要动。
- `nextrun.py`——下一次运行时间的搜索。日期匹配在这里，
  日期/星期的语义与 croniter 的展开规则保持一致（见
  `parser.py` 里的 `expanded_is_star`）。动它的时候，下面的
  差分检查很重要。
- `cli.py`——参数处理和输出。永远不要抛堆栈：用户能输入的
  东西，都应该以一句话收尾，而不是一段 traceback。

## 测试

测试覆盖解析器、两种语言的解释器、下一次运行时间的正确性、
报错信息和 CLI。改动请带上测试，尤其是：

- 解析器改动要带上新语法*和*它的错误情况；
- 解释器改动要给出**两种语言**的预期句子；
- 下一次运行时间的改动应该用生成表达式和
  [croniter](https://github.com/kiorky/croniter) 做差分对比，
  而不只是手挑几个例子。（croniter 只是测试期的参照，不是
  项目依赖。）

## Pull Request

- 改动保持聚焦，说明行为变了什么、为什么变。
- 推送前跑一遍完整测试。
- 影响用户可见行为时，README（两种语言）和更新日志（两种
  语言）一起更新。

## 报告问题

报告时给出确切的表达式、你期望的结果和实际得到的结果，比
长篇描述有用得多。运行时间算错和解释说错都欢迎报告；和时区
有关时请注明时区。
