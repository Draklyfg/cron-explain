# Contributing

**English** | [简体中文](CONTRIBUTING.zh-CN.md)

Thanks for taking a look. This is a small, standard-library-only
tool; the main things worth knowing are below.

## Development setup

```bash
git clone https://github.com/Draklyfg/cron-explain
cd cron-explain
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/python -m pytest -q
```

Python 3.11 or newer. There are no runtime dependencies and we'd
like to keep it that way — if a change seems to need a third-party
package, please open an issue to talk it over first.

## How the code is laid out

- `parser.py` — expression parsing and validation. Every error is a
  `CronError` carrying the message in English *and* Chinese; if you
  add a new error, add both.
- `explain.py` — turning a parsed expression into sentences. The
  English and Chinese composers are parallel on purpose; a wording
  change usually needs to land in both.
- `nextrun.py` — the next-run search. Day matching lives here, and
  its dom/dow semantics mirror croniter's expansion rules (see
  `expanded_is_star` in `parser.py`). If you touch it, the
  differential check below matters.
- `cli.py` — argument handling and output. No tracebacks, ever:
  anything a user can type should end in a sentence, not a stack
  trace.

## Tests

The suite covers the parser, both languages of the explainer,
next-run correctness, the error messages and the CLI. Please add
tests with any change — especially:

- a parser change needs the new syntax *and* its error cases;
- an explainer change needs the expected sentence in **both**
  languages;
- a next-run change should be checked against
  [croniter](https://github.com/kiorky/croniter) on generated
  expressions, not just hand-picked ones. (croniter is a test-time
  reference only; it is not a dependency.)

## Pull requests

- Keep the change focused; say what behaviour changes and why.
- Run the full suite before pushing.
- Update the README (both languages) and the CHANGELOG (both
  languages) when user-visible behaviour changes.

## Reporting bugs

An issue with the exact expression, what you expected, and what you
got is worth more than a long description. Wrong next-run times and
wrong explanations are both fair game — please include the time zone
if it matters.
