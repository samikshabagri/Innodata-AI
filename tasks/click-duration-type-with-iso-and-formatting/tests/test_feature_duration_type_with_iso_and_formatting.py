"""Tests for click.Duration (compact + ISO 8601 syntax, negatives, formatting)."""

from datetime import timedelta

import pytest

import click


def _convert(value, **kwargs):
    return click.Duration(**kwargs).convert(value, None, None)


def _message(value, **kwargs):
    with pytest.raises(click.BadParameter) as exc_info:
        _convert(value, **kwargs)
    return exc_info.value.message


def test_exported_and_named():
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
        ("3w4d5h6m7s8ms", timedelta(weeks=3, days=4, hours=5, minutes=6, seconds=7, milliseconds=8)),
        ("5d10s", timedelta(days=5, seconds=10)),
        ("0.5h", timedelta(minutes=30)),
        ("1.5d6h", timedelta(days=1, hours=18)),
        ("120", timedelta(minutes=2)),
        ("2.5", timedelta(seconds=2.5)),
        ("  15m\t", timedelta(minutes=15)),
        ("0", timedelta(0)),
    ],
)
def test_compact_syntax(text, expected):
    assert _convert(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("PT1H30M", timedelta(hours=1, minutes=30)),
        ("P2DT3H", timedelta(days=2, hours=3)),
        ("P3W", timedelta(weeks=3)),
        ("P4D", timedelta(days=4)),
        ("PT45S", timedelta(seconds=45)),
        ("PT2M", timedelta(minutes=2)),
        ("PT0.25S", timedelta(milliseconds=250)),
        ("P1.5DT0.5H", timedelta(days=1, hours=12, minutes=30)),
        ("P1DT2H3M4S", timedelta(days=1, hours=2, minutes=3, seconds=4)),
        ("PT0S", timedelta(0)),
        (" PT10M ", timedelta(minutes=10)),
    ],
)
def test_iso_syntax(text, expected):
    assert _convert(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "", "  ", "m", "12x", "3H", "4MS", "+2s", ".75s", "3.s", "2m1h", "5s5s", "1s2m",
        "2 h", "1h 15m", "1m45", "2h30mm", "1_000s",
        "P", "PT", "P2DT", "P1W2D", "PT1W", "pt1h", "P1H", "PT1D", "P-1D", "PT1M2H",
        "PT1.S", "P T1H",
    ],
)
def test_invalid_strings(text):
    assert _message(text) == f"{text!r} is not a valid duration."


@pytest.mark.parametrize("text", ["P1Y", "P2M", "P1Y2M3D", "P3MT4H", "P0.5Y"])
def test_iso_years_and_months_rejected(text):
    assert _message(text) == f"{text!r} uses years or months, which have no fixed length."


@pytest.mark.parametrize("value", ["-1h", "-PT5M", "-0s", " -30 ", -3, -0.25, timedelta(seconds=-1)])
def test_negative_rejected_by_default(value):
    assert _message(value) == f"{value!r} is negative, but negative durations are not allowed."


@pytest.mark.parametrize("text", ["--1h", "- 1h", "-abc", "-P1Y"])
def test_any_leading_minus_is_negative_error_when_not_allowed(text):
    assert _message(text) == f"{text!r} is negative, but negative durations are not allowed."


@pytest.mark.parametrize("text", ["--1h", "- 1h", "-abc", "-"])
def test_malformed_negative_is_invalid_when_allowed(text):
    assert _message(text, allow_negative=True) == f"{text!r} is not a valid duration."


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("-1h30m", -timedelta(hours=1, minutes=30)),
        ("-PT2M", -timedelta(minutes=2)),
        ("-90", -timedelta(seconds=90)),
        ("-0s", timedelta(0)),
        (-7, timedelta(seconds=-7)),
        (timedelta(days=-2), timedelta(days=-2)),
    ],
)
def test_negative_allowed(value, expected):
    assert _convert(value, allow_negative=True) == expected


def test_python_values():
    assert _convert(timedelta(hours=3, seconds=1)) == timedelta(hours=3, seconds=1)
    assert _convert(42) == timedelta(seconds=42)
    assert _convert(1.25) == timedelta(seconds=1.25)
    for value in (True, False, None, object(), [1]):
        assert _message(value) == f"{value!r} is not a valid duration."


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (timedelta(0), "0s"),
        (timedelta(seconds=90), "1m30s"),
        (timedelta(weeks=2), "2w"),
        (timedelta(days=9, hours=3, minutes=4, seconds=5, milliseconds=6), "1w2d3h4m5s6ms"),
        (timedelta(milliseconds=250), "250ms"),
        (timedelta(seconds=3725), "1h2m5s"),
        (timedelta(days=1, seconds=1), "1d1s"),
        (timedelta(hours=1, milliseconds=1), "1h1ms"),
        (timedelta(seconds=1, microseconds=500), "1.0005s"),
        (timedelta(microseconds=1), "0.000001s"),
        (timedelta(minutes=2, microseconds=120), "2m0.00012s"),
        (-timedelta(minutes=2), "-2m"),
        (-timedelta(days=8, milliseconds=5), "-1w1d5ms"),
    ],
)
def test_format(value, expected):
    assert click.Duration.format(value) == expected


