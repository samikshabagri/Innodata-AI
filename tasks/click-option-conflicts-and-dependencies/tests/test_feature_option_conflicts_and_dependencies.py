"""Tests for Option(conflicts_with=..., depends_on=...)."""

import pytest

import click
from click.core import ParameterSource


def _formats_cli():
    @click.command()
    @click.option("-j", "--json", "as_json", is_flag=True, conflicts_with="as_yaml")
    @click.option("--yaml", "as_yaml", is_flag=True)
    @click.option("--csv", "as_csv", is_flag=True, conflicts_with=["as_json", "as_yaml"])
    def cli(as_json, as_yaml, as_csv):
        click.echo(f"json={as_json} yaml={as_yaml} csv={as_csv}")

    return cli


def test_attributes_are_tuples():
    opt = click.Option(["--a"], conflicts_with="b", depends_on=["c", "d"])
    assert opt.conflicts_with == ("b",)
    assert opt.depends_on == ("c", "d")
    plain = click.Option(["--z"])
    assert plain.conflicts_with == ()
    assert plain.depends_on == ()


def test_conflict_is_a_usage_error(runner):
    result = runner.invoke(_formats_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Option '-j' / '--json' cannot be used together with '--yaml'.\n"
    )
    assert "Usage: cli [OPTIONS]" in result.output
    assert "json=" not in result.output


def test_conflict_declared_on_one_side_only(runner):
    result = runner.invoke(_formats_cli(), ["--yaml", "-j"])
    assert result.exit_code == 2
    assert "Option '-j' / '--json' cannot be used together with '--yaml'." in result.output


def test_options_alone_are_fine(runner):
    cli = _formats_cli()
    assert runner.invoke(cli, ["--json"]).output == "json=True yaml=False csv=False\n"
    assert runner.invoke(cli, ["--yaml"]).output == "json=False yaml=True csv=False\n"
    assert runner.invoke(cli, ["--csv"]).output == "json=False yaml=False csv=True\n"
    assert runner.invoke(cli, []).exit_code == 0


def test_first_violation_in_parameter_order(runner):
    cli = _formats_cli()
    result = runner.invoke(cli, ["--csv", "--yaml", "--json"])
    assert result.exit_code == 2
    # --json is checked before --csv because it comes first in get_params()
    assert result.output.endswith(
        "Error: Option '-j' / '--json' cannot be used together with '--yaml'.\n"
    )
    result = runner.invoke(cli, ["--csv", "--yaml"])
    assert result.output.endswith(
        "Error: Option '--csv' cannot be used together with '--yaml'.\n"
    )


def test_other_parameter_named_by_its_error_hint(runner):
    cli = _formats_cli()
    result = runner.invoke(cli, ["--csv", "-j"])
    assert result.exit_code == 2
    assert result.output.endswith(
        "Error: Option '--csv' cannot be used together with '-j' / '--json'.\n"
    )


def test_dependency_missing(runner):
    @click.command()
    @click.option("--key", depends_on="cert")
    @click.option("--cert")
    def cli(key, cert):
        click.echo(f"{key} {cert}")

    result = runner.invoke(cli, ["--key", "k.pem"])
    assert result.exit_code == 2
    assert result.output.endswith("Error: Option '--key' requires '--cert'.\n")
    result = runner.invoke(cli, ["--key", "k.pem", "--cert", "c.pem"])
    assert result.exit_code == 0
    assert result.output == "k.pem c.pem\n"
    assert runner.invoke(cli, ["--cert", "c.pem"]).exit_code == 0


def test_default_does_not_count_as_provided(runner):
    @click.command()
    @click.option("--region", depends_on=["zone"])
    @click.option("--zone", default="eu-1")
    @click.option("--fast", is_flag=True, conflicts_with="zone")
    def cli(region, zone, fast):
        click.echo(f"{region} {zone} {fast}")

    result = runner.invoke(cli, ["--region", "west"])
    assert result.exit_code == 2
    assert "Option '--region' requires '--zone'." in result.output
    # --fast conflicts with --zone, but --zone only has its default value
    result = runner.invoke(cli, ["--fast"])
    assert result.exit_code == 0
    assert result.output == "None eu-1 True\n"


def test_default_map_does_not_count_as_provided(runner):
    @click.command()
    @click.option("--mode", conflicts_with="level")
    @click.option("--level")
    def cli(mode, level):
        click.echo(f"{mode} {level}")

    result = runner.invoke(cli, ["--mode", "m"], default_map={"level": "3"})
    assert result.exit_code == 0
    assert result.output == "m 3\n"


