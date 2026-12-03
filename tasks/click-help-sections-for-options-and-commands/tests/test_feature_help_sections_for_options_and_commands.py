"""Tests for help sections of options and subcommands (help_group, help_sections_order)."""

import click


def _headings(output):
    return [line[:-1] for line in output.splitlines() if line and not line.startswith(" ") and line.endswith(":")]


def _sections(output):
    """List of (heading, [first word of each entry]) in order (headings may repeat)."""
    out = []
    for line in output.splitlines():
        if line and not line.startswith(" ") and line.endswith(":"):
            out.append((line[:-1], []))
        elif out and line.startswith("  ") and line.strip():
            out[-1][1].append(line.split()[0])
    return out


def test_attributes():
    assert click.Option(["--a"]).help_group is None
    assert click.Option(["--a"], help_group="X").help_group == "X"
    cmd = click.Command("c")
    assert cmd.help_group is None
    assert cmd.help_sections_order == ()
    cmd = click.Command("c", help_group="Admin", help_sections_order=["B", "A"])
    assert cmd.help_group == "Admin"
    assert cmd.help_sections_order == ("B", "A")
    assert click.Group("g", help_sections_order=("Z",)).help_sections_order == ("Z",)


def test_option_groups_first_use_order(runner):
    @click.command()
    @click.option("--zeta", help_group="Zulu")
    @click.option("--debug", is_flag=True)
    @click.option("--alpha", help_group="Alpha")
    @click.option("--beta", help_group="Zulu")
    def cli(zeta, debug, alpha, beta):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _sections(out) == [("Options", ["--debug", "--help"]), ("Zulu", ["--zeta", "--beta"]), ("Alpha", ["--alpha"])]


def test_option_sections_ordered_explicitly(runner):
    @click.command(help_sections_order=["Gamma", "Missing", "Alpha"])
    @click.option("--a", help_group="Alpha")
    @click.option("--b", help_group="Beta")
    @click.option("--g", help_group="Gamma")
    @click.option("--d", help_group="Delta")
    def cli(a, b, g, d):
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _headings(out) == ["Options", "Gamma", "Alpha", "Beta", "Delta"]


def test_hidden_and_empty_sections(runner):
    @click.command(add_help_option=False, help_sections_order=["Secret"])
    @click.option("--shown", help_group="Visible")
    @click.option("--secret", hidden=True, help_group="Secret")
    def cli(shown, secret):
        pass

    out = cli.get_help(click.Context(cli))
    assert _headings(out) == ["Visible"]
    assert "Options:" not in out


def _group():
    @click.group(help_sections_order=["Maintenance", "Output"])
    @click.option("--color/--no-color", help_group="Output", help="Colorize output.")
    @click.option("--profile", help_group="Config", help="Config profile.")
    @click.option("--retries", type=int, help_group="Maintenance", help="Retry count.")
    def cli(color, profile, retries):
        pass

    @cli.command()
    def run():
        """Run the thing."""

    @cli.command(help_group="Maintenance")
    def vacuum():
        """Reclaim space."""

    @cli.command(help_group="Inspection")
    def stats():
        """Show statistics."""

    @cli.command(help_group="Maintenance")
    def backup():
        """Write a backup."""

    @cli.command(help_group="Inspection", hidden=True)
    def debug():
        """Internal."""

    @cli.command(help_group="Secret", hidden=True)
    def shh():
        """Hidden."""

    return cli


def test_group_full_render(runner):
    out = runner.invoke(_group(), ["--help"]).output
    assert out == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Maintenance:\n"
        "  --retries INTEGER  Retry count.\n"
        "\n"
        "Output:\n"
        "  --color / --no-color  Colorize output.\n"
        "\n"
        "Config:\n"
        "  --profile TEXT  Config profile.\n"
        "\n"
        "Commands:\n"
        "  run  Run the thing.\n"
        "\n"
        "Maintenance:\n"
        "  backup  Write a backup.\n"
        "  vacuum  Reclaim space.\n"
        "\n"
        "Inspection:\n"
        "  stats  Show statistics.\n"
    )


def test_command_sections_first_use_follows_list_commands(runner):
    @click.group()
    def cli():
        pass

    for name, group in [("zap", "Tools"), ("alpha", None), ("mid", "Admin"), ("beta", "Tools"), ("aardvark", "Admin")]:
        cli.command(name, help_group=group)(lambda: None)

    out = runner.invoke(cli, ["--help"]).output
    assert _sections(out)[1:] == [("Commands", ["alpha"]), ("Admin", ["aardvark", "mid"]), ("Tools", ["beta", "zap"])]


def test_commands_section_omitted_when_all_grouped(runner):
    @click.group(help_sections_order=["Second", "First"])
    def cli():
        pass

    @cli.command(help_group="First")
    def one():
        pass

    @cli.command(help_group="Second")
    def two():
        pass

    out = runner.invoke(cli, ["--help"]).output
    assert _headings(out) == ["Options", "Second", "First"]
    assert "Commands:" not in out


def test_group_order_only_affects_own_help(runner):
    @click.group(help_sections_order=["B"])
    def cli():
        pass

    @cli.group(help_group="Groups")
    @click.option("--x", help_group="A")
    @click.option("--y", help_group="B")
    def sub(x, y):
        pass

    @sub.command(help_group="A")
    def leaf_a():
        pass

    @sub.command(help_group="B")
    def leaf_b():
        pass

    out = runner.invoke(cli, ["sub", "--help"]).output
    assert _headings(out) == ["Options", "A", "B", "A", "B"]
    out = runner.invoke(cli, ["--help"]).output
    assert _sections(out)[-1] == ("Groups", ["sub"])


def test_short_help_truncated_per_section():
    text = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu"

    @click.group()
    def cli():
        pass

    @cli.command("a", help_group="Short", help=text)
    def a():
        pass

    @cli.command("a-long-command-name-xyzzy", help_group="Long", help=text)
    def b():
        pass

    out = cli.get_help(click.Context(cli, info_name="cli", terminal_width=80, max_content_width=80))
    lines = out.splitlines()
    short = next(line for line in lines if line.startswith("  a "))
    long = next(line for line in lines if line.startswith("  a-long"))
    assert short.split(None, 1)[1] == text
    expected_long = click.Command("x", help=text).get_short_help_str(80 - 6 - len("a-long-command-name-xyzzy"))
    assert long.split(None, 1)[1] == expected_long
    assert expected_long.endswith("...")


def test_deprecated_command_label_kept_in_section(runner):
    @click.group()
    def cli():
        pass

    @cli.command(help_group="Old stuff", deprecated=True)
    def legacy():
        """Legacy command."""

    out = runner.invoke(cli, ["--help"]).output
    section = dict(_sections(out))["Old stuff"]
    assert section == ["legacy"]
    assert "(DEPRECATED)" in out.split("Old stuff:")[1]


def test_explicit_none_group_renders_as_before(runner):
    @click.group()
    @click.option("--v", is_flag=True, help_group=None)
    def cli(v):
        pass

    @cli.command(help_group=None)
    def b():
        """B."""

    @cli.command()
    def a():
        """A."""

    assert runner.invoke(cli, ["--help"]).output == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n\n"
        "Options:\n  --v\n  --help  Show this message and exit.\n\n"
        "Commands:\n  a  A.\n  b  B.\n"
    )


def test_invocation_unaffected(runner):
    cli = _group()
    result = runner.invoke(cli, ["--retries", "3", "vacuum"])
    assert result.exit_code == 0
    assert runner.invoke(cli, ["stats", "--help"]).output.startswith("Usage: cli stats")