def test_format_round_trips():
    dtype = click.Duration(allow_negative=True)
    for value in (timedelta(days=17, seconds=59), timedelta(milliseconds=1999), -timedelta(hours=26)):
        assert dtype.convert(click.Duration.format(value), None, None) == value


def test_bounds_inclusive_with_canonical_messages():
    dtype = click.Duration(min=timedelta(seconds=30), max=timedelta(days=2))
    assert dtype.convert("30s", None, None) == timedelta(seconds=30)
    assert dtype.convert("P2D", None, None) == timedelta(days=2)
    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert("29s", None, None)
    assert exc_info.value.message == "29s is shorter than the minimum duration 30s."
    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert("PT48H1S", None, None)
    assert exc_info.value.message == "2d1s is longer than the maximum duration 2d."


def test_bounds_apply_to_python_and_negative_values():
    dtype = click.Duration(min=timedelta(minutes=-5), max=timedelta(minutes=10), allow_negative=True)
    assert dtype.convert(-300, None, None) == timedelta(minutes=-5)
    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert("-5m1s", None, None)
    assert exc_info.value.message == "-5m1s is shorter than the minimum duration -5m."
    with pytest.raises(click.BadParameter) as exc_info:
        dtype.convert(timedelta(minutes=11), None, None)
    assert exc_info.value.message == "11m is longer than the maximum duration 10m."


def test_attributes_and_info_dict():
    dtype = click.Duration(min=timedelta(seconds=1), max=timedelta(hours=4), allow_negative=True)
    assert (dtype.min, dtype.max, dtype.allow_negative) == (timedelta(seconds=1), timedelta(hours=4), True)
    assert dtype.to_info_dict() == {
        "param_type": "Duration",
        "name": "duration",
        "min": timedelta(seconds=1),
        "max": timedelta(hours=4),
        "allow_negative": True,
    }
    plain = click.Duration()
    assert (plain.min, plain.max, plain.allow_negative) == (None, None, False)


def test_command_line(runner):
    @click.command()
    @click.option("--every", type=click.Duration(), default="90s")
    @click.option("--shift", type=click.Duration(allow_negative=True), default=0)
    def cli(every, shift):
        click.echo(f"{every.total_seconds()!r} {shift.total_seconds()!r}")

    assert runner.invoke(cli, []).output == "90.0 0.0\n"
    result = runner.invoke(cli, ["--every", "P1DT2H", "--shift", "-1m"])
    assert result.exit_code == 0
    assert result.output == "93600.0 -60.0\n"


def test_command_line_errors(runner):
    @click.command()
    @click.option("--wait", type=click.Duration(max=timedelta(minutes=5)))
    def cli(wait):
        click.echo("ran")

    cases = {
        "3 minutes": "'3 minutes' is not a valid duration.",
        "6m": "6m is longer than the maximum duration 5m.",
        "P1M": "'P1M' uses years or months, which have no fixed length.",
        "-1m": "'-1m' is negative, but negative durations are not allowed.",
    }
    for arg, message in cases.items():
        result = runner.invoke(cli, ["--wait", arg])
        assert result.exit_code == 2
        assert f"Invalid value for '--wait': {message}" in result.output
        assert "ran" not in result.output


def test_help_shows_canonical_default(runner):
    @click.command()
    @click.option("--ttl", type=click.Duration(), default="3600", show_default=True)
    @click.option("--grace", type=click.Duration(), default=timedelta(minutes=1, seconds=5), show_default=True)
    @click.option("--back", type=click.Duration(allow_negative=True), default="-PT90M", show_default=True)
    @click.option("--quiet-default", type=click.Duration(), default="10s")
    @click.option("--other", type=int, default=7, show_default=True)
    def cli(ttl, grace, back, quiet_default, other):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert "--ttl DURATION" in out
    assert "[default: 1h]" in out
    assert "[default: 1m5s]" in out
    assert "[default: -1h30m]" in out
    assert "[default: 10s]" not in out
    assert "[default: 7]" in out


def test_help_default_uses_context_show_default(runner):
    @click.command(context_settings={"show_default": True})
    @click.option("--window", type=click.Duration(), default=timedelta(days=14))
    def cli(window):
        pass

    assert "[default: 2w]" in runner.invoke(cli, ["--help"]).output


def test_help_unconvertible_default_falls_back_to_str(runner):
    @click.command()
    @click.option("--bad", type=click.Duration(), default="soon", show_default=True)
    def cli(bad):
        pass

    assert "[default: soon]" in runner.invoke(cli, ["--help"]).output
