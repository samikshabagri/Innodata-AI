# Add a `click.Duration` parameter type (compact and ISO 8601 durations)

## Motivation

Timeouts, polling intervals, cache lifetimes and retention periods are some of the most
common things a command-line tool accepts. Every click application currently hand-rolls
the parsing of values such as `90s` or `1h30m`, configuration systems often hand over ISO
8601 durations such as `PT1H30M`, and `--help` shows a `timedelta` default as
`0:01:30`, which nobody types. click already ships `click.DateTime` for points in time;
this request adds the matching type for lengths of time, together with a canonical way
to print them.

## Public API

Add a new parameter type in `src/click/types.py` and export it from the top-level
package, so that both `click.Duration` and `click.types.Duration` work:

```python
class Duration(ParamType[timedelta]):
    def __init__(
        self,
        min: timedelta | None = None,
        max: timedelta | None = None,
        allow_negative: bool = False,
    ) -> None: ...

    @staticmethod
    def format(value: timedelta) -> str: ...
```

- `min` / `max` are optional **inclusive** bounds, stored as the attributes `min` and
  `max` (`None` = no bound). `allow_negative` is stored as the attribute
  `allow_negative`.
- `name` is `"duration"`, so the default metavar in help is `DURATION`.
- `to_info_dict()` returns the usual `param_type` (`"Duration"`) and `name`
  (`"duration"`) keys plus `"min"`, `"max"` (the bound values) and `"allow_negative"`.

## Accepted strings

Leading and trailing whitespace is ignored. After that, an optional single `-` sign may
come first (see *Negative durations*); the rest must be one of the two syntaxes below.
Any other input, including the empty string, is invalid.

### Compact syntax

One or more `<amount><unit>` parts written **without spaces between them**:

| unit | meaning |
|------|---------|
| `w`  | weeks |
| `d`  | days |
| `h`  | hours |
| `m`  | minutes |
| `s`  | seconds |
| `ms` | milliseconds |

1. `<amount>` is a non-negative integer or decimal with digits before the point and, if
   there is a point, digits after it (`2`, `1.5` are valid; `.5`, `1.`, `+1` are not).
2. Units are lower-case only.
3. Each unit may appear at most once, and units must go from largest to smallest
   (`1h30m` is valid; `30m1h` and `1h1h` are not). Units may be skipped (`5d10s`).
4. A bare number without a unit (`90`, `2.5`) is a number of seconds; it cannot be
   combined with other parts (`1m30` is invalid).

### ISO 8601 syntax

A string starting with an upper-case `P`:

- `PnW` — weeks only (`P2W`); weeks cannot be combined with any other component
  (`P1W2D` is invalid);
- otherwise `P[nY][nM][nD][T[nH][nM][nS]]`, components in that order, where each `n`
  uses the same number format as above (decimals allowed in any component). At least one
  component must be present, and if `T` is present at least one of `H`, `M`, `S` must
  follow it (`P`, `PT` and `P1DT` are invalid).
- Letters are upper-case only (`pt1h` is invalid).
- Years (`Y`) and months (`M` before `T`) are recognised but rejected because they have
  no fixed length, with their own error message (below). `PT2M` means two minutes and is
  valid.

The result of either syntax is the sum of its parts as a `datetime.timedelta`. Zero is
allowed (`0s`, `0`, `PT0S`).

## Negative durations

- A leading `-` negates the whole value, in either syntax (`-1h30m`, `-PT2M`, `-90`).
  There is no `+` sign and only one `-` is allowed.
- When `allow_negative` is false (the default), **any** input with a leading `-` is
  rejected with the negative-duration error (even `-0s`), and so are negative `int`,
  `float` and `timedelta` values.
- When `allow_negative` is true, negative values are accepted.

## Non-string values

- a `datetime.timedelta` is used as-is;
- an `int` or `float` (but **not** `bool`) is a number of seconds;
- any other object is invalid.

## Canonical formatting: `Duration.format`

`Duration.format(value)` returns the compact form of a `timedelta`:

1. Zero is `"0s"`.
2. A negative value is the formatted absolute value with a leading `-`.
3. Otherwise the value is split, largest first, into weeks, days, hours, minutes and
   seconds; every non-zero part is written as `<count><unit>` with units `w`, `d`, `h`,
   `m`, in that order and without spaces, followed by the seconds part:
   - if the remaining microseconds are a whole number of milliseconds, write the seconds
     as `<n>s` (if non-zero) followed by the milliseconds as `<n>ms` (if non-zero);
   - otherwise write seconds and microseconds together as a decimal number of seconds
     with trailing zeros removed, e.g. `1.0005s` or `0.000001s`.

Examples: 90 s → `1m30s`, 14 days → `2w`, 9 days 3:04:05.006 → `1w2d3h4m5s6ms`,
250 ms → `250ms`, 1 s 500 µs → `1.0005s`, −2 min → `-2m`.

## Bounds

After conversion, the value is checked against `min` and `max` (inclusive). This
applies to every accepted input, including `timedelta` and number inputs.

## Error messages

All errors are reported with `self.fail(...)`, so on the command line they appear as
click's usual `Invalid value for ...` usage error with exit code 2. Exactly:

- invalid input: `{value!r} is not a valid duration.`
- negative not allowed: `{value!r} is negative, but negative durations are not allowed.`
- ISO years/months: `{value!r} uses years or months, which have no fixed length.`
- below `min`: `{value} is shorter than the minimum duration {min}.`
- above `max`: `{value} is longer than the maximum duration {max}.`

In the first three messages `value` is the original input formatted with `repr()`. In
the bound messages both durations are written with `Duration.format`, e.g.
`5s is shorter than the minimum duration 10s.`

## Help output

When an option whose type is a `Duration` shows its default (`show_default=True`, or the
context's `show_default`), the default is converted with the option's type and written
with `Duration.format`: `default="90"` shows `[default: 1m30s]` and
`default=timedelta(hours=2)` shows `[default: 2h]`. If the default cannot be converted,
it is shown with `str()` as before. Other types are unaffected.

## Examples

```python
import click
from datetime import timedelta

@click.command()
@click.option("--timeout", type=click.Duration(max=timedelta(hours=1)), default="30s",
              show_default=True)
@click.option("--offset", type=click.Duration(allow_negative=True), default=0)
def fetch(timeout, offset):
    click.echo(f"{timeout.total_seconds()} {offset.total_seconds()}")
```

```console
$ fetch --timeout PT1M30S --offset -2h
90.0 -7200.0
$ fetch --help
Usage: fetch [OPTIONS]

Options:
  --timeout DURATION  [default: 30s]
  --offset DURATION
  --help              Show this message and exit.
$ fetch --timeout 2h
Usage: fetch [OPTIONS]
Try 'fetch --help' for help.

Error: Invalid value for '--timeout': 2h is longer than the maximum duration 1h.
$ fetch --timeout P1M
...
Error: Invalid value for '--timeout': 'P1M' uses years or months, which have no fixed length.
```

```python
>>> click.Duration().convert("1w2d", None, None)
datetime.timedelta(days=9)
>>> click.Duration.format(timedelta(seconds=3725))
'1h2m5s'
```

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing behaviour and
  the existing test-suite must keep working.
