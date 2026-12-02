"""Tests for click.Duration."""

from datetime import timedelta

import pytest

import click


def _convert(value, **kwargs):
    return click.Duration(**kwargs).convert(value, None, None)


def test_exported_from_package_and_types_module():
    import click.types

    assert click.Duration is click.types.Duration
    assert click.Duration().name == "duration"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("45s", timedelta(seconds=45)),
        ("3m", timedelta(minutes=3)),
        ("7h", timedelta(hours=7)),
        ("4d", timedelta(days=4)),
        ("2w", timedelta(weeks=2)),
        ("750ms", timedelta(milliseconds=750)),
    ],
)
def test_single_units(text, expected):
    assert _convert(text) == expected


def test_combined_parts_are_summed():
    assert _convert("3w4d5h6m7s8ms") == timedelta(
        weeks=3, days=4, hours=5, minutes=6, seconds=7, milliseconds=8
    )
    assert _convert("2h15m") == timedelta(hours=2, minutes=15)
    assert _convert("1d12h") == timedelta(hours=36)


def test_units_may_be_skipped_but_not_reordered():
    assert _convert("5d10s") == timedelta(days=5, seconds=10)
    assert _convert("1m500ms") == timedelta(minutes=1, milliseconds=500)


def test_decimal_amounts():
    assert _convert("0.5h") == timedelta(minutes=30)
    assert _convert("2.25m") == timedelta(seconds=135)
    assert _convert("1.5d6h") == timedelta(days=1, hours=18)


def test_bare_number_is_seconds():
    assert _convert("120") == timedelta(minutes=2)
    assert _convert("2.5") == timedelta(seconds=2.5)
    assert _convert("0") == timedelta(0)


def test_surrounding_whitespace_is_ignored():
    assert _convert("  15m\t") == timedelta(minutes=15)
    assert _convert(" 8 ") == timedelta(seconds=8)


def test_zero_is_allowed():
    assert _convert("0s") == timedelta(0)
    assert _convert("0h0m") == timedelta(0)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "m",
        "12x",
        "3H",
        "4MS",
        "-2s",
        "+2s",
        ".75s",
        "3.s",
        "2m1h",
        "5s5s",
        "1s2m",
        "2 h",
        "1h 15m",
        "1m45",
        "2h30mm",
        "1_000s",
    ],
)
def test_invalid_strings(text):
    with pytest.raises(click.BadParameter) as exc_info:
        _convert(text)

    assert exc_info.value.message == f"{text!r} is not a valid duration."


def test_timedelta_passes_through():
    value = timedelta(hours=3, seconds=1)
    assert _convert(value) == value


def test_numbers_are_seconds():
    assert _convert(42) == timedelta(seconds=42)
    assert _convert(1.25) == timedelta(seconds=1.25)


@pytest.mark.parametrize("value", [-3, -0.5, True, False, None, object(), [1]])
def test_invalid_python_values(value):
    with pytest.raises(click.BadParameter) as exc_info:
        _convert(value)

    assert exc_info.value.message == f"{value!r} is not a valid duration."


def test_minimum_bound_is_inclusive():
    kwargs = {"min": timedelta(seconds=30)}
    assert _convert("30s", **kwargs) == timedelta(seconds=30)

    with pytest.raises(click.BadParameter) as exc_info:
        _convert("29s", **kwargs)

    assert exc_info.value.message == (
        "0:00:29 is shorter than the minimum duration 0:00:30."
    )


def test_maximum_bound_is_inclusive():
    kwargs = {"max": timedelta(days=2)}
    assert _convert("2d", **kwargs) == timedelta(days=2)

    with pytest.raises(click.BadParameter) as exc_info:
        _convert("2d1s", **kwargs)

    assert exc_info.value.message == (
        "2 days, 0:00:01 is longer than the maximum duration 2 days, 0:00:00."
    )


def test_bounds_apply_to_non_string_values():
    dtype = click.Duration(min=timedelta(minutes=1), max=timedelta(minutes=10))

    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert(timedelta(minutes=11), None, None)

    assert exc_info.value.message == (
        "0:11:00 is longer than the maximum duration 0:10:00."
    )

    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert(5, None, None)

    assert exc_info.value.message == (
        "0:00:05 is shorter than the minimum duration 0:01:00."
    )

    assert dtype.convert(600, None, None) == timedelta(minutes=10)


def test_attributes_and_info_dict():
    dtype = click.Duration(min=timedelta(seconds=1), max=timedelta(hours=4))
    assert dtype.min == timedelta(seconds=1)
    assert dtype.max == timedelta(hours=4)
    assert dtype.to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
        "min": timedelta(seconds=1),
        "max": timedelta(hours=4),
    }
    unbounded = click.Duration()
    assert unbounded.min is None
    assert unbounded.max is None
    assert unbounded.to_info_dict()["min"] is None


def test_command_line_usage_and_default(runner):
    @click.command()
    @click.option("--every", type=click.Duration(), default="90s")
    def cli(every):
        click.echo(repr(every.total_seconds()))

    assert runner.invoke(cli, []).output == "90.0\n"
    result = runner.invoke(cli, ["--every", "1d2h"])
    assert result.exit_code == 0
    assert result.output == "93600.0\n"


def test_command_line_errors(runner):
    @click.command()
    @click.option("--wait", type=click.Duration(max=timedelta(minutes=5)))
    def cli(wait):
        click.echo("ran")

    result = runner.invoke(cli, ["--wait", "3 minutes"])
    assert result.exit_code == 2
    assert "Invalid value for '--wait': '3 minutes' is not a valid duration." in (
        result.output
    )

    result = runner.invoke(cli, ["--wait", "6m"])
    assert result.exit_code == 2
    assert (
        "Invalid value for '--wait': 0:06:00 is longer than the maximum duration"
        " 0:05:00." in result.output
    )
    assert "ran" not in result.output


def test_metavar_in_help(runner):
    @click.command()
    @click.option("--ttl", type=click.Duration(), help="Time to live.")
    def cli(ttl):
        pass

    result = runner.invoke(cli, ["--help"])
    assert "--ttl DURATION" in result.output