def test_environment_counts_as_provided(runner):
    @click.command()
    @click.option("--token", envvar="SVC_TOKEN", depends_on="user")
    @click.option("--user")
    @click.option("--anonymous", is_flag=True, conflicts_with="token")
    def cli(token, user, anonymous):
        ctx = click.get_current_context()
        click.echo(ctx.get_parameter_source("token").name)

    result = runner.invoke(cli, [], env={"SVC_TOKEN": "t0k"})
    assert result.exit_code == 2
    assert "Option '--token' requires '--user'." in result.output
    result = runner.invoke(cli, ["--user", "ann"], env={"SVC_TOKEN": "t0k"})
    assert result.output == "ENVIRONMENT\n"
    result = runner.invoke(cli, ["--anonymous", "--user", "u"], env={"SVC_TOKEN": "t"})
    assert result.exit_code == 2
    assert "Option '--anonymous' cannot be used together with '--token'." in result.output


def test_error_hint_includes_envvar_when_shown(runner):
    @click.command()
    @click.option("--api-key", envvar="API_KEY", show_envvar=True, depends_on="account")
    @click.option("--account")
    def cli(api_key, account):
        pass

    result = runner.invoke(cli, ["--api-key", "x"])
    assert result.output.endswith(
        "Error: Option '--api-key' (env var: 'API_KEY') requires '--account'.\n"
    )


def test_prompt_counts_as_provided(runner):
    @click.command()
    @click.option("--batch", is_flag=True, conflicts_with="name")
    @click.option("--name", prompt=True)
    def cli(batch, name):
        click.echo(f"hello {name}")

    result = runner.invoke(cli, ["--batch"], input="sam\n")
    assert result.exit_code == 2
    assert "Option '--batch' cannot be used together with '--name'." in result.output
    result = runner.invoke(cli, [], input="sam\n")
    assert result.exit_code == 0
    assert "hello sam" in result.output


def test_arguments_can_be_named(runner):
    @click.command()
    @click.option("--all", "all_", is_flag=True, conflicts_with="paths")
    @click.option("--recursive", is_flag=True, depends_on="paths")
    @click.argument("paths", nargs=-1)
    def cli(all_, recursive, paths):
        click.echo(f"{all_} {recursive} {list(paths)}")

    result = runner.invoke(cli, ["--all", "a.txt"])
    assert result.exit_code == 2
    assert "Option '--all' cannot be used together with '[PATHS]...'." in result.output
    assert runner.invoke(cli, ["--all"]).output == "True False []\n"
    result = runner.invoke(cli, ["--recursive"])
    assert "Option '--recursive' requires '[PATHS]...'." in result.output
    assert runner.invoke(cli, ["--recursive", "d"]).output == "False True ['d']\n"


def test_conflicts_checked_before_dependencies(runner):
    @click.command()
    @click.option("--x", is_flag=True, conflicts_with="y", depends_on="z")
    @click.option("--y", is_flag=True)
    @click.option("--z", is_flag=True)
    def cli(x, y, z):
        pass

    result = runner.invoke(cli, ["--x", "--y"])
    assert result.output.endswith("Error: Option '--x' cannot be used together with '--y'.\n")


def test_checks_run_after_all_parameters_processed(runner):
    seen = []

    @click.command()
    @click.option("--early", is_flag=True, depends_on="late")
    @click.option("--late", callback=lambda ctx, p, v: seen.append(v) or v)
    def cli(early, late):
        click.echo("invoked")

    result = runner.invoke(cli, ["--early", "--late", "v"])
    assert result.exit_code == 0
    assert result.output == "invoked\n"
    result = runner.invoke(cli, ["--early"])
    assert result.exit_code == 2
    assert seen[-1] is None
    assert "invoked" not in result.output


@pytest.mark.parametrize("attr", ["conflicts_with", "depends_on"])
def test_unknown_name_raises_type_error(runner, attr):
    @click.command()
    @click.option("--a", **{attr: ["b", "missing_param"]})
    @click.option("--b")
    def cli(a, b):
        click.echo("ran")

    result = runner.invoke(cli, [])
    assert isinstance(result.exception, TypeError)
    assert "'missing_param'" in str(result.exception)
    assert "ran" not in result.output


def test_resilient_parsing_skips_checks():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with="as_yaml")
    @click.option("--yaml", "as_yaml", is_flag=True)
    def cli(as_json, as_yaml):
        pass

    ctx = cli.make_context("cli", ["--json", "--yaml"], resilient_parsing=True)
    assert ctx.params == {"as_json": True, "as_yaml": True}
    assert ctx.get_parameter_source("as_yaml") is ParameterSource.COMMANDLINE

    with pytest.raises(click.UsageError) as exc_info:
        cli.make_context("cli", ["--json", "--yaml"])
    assert exc_info.value.exit_code == 2
