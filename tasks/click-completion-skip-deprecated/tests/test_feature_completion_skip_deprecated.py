"""Tests for deprecated options/commands as a completion fallback."""

import click
from click.shell_completion import ShellComplete


def _complete(cli, args, incomplete):
    comp = ShellComplete(cli, {}, cli.name or "cli", "_CLI_COMPLETE")
    return [c.value for c in comp.get_completions(args, incomplete)]


def _service_cli():
    @click.group(name="svc")
    @click.option("--color", help="Color mode.")
    @click.option("--colour", deprecated=True, help="Old spelling.")
    @click.option("--legacy/--no-legacy", deprecated="Use --mode.")
    @click.option("--mode")
    def cli(color, colour, legacy, mode):
        pass

    @cli.command()
    def start():
        """Start the service."""

    @cli.command(deprecated=True)
    def stop():
        """Stop the service."""

    @cli.command(deprecated="Use 'svc state'.")
    def status():
        """Show status."""

    @cli.command()
    def state():
        """Show state."""

    @cli.command(hidden=True)
    def secret():
        pass

    @cli.command()
    @click.option("--level", type=click.Choice(["low", "high"]), deprecated=True)
    @click.option("--limit", type=int)
    @click.option("--label", deprecated=True)
    def tune(level, limit, label):
        pass

    return cli


def test_deprecated_commands_hidden_when_others_match():
    cli = _service_cli()
    assert _complete(cli, [], "") == ["start", "state", "tune"]
    assert _complete(cli, [], "st") == ["start", "state"]
    assert _complete(cli, [], "sta") == ["start", "state"]


def test_deprecated_command_offered_as_fallback():
    cli = _service_cli()
    assert _complete(cli, [], "sto") == ["stop"]
    assert _complete(cli, [], "statu") == ["status"]
    assert _complete(cli, [], "st") == ["start", "state"]


def test_hidden_command_never_offered():
    cli = _service_cli()
    assert _complete(cli, [], "se") == []
    assert _complete(cli, [], "s") == ["start", "state"]


def test_deprecated_options_hidden_when_others_match():
    cli = _service_cli()
    assert _complete(cli, [], "--col") == ["--color"]
    assert _complete(cli, [], "--") == ["--color", "--mode", "--help"]


def test_deprecated_option_offered_as_fallback():
    cli = _service_cli()
    assert _complete(cli, [], "--co") == ["--color"]
    assert _complete(cli, [], "--colou") == ["--colour"]
    assert _complete(cli, [], "--le") == ["--legacy"]
    assert _complete(cli, [], "--color") == ["--color"]


def test_secondary_names_share_deprecation():
    cli = _service_cli()
    assert _complete(cli, [], "--no") == ["--no-legacy"]
    assert "--no-legacy" not in _complete(cli, [], "-")


def test_subcommand_options():
    cli = _service_cli()
    assert _complete(cli, ["tune"], "--l") == ["--limit"]
    assert _complete(cli, ["tune"], "--la") == ["--label"]
    assert _complete(cli, ["tune"], "--le") == ["--level"]
    assert _complete(cli, ["tune"], "--li") == ["--limit"]


def test_values_of_deprecated_option_still_complete():
    cli = _service_cli()
    assert _complete(cli, ["tune", "--level"], "") == ["low", "high"]
    assert _complete(cli, ["tune", "--level"], "h") == ["high"]
    assert _complete(cli, ["tune"], "--l") == ["--limit"]


def test_commands_and_options_filtered_separately():
    @click.group()
    @click.option("--old", deprecated=True)
    def cli(old):
        pass

    @cli.command(deprecated=True)
    def legacy():
        pass

    @cli.command()
    def modern():
        pass

    assert _complete(cli, [], "--") == ["--help"]
    assert _complete(cli, [], "--o") == ["--old"]
    assert _complete(cli, [], "") == ["modern"]
    assert _complete(cli, [], "l") == ["legacy"]


def test_all_deprecated_returns_all_in_order():
    @click.group()
    def cli():
        pass

    @cli.command(deprecated=True)
    def beta():
        pass

    @cli.command(deprecated=True)
    def alpha():
        pass

    @cli.command()
    def gamma():
        pass

    assert _complete(cli, [], "") == ["gamma"]
    assert _complete(cli, [], "a") == ["alpha"]
    cli.commands.pop("gamma")
    assert _complete(cli, [], "") == ["alpha", "beta"]


def test_chained_siblings():
    @click.group(chain=True)
    def cli():
        pass

    @cli.command()
    def build():
        pass

    @cli.command(deprecated=True)
    def bundle():
        pass

    @cli.command()
    def deploy():
        pass

    @cli.command(deprecated=True)
    def publish():
        pass

    # a sibling that was already used is not offered again (existing click behaviour)
    assert _complete(cli, ["build"], "") == ["deploy"]
    assert _complete(cli, ["deploy"], "") == ["build"]
    assert _complete(cli, ["build"], "bu") == ["bundle"]
    assert _complete(cli, ["deploy"], "p") == ["publish"]


def test_help_text_unchanged():
    cli = _service_cli()
    comp = ShellComplete(cli, {}, "svc", "_SVC_COMPLETE")
    items = comp.get_completions([], "st")
    assert [(i.value, i.help) for i in items] == [
        ("start", "Start the service."),
        ("state", "Show state."),
    ]
    items = comp.get_completions([], "--colo")
    assert [(i.value, i.help) for i in items] == [("--color", "Color mode.")]


def test_shell_complete_methods_directly():
    cli = _service_cli()
    ctx = click.Context(cli, info_name="svc", resilient_parsing=True)
    assert [c.value for c in cli.shell_complete(ctx, "sto")] == ["stop"]
    assert [c.value for c in cli.shell_complete(ctx, "s")] == ["start", "state"]
    tune = cli.commands["tune"]
    sub = click.Context(tune, info_name="tune", parent=ctx, resilient_parsing=True)
    assert [c.value for c in tune.shell_complete(sub, "--l")] == ["--limit"]


def test_deprecated_usage_unchanged(runner):
    cli = _service_cli()
    result = runner.invoke(cli, ["stop"])
    assert result.exit_code == 0
    assert "deprecated" in result.output.lower()
    assert _complete(cli, [], "") == ["start", "state", "tune"]
