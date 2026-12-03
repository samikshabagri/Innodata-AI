"""Tests for Option(conflicts_with=..., depends_on=..., required_when=...)."""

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
    assert plain.required_when == {}
    mapping = {"mode": "remote"}
    opt = click.Option(["--host"], required_when=mapping)
    assert opt.required_when == {"mode": "remote"}
    assert opt.required_when is not mapping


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


@pytest.mark.parametrize("attr", ["conflicts_with", "depends_on", "required_when"])
def test_unknown_name_raises_type_error(runner, attr):
    value = {"b": 1, "missing_param": 2} if attr == "required_when" else ["b", "missing_param"]

    @click.command()
    @click.option("--a", **{attr: value})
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


def _deploy_cli():
    @click.command()
    @click.option("--mode", type=click.Choice(["local", "remote"]), default="remote")
    @click.option("--host", required_when={"mode": "remote"})
    @click.option("--port", type=int, default=8080, envvar="DEPLOY_PORT")
    @click.option("--tls-cert", required_when={"port": 443})
    def cli(mode, host, port, tls_cert):
        click.echo(f"{mode} {host} {port} {tls_cert}")

    return cli


def test_required_when_triggered_by_default_value(runner):
    result = runner.invoke(_deploy_cli(), [])
    assert result.exit_code == 2
    assert result.output.endswith("Error: Option '--host' is required when '--mode' is 'remote'.\n")
    assert "Usage:" in result.output


def test_required_when_condition_not_met(runner):
    result = runner.invoke(_deploy_cli(), ["--mode", "local"])
    assert result.exit_code == 0
    assert result.output == "local None 8080 None\n"


def test_required_when_satisfied_by_providing_option(runner):
    result = runner.invoke(_deploy_cli(), ["--host", "h1"])
    assert result.output == "remote h1 8080 None\n"
    result = runner.invoke(_deploy_cli(), ["--mode", "local", "--host", "h2"])
    assert result.output == "local h2 8080 None\n"


def test_required_when_compares_converted_value(runner):
    result = runner.invoke(_deploy_cli(), ["--host", "h", "--port", "0443"])
    assert result.exit_code == 2
    assert result.output.endswith("Error: Option '--tls-cert' is required when '--port' is 443.\n")
    result = runner.invoke(_deploy_cli(), ["--host", "h"], env={"DEPLOY_PORT": "443"})
    assert "Option '--tls-cert' is required when '--port' is 443." in result.output
    result = runner.invoke(_deploy_cli(), ["--host", "h", "--port", "443", "--tls-cert", "c.pem"])
    assert result.output == "remote h 443 c.pem\n"


def test_required_when_default_map_counts_as_value(runner):
    result = runner.invoke(_deploy_cli(), ["--host", "h"], default_map={"port": 443})
    assert result.exit_code == 2
    assert "Option '--tls-cert' is required when '--port' is 443." in result.output


def test_own_default_does_not_satisfy_required_when(runner):
    @click.command()
    @click.option("--level", default="debug")
    @click.option("--log-file", default="app.log", required_when={"level": "debug"})
    def cli(level, log_file):
        click.echo(log_file)

    result = runner.invoke(cli, [])
    assert result.exit_code == 2
    assert "Option '--log-file' is required when '--level' is 'debug'." in result.output
    assert runner.invoke(cli, ["--log-file", "x.log"]).output == "x.log\n"
    result = runner.invoke(cli, [], env={"LOGGER_FILE": "y"})
    assert result.exit_code == 2


def test_required_when_environment_and_prompt_count_as_provided(runner):
    @click.command()
    @click.option("--mode", default="remote")
    @click.option("--host", envvar="SVC_HOST", required_when={"mode": "remote"})
    @click.option("--user", prompt=True, required_when={"mode": "remote"})
    def cli(mode, host, user):
        click.echo(f"{host} {user}")

    result = runner.invoke(cli, [], env={"SVC_HOST": "envhost"}, input="ann\n")
    assert result.exit_code == 0
    assert result.output.endswith("envhost ann\n")


def test_required_when_any_entry_and_order(runner):
    @click.command()
    @click.option("--a", default="x")
    @click.option("--b", type=int, default=1)
    @click.option("--target", required_when={"a": "y", "b": 1})
    @click.option("--other", required_when={"a": "x"})
    def cli(a, b, target, other):
        click.echo("ok")

    result = runner.invoke(cli, [])
    assert result.output.endswith("Error: Option '--target' is required when '--b' is 1.\n")
    result = runner.invoke(cli, ["--b", "2"])
    assert result.output.endswith("Error: Option '--other' is required when '--a' is 'x'.\n")
    result = runner.invoke(cli, ["--a", "y", "--b", "2"])
    assert result.output.endswith("Error: Option '--target' is required when '--a' is 'y'.\n")
    assert runner.invoke(cli, ["--b", "2", "--a", "z"]).output == "ok\n"


def test_required_when_with_flag_and_argument(runner):
    @click.command()
    @click.option("--upload", is_flag=True)
    @click.option("--bucket", required_when={"upload": True})
    @click.option("--dest", required_when={"paths": ()})
    @click.argument("paths", nargs=-1)
    def cli(upload, bucket, dest, paths):
        click.echo(f"{upload} {bucket} {dest} {list(paths)}")

    result = runner.invoke(cli, ["--upload", "f"])
    assert "Option '--bucket' is required when '--upload' is True." in result.output
    result = runner.invoke(cli, [])
    assert "Option '--dest' is required when '[PATHS]...' is ()." in result.output
    assert runner.invoke(cli, ["f"]).output == "False None None ['f']\n"


def test_conflicts_reported_before_required_when_of_later_option(runner):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with="as_yaml")
    @click.option("--yaml", "as_yaml", is_flag=True)
    @click.option("--mode", default="remote")
    @click.option("--host", required_when={"mode": "remote"})
    def cli(as_json, as_yaml, mode, host):
        pass

    result = runner.invoke(cli, ["--json", "--yaml"])
    assert result.output.endswith("Error: Option '--json' cannot be used together with '--yaml'.\n")


def test_required_when_skipped_with_resilient_parsing():
    cli = _deploy_cli()
    ctx = cli.make_context("cli", [], resilient_parsing=True)
    assert ctx.params["host"] is None
