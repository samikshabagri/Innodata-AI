# Add a `click.Duration` parameter type for values like `1h30m`

## Motivation

Timeouts, polling intervals, cache lifetimes and retention periods are some of the
most common things a command-line tool accepts. Today every click application has to
hand-roll the parsing of values such as `90s` or `1h30m`, usually with a callback and
a regular expression, and the error messages differ from tool to tool.

click already ships `click.DateTime` for points in time. This request adds the
matching type for lengths of time: `click.Duration`, which converts compact duration
strings to `datetime.timedelta`.

## Proposed behaviour

### Public API

Add a new parameter type in `src/click/types.py` and export it from the top-level
package, so that both `click.Duration` and `click.types.Duration` work:

```python
class Duration(ParamType[timedelta]):
    def __init__(self, min: timedelta | None = None, max: timedelta | None = None) -> None: ...
```

- `min` / `max` are optional **inclusive** bounds, stored on the instance as the
  attributes `min` and `max`. `None` means "no bound".
- The type's `name` is `"duration"`, so the default metavar shown in help is
  `DURATION` (for example `--timeout DURATION`).
- `to_info_dict()` returns the usual `param_type` (`"Duration"`) and `name`
  (`"duration"`) keys plus `"min"` and `"max"` holding the bound values
  (`timedelta` objects or `None`).

### Accepted string syntax

A duration string is one or more `<amount><unit>` parts written **without spaces
between them**:

| unit | meaning      |
|------|--------------|
| `w`  | weeks        |
| `d`  | days         |
| `h`  | hours        |
| `m`  | minutes      |
| `s`  | seconds      |
| `ms` | milliseconds |

Rules:

1. `<amount>` is a non-negative integer or decimal number written with digits
   before the decimal point and, if there is a point, digits after it
   (`2`, `1.5`, `0.25` are valid; `.5`, `1.`, `-1` and `+1` are not).
2. Units are lower-case only (`1H` is invalid).
3. Each unit may appear **at most once**, and units must be written from the
   largest to the smallest (`1h30m` is valid; `30m1h` and `1h1h` are invalid).
4. A bare number with no unit (for example `90` or `2.5`) is a number of seconds.
   A bare number cannot be combined with other parts (`1m30` is invalid).
5. Leading and trailing whitespace is ignored (`" 2d "` is two days). Any other
   whitespace makes the value invalid.
6. The result is the sum of all parts, as a `datetime.timedelta`. Zero (`0s`,
   `0`) is allowed.
7. Anything else, including the empty string, is invalid.

### Non-string values

`convert` must also accept values that are already Python objects (for example a
`default=`):

- a `datetime.timedelta` is used as-is;
- an `int` or `float` (but **not** `bool`) is a number of seconds; negative numbers
  are invalid;
- any other object is invalid.

### Bounds

After conversion, the value is checked against `min` and `max` (both inclusive).
This applies to every accepted input, including `timedelta` and number inputs.

### Error messages

All errors are reported with `self.fail(...)`, so on the command line they appear as
click's usual `Invalid value for ...` usage error with exit code 2. The messages are
exactly:

- invalid input: `{value!r} is not a valid duration.` — `value` is the original
  input, formatted with `repr()`, e.g. `'5x' is not a valid duration.`
- below `min`: `{value} is shorter than the minimum duration {min}.`
- above `max`: `{value} is longer than the maximum duration {max}.`

In the bound messages `value` is the **converted** duration and both durations are
formatted with `str()` of the `timedelta`
(e.g. `0:00:05 is shorter than the minimum duration 0:00:10.`).

## Examples

```python
import click
from datetime import timedelta

@click.command()
@click.option("--timeout", type=click.Duration(max=timedelta(hours=1)), default="30s")
def fetch(timeout):
    click.echo(timeout.total_seconds())
```

```console
$ fetch
30.0
$ fetch --timeout 1h
3600.0
$ fetch --timeout 1m30s
90.0
$ fetch --timeout 2h
Usage: fetch [OPTIONS]
Try 'fetch --help' for help.

Error: Invalid value for '--timeout': 2:00:00 is longer than the maximum duration 1:00:00.
$ fetch --timeout 5x
Usage: fetch [OPTIONS]
Try 'fetch --help' for help.

Error: Invalid value for '--timeout': '5x' is not a valid duration.
```

```python
>>> click.Duration().convert("1w2d", None, None)
datetime.timedelta(days=9)
>>> click.Duration().convert("250ms", None, None)
datetime.timedelta(microseconds=250000)
```

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing
  behaviour and the existing test-suite must keep working.
- No changes to other parameter types are needed.
