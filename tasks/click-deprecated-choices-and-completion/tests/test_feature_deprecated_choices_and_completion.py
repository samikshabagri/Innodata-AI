"""Tests for deprecated choices and deprecated items as a completion fallback."""

import pytest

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



SIZES = ["small", "medium", "large", "xl", "xxl"]


def _size_cli(**option_kwargs):
    @click.command(name="shop")
    @click.option("--size", type=click.Choice(SIZES, deprecated_choices=["xl", "xxl"]), **option_kwargs)
    def cli(size):
        click.echo(f"size={size}")

    return cli


def test_deprecated_choices_attribute_and_validation():
    choice = click.Choice(SIZES, deprecated_choices=("xl",))
    assert choice.deprecated_choices == ("xl",)
    assert click.Choice(["a"]).deprecated_choices == ()
    assert choice.to_info_dict() == {"param_type": "Choice", "name": "choice", "choices": tuple(SIZES),
                                     "case_sensitive": True}
    with pytest.raises(ValueError, match="'huge'"):
        click.Choice(SIZES, deprecated_choices=["xl", "huge"])


def test_deprecated_choice_accepted_with_warning(runner):
    result = runner.invoke(_size_cli(), ["--size", "xxl"])
    assert result.exit_code == 0
    assert result.stdout == "size=xxl\n"
    assert result.stderr == "DeprecationWarning: The choice 'xxl' of option 'size' is deprecated.\n"


def test_no_warning_for_current_choice_or_default(runner):
    result = runner.invoke(_size_cli(), ["--size", "large"])
    assert result.stderr == ""
    result = runner.invoke(_size_cli(default="xl"), [])
    assert result.stdout == "size=xl\n"
    assert result.stderr == ""
    result = runner.invoke(_size_cli(), [], default_map={"size": "xxl"})
    assert result.stdout == "size=xxl\n"
    assert result.stderr == ""


def test_warning_for_envvar_and_prompt(runner):
    result = runner.invoke(_size_cli(envvar="SHOP_SIZE"), [], env={"SHOP_SIZE": "xl"})
    assert "The choice 'xl' of option 'size' is deprecated." in result.stderr
    result = runner.invoke(_size_cli(prompt=True), [], input="xxl\n")
    assert "The choice 'xxl' of option 'size' is deprecated." in result.stderr
    assert result.stdout.endswith("size=xxl\n")


def test_warning_once_per_distinct_value_in_order(runner):
    @click.command()
    @click.option("--tag", "tags", multiple=True,
                  type=click.Choice(["a", "b", "old", "older"], deprecated_choices=["old", "older"]))
    @click.argument("modes", nargs=-1, type=click.Choice(["fast", "slow", "legacy"], deprecated_choices=["legacy"]))
    def cli(tags, modes):
        click.echo(f"{tags} {modes}")

    args = ["--tag", "older", "--tag", "a", "--tag", "old", "--tag", "older", "legacy", "fast", "legacy"]
    result = runner.invoke(cli, args)
    assert result.exit_code == 0
    assert result.stderr == (
        "DeprecationWarning: The choice 'older' of option 'tags' is deprecated.\n"
        "DeprecationWarning: The choice 'old' of option 'tags' is deprecated.\n"
        "DeprecationWarning: The choice 'legacy' of argument 'modes' is deprecated.\n"
    )


def test_case_insensitive_and_non_string_choices(runner):
    @click.command()
    @click.option("--level", type=click.Choice(["Low", "High", "Legacy"], case_sensitive=False,
                                                deprecated_choices=["Legacy"]))
    @click.option("--n", type=click.Choice([1, 2, 3], deprecated_choices=[3]))
    def cli(level, n):
        click.echo(f"{level} {n!r}")

    result = runner.invoke(cli, ["--level", "LEGACY", "--n", "3"])
    assert result.stdout == "Legacy 3\n"
    assert result.stderr == (
        "DeprecationWarning: The choice 'Legacy' of option 'level' is deprecated.\n"
        "DeprecationWarning: The choice 3 of option 'n' is deprecated.\n"
    )
    out = runner.invoke(cli, ["--help"]).output
    assert "--level [low|high]" in out
    assert "--n [1|2]" in out


def test_help_and_errors_hide_deprecated(runner):
    out = runner.invoke(_size_cli(), ["--help"]).output
    assert "--size [small|medium|large]" in out
    result = runner.invoke(_size_cli(), ["--size", "huge"])
    assert result.exit_code == 2
    assert "'huge' is not one of 'small', 'medium', 'large'." in result.output


def test_show_choices_false_metavar_uses_listed_choices(runner):
    @click.command()
    @click.option("--v", show_choices=False, type=click.Choice(["a", "b", 1], deprecated_choices=[1]))
    def cli(v):
        pass

    assert "--v [TEXT]" in runner.invoke(cli, ["--help"]).output


def test_singular_message_and_missing_message(runner):
    @click.command()
    @click.argument("kind", type=click.Choice(["new", "old"], deprecated_choices=["old"]))
    def cli(kind):
        pass

    result = runner.invoke(cli, ["bad"])
    assert "'bad' is not 'new'." in result.output
    result = runner.invoke(cli, [])
    assert "Choose from:\n\tnew" in result.output
    assert "old" not in result.output
    assert "{new}" in runner.invoke(cli, ["--help"]).output


def test_all_deprecated_lists_everything(runner):
    @click.command()
    @click.option("--v", type=click.Choice(["p", "q"], deprecated_choices=["p", "q"]))
    def cli(v):
        pass

    assert "--v [p|q]" in runner.invoke(cli, ["--help"]).output
    assert "'z' is not one of 'p', 'q'." in runner.invoke(cli, ["--v", "z"]).output


def test_choice_completion_fallback():
    cli = _size_cli()
    assert _complete(cli, ["--size"], "") == ["small", "medium", "large"]
    assert _complete(cli, ["--size"], "x") == ["xl", "xxl"]
    assert _complete(cli, ["--size"], "xx") == ["xxl"]
    assert _complete(cli, ["--size"], "l") == ["large"]
    assert _complete(cli, ["--size"], "q") == []


def test_choice_completion_case_insensitive():
    @click.command()
    @click.option("--level", type=click.Choice(["Low", "Legacy", "High"], case_sensitive=False,
                                                deprecated_choices=["Legacy"]))
    def cli(level):
        pass

    # case-insensitive choices complete to their normalized (casefolded) form
    assert _complete(cli, ["--level"], "L") == ["low"]
    assert _complete(cli, ["--level"], "LEG") == ["legacy"]


def test_choice_shell_complete_method():
    choice = click.Choice(SIZES, deprecated_choices=["xl"])
    ctx = click.Context(click.Command("c"))
    param = click.Option(["--s"], type=choice)
    assert [c.value for c in choice.shell_complete(ctx, param, "")] == ["small", "medium", "large", "xxl"]
    assert [c.value for c in choice.shell_complete(ctx, param, "xl")] == ["xl"]
