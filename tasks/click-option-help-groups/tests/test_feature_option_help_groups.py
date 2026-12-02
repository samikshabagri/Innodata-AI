"""Tests for Option(help_group=...)."""

import click


def _sections(output):
    """Map section heading -> list of option lines (stripped)."""
    sections = {}
    current = None
    for line in output.splitlines():
        if line and not line.startswith(" ") and line.endswith(":"):
            current = line[:-1]
            sections[current] = []
        elif current is not None and line.startswith("  ") and line.strip():
            sections[current].append(line.strip())
    return sections


def _headings(output):
    return [line[:-1] for line in output.splitlines() if line and not line.startswith(" ") and line.endswith(":")]


def test_attribute_defaults_to_none():
    assert click.Option(["--name"]).help_group is None
    assert click.Option(["--name"], help_group="Identity").help_group == "Identity"


def test_grouped_options_get_their_own_section(runner):
    @click.command()
    @click.option("--user", help_group="Authentication", help="User name.")
    @click.option("--debug", is_flag=True, help="Debug mode.")
    @click.option("--password", help_group="Authentication", help="Password.")
    def cli(user, debug, password):
        pass

    out = runner.invoke(cli, ["--help"]).output
    sections = _sections(out)
    assert _headings(out) == ["Options", "Authentication"]
    assert [s.split()[0] for s in sections["Options"]] == ["--debug", "--help"]
    assert [s.split()[0] for s in sections["Authentication"]] == ["--user", "--password"]
    assert "User name." in sections["Authentication"][0]


def test_groups_ordered_by_first_use(runner):
    @click.command()
    @click.option("--zeta", help_group="Zulu")
    @click.option("--alpha", help_group="Alpha")
    @click.option("--beta", help_group="Zulu")
    @click.option("--gamma", help_group="Mike")
    def cli(zeta, alpha, beta, gamma):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _headings(out) == ["Options", "Zulu", "Alpha", "Mike"]
    assert [s.split()[0] for s in _sections(out)["Zulu"]] == ["--zeta", "--beta"]


def test_group_sections_come_after_options_section(runner):
    @click.command()
    @click.option("--first", help_group="Early")
    @click.option("--second")
    def cli(first, second):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert out.index("Options:") < out.index("Early:")
    assert "--second" in out[out.index("Options:") : out.index("Early:")]
    assert "--first" not in out[out.index("Options:") : out.index("Early:")]


def test_heading_used_verbatim(runner):
    @click.command()
    @click.option("--x", help_group="advanced tuning (expert)")
    def cli(x):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert "\nadvanced tuning (expert):\n" in out


def test_options_section_omitted_when_everything_is_grouped(runner):
    @click.command(add_help_option=False)
    @click.option("--a", help_group="One")
    @click.option("--b", help_group="Two")
    def cli(a, b):
        pass

    ctx = click.Context(cli)
    out = cli.get_help(ctx)
    assert "Options:" not in out
    assert _headings(out) == ["One", "Two"]


def test_hidden_options_do_not_create_sections(runner):
    @click.command()
    @click.option("--shown", help_group="Visible")
    @click.option("--secret", hidden=True, help_group="Secret")
    @click.option("--also-secret", hidden=True, help_group="Visible")
    def cli(shown, secret, also_secret):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _headings(out) == ["Options", "Visible"]
    assert "secret" not in out


def test_arguments_and_commands_sections(runner):
    @click.group()
    @click.option("--profile", help_group="Config", help="Profile.")
    @click.option("--quiet", is_flag=True)
    def cli(profile, quiet):
        pass

    @cli.command()
    @click.argument("src", help="Source file.")
    @click.option("--force", is_flag=True, help_group="Danger zone")
    def copy(src, force):
        """Copy something."""

    out = runner.invoke(cli, ["--help"]).output
    assert _headings(out) == ["Options", "Config", "Commands"]

    out = runner.invoke(cli, ["copy", "--help"]).output
    assert _headings(out) == ["Positional arguments", "Options", "Danger zone"]
    assert [s.split()[0] for s in _sections(out)["Danger zone"]] == ["--force"]


def test_sections_are_laid_out_independently(runner):
    @click.command()
    @click.option("--a-very-long-option-name", help="Long.")
    @click.option("--n", help_group="Short", help="Short help.")
    def cli(a_very_long_option_name, n):
        pass

    out = runner.invoke(cli, ["--help"]).output
    short_line = next(line for line in out.splitlines() if line.strip().startswith("--n "))
    assert short_line == "  --n TEXT  Short help."


def test_secondary_flags_listed_in_group(runner):
    @click.command()
    @click.option("--color/--no-color", help_group="Output", help="Colorize.")
    @click.option("--width", type=int, help_group="Output")
    def cli(color, width):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _sections(out)["Output"][0].startswith("--color / --no-color")
    assert _sections(out)["Output"][1].startswith("--width INTEGER")


def test_grouping_is_per_command(runner):
    @click.group()
    @click.option("--level", help_group="Logging")
    def cli(level):
        pass

    @cli.command()
    @click.option("--file", help_group="Logging")
    def sub(file):
        pass

    out = runner.invoke(cli, ["sub", "--help"]).output
    assert [s.split()[0] for s in _sections(out)["Logging"]] == ["--file"]
    assert "--level" not in out


def test_parsing_unchanged(runner):
    @click.command()
    @click.option("--count", type=int, default=3, help_group="Numbers")
    def cli(count):
        click.echo(count * 2)

    result = runner.invoke(cli, ["--count", "21"])
    assert result.exit_code == 0
    assert result.output == "42\n"
    assert runner.invoke(cli, []).output == "6\n"


def test_get_help_record_unchanged_and_full_render(runner):
    @click.command()
    @click.option("--host", help_group="Connection", help="Server host.")
    @click.option("--verbose", is_flag=True, help="Be loud.")
    @click.option("--port", type=int, help_group="Connection", help="Server port.")
    def run(host, verbose, port):
        """Run things."""

    ctx = click.Context(run)
    assert run.params[0].get_help_record(ctx) == ("--host TEXT", "Server host.")
    assert runner.invoke(run, ["--help"]).output == (
        "Usage: run [OPTIONS]\n"
        "\n"
        "  Run things.\n"
        "\n"
        "Options:\n"
        "  --verbose  Be loud.\n"
        "  --help     Show this message and exit.\n"
        "\n"
        "Connection:\n"
        "  --host TEXT     Server host.\n"
        "  --port INTEGER  Server port.\n"
    )
