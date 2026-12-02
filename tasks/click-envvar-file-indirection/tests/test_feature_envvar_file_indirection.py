"""Tests for Option(envvar_file_suffix=...)."""

import click
from click.core import ParameterSource


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content.encode("utf-8"))
    return str(path)


def _cli(**option_kwargs):
    @click.command()
    @click.option("--secret", **option_kwargs)
    def cli(secret):
        source = click.get_current_context().get_parameter_source("secret")
        click.echo(f"{secret!r} {source.name}")

    return cli


def test_attribute():
    assert click.Option(["--a"], envvar_file_suffix="_FILE").envvar_file_suffix == "_FILE"
    assert click.Option(["--a"]).envvar_file_suffix is None
    assert click.Option(["--a"], envvar_file_suffix="").envvar_file_suffix is None


def test_value_read_from_file(runner, tmp_path):
    path = _write(tmp_path, "token", "abc123\n")
    cli = _cli(envvar="API_TOKEN", envvar_file_suffix="_FILE")
    result = runner.invoke(cli, [], env={"API_TOKEN_FILE": path})
    assert result.exit_code == 0
    assert result.output == "'abc123' ENVIRONMENT\n"


def test_only_one_trailing_newline_removed(runner, tmp_path):
    cli = _cli(envvar="API_TOKEN", envvar_file_suffix="_FILE")
    path = _write(tmp_path, "a", "two lines\nend\n\n")
    assert runner.invoke(cli, [], env={"API_TOKEN_FILE": path}).output == (
        "'two lines\\nend\\n' ENVIRONMENT\n"
    )
    path = _write(tmp_path, "b", "  spaced  ")
    assert runner.invoke(cli, [], env={"API_TOKEN_FILE": path}).output == (
        "'  spaced  ' ENVIRONMENT\n"
    )


def test_crlf_line_ending_removed(runner, tmp_path):
    path = tmp_path / "crlf"
    path.write_bytes(b"value-9\r\n")
    cli = _cli(envvar="API_TOKEN", envvar_file_suffix="_FILE")
    assert runner.invoke(cli, [], env={"API_TOKEN_FILE": str(path)}).output == (
        "'value-9' ENVIRONMENT\n"
    )


def test_file_is_read_as_utf8(runner, tmp_path):
    path = _write(tmp_path, "utf", "grüße✓\n")
    cli = _cli(envvar="GREETING", envvar_file_suffix="_FILE")
    result = runner.invoke(cli, [], env={"GREETING_FILE": path})
    assert result.output == "'grüße✓' ENVIRONMENT\n"


def test_direct_variable_wins_over_file(runner, tmp_path):
    path = _write(tmp_path, "pw", "from-file\n")
    cli = _cli(envvar="DB_PASS", envvar_file_suffix="_FILE")
    env = {"DB_PASS": "from-env", "DB_PASS_FILE": path}
    assert runner.invoke(cli, [], env=env).output == "'from-env' ENVIRONMENT\n"
    env = {"DB_PASS": "", "DB_PASS_FILE": path}
    assert runner.invoke(cli, [], env=env).output == "'from-file' ENVIRONMENT\n"


def test_command_line_wins(runner, tmp_path):
    path = _write(tmp_path, "pw", "from-file\n")
    cli = _cli(envvar="DB_PASS", envvar_file_suffix="_FILE")
    result = runner.invoke(cli, ["--secret", "cli"], env={"DB_PASS_FILE": path})
    assert result.output == "'cli' COMMANDLINE\n"


def test_names_checked_in_order(runner, tmp_path):
    first = _write(tmp_path, "first", "one\n")
    cli = _cli(envvar=["PRIMARY", "SECONDARY"], envvar_file_suffix="_FILE")
    env = {"PRIMARY_FILE": first, "SECONDARY": "two"}
    assert runner.invoke(cli, [], env=env).output == "'one' ENVIRONMENT\n"
    env = {"SECONDARY": "two"}
    assert runner.invoke(cli, [], env=env).output == "'two' ENVIRONMENT\n"
    second = _write(tmp_path, "second", "three\n")
    env = {"SECONDARY_FILE": second}
    assert runner.invoke(cli, [], env=env).output == "'three' ENVIRONMENT\n"


def test_empty_file_continues_lookup(runner, tmp_path):
    empty = _write(tmp_path, "empty", "\n")
    cli = _cli(envvar=["PRIMARY", "SECONDARY"], envvar_file_suffix="_FILE", default="dflt")
    env = {"PRIMARY_FILE": empty, "SECONDARY": "next"}
    assert runner.invoke(cli, [], env=env).output == "'next' ENVIRONMENT\n"
    env = {"PRIMARY_FILE": empty}
    assert runner.invoke(cli, [], env=env).output == "'dflt' DEFAULT\n"


def test_auto_envvar_prefix_name(runner, tmp_path):
    path = _write(tmp_path, "port", "8443\n")

    @click.command(context_settings={"auto_envvar_prefix": "SVC"})
    @click.option("--port", type=int, envvar_file_suffix="_FILE")
    def cli(port):
        click.echo(port + 1)

    result = runner.invoke(cli, [], env={"SVC_PORT_FILE": path})
    assert result.exit_code == 0
    assert result.output == "8444\n"


def test_explicit_envvar_before_auto_name(runner, tmp_path):
    auto = _write(tmp_path, "auto", "auto-value\n")

    @click.command(context_settings={"auto_envvar_prefix": "SVC"})
    @click.option("--host", envvar="HOSTNAME_OVERRIDE", envvar_file_suffix="_FILE")
    def cli(host):
        click.echo(host)

    env = {"SVC_HOST_FILE": auto, "HOSTNAME_OVERRIDE": "explicit"}
    assert runner.invoke(cli, [], env=env).output == "explicit\n"
    assert runner.invoke(cli, [], env={"SVC_HOST_FILE": auto}).output == "auto-value\n"


def test_no_auto_name_when_autoenv_disabled(runner, tmp_path):
    auto = _write(tmp_path, "auto", "auto-value\n")

    @click.command(context_settings={"auto_envvar_prefix": "SVC"})
    @click.option("--host", allow_from_autoenv=False, envvar_file_suffix="_FILE")
    def cli(host):
        click.echo(repr(host))

    assert runner.invoke(cli, [], env={"SVC_HOST_FILE": auto}).output == "None\n"


def test_custom_suffix(runner, tmp_path):
    path = _write(tmp_path, "p", "custom\n")
    cli = _cli(envvar="CREDS", envvar_file_suffix="_PATH")
    assert runner.invoke(cli, [], env={"CREDS_PATH": path}).output == "'custom' ENVIRONMENT\n"
    assert runner.invoke(cli, [], env={"CREDS_FILE": path}).output == "None DEFAULT\n"


def test_without_suffix_file_variables_are_ignored(runner, tmp_path):
    path = _write(tmp_path, "p", "from-file\n")

    @click.command()
    @click.option("--plain", envvar="CREDS")
    @click.option("--opted", envvar="TOKEN", envvar_file_suffix="_FILE")
    def cli(plain, opted):
        click.echo(f"{plain!r} {opted!r}")

    env = {"CREDS_FILE": path, "TOKEN_FILE": path}
    assert runner.invoke(cli, [], env=env).output == "None 'from-file'\n"


def test_value_is_type_converted_and_split(runner, tmp_path):
    path = _write(tmp_path, "ids", "4 8 15\n")

    @click.command()
    @click.option("--id", "ids", type=int, multiple=True, envvar="IDS", envvar_file_suffix="_FILE")
    def cli(ids):
        click.echo(sum(ids))
        click.echo(click.get_current_context().get_parameter_source("ids").name)

    result = runner.invoke(cli, [], env={"IDS_FILE": path})
    assert result.output == "27\nENVIRONMENT\n"


def test_flag_from_file(runner, tmp_path):
    path = _write(tmp_path, "flag", "true\n")

    @click.command()
    @click.option("--dry-run", is_flag=True, envvar="DRY_RUN", envvar_file_suffix="_FILE")
    def cli(dry_run):
        click.echo(dry_run)

    assert runner.invoke(cli, [], env={"DRY_RUN_FILE": path}).output == "True\n"


def test_unreadable_file_is_bad_parameter(runner, tmp_path):
    missing = str(tmp_path / "does-not-exist")
    cli = _cli(envvar="DB_PASS", envvar_file_suffix="_FILE")
    result = runner.invoke(cli, [], env={"DB_PASS_FILE": missing})
    assert result.exit_code == 2
    assert result.output.endswith(
        f"Error: Invalid value for '--secret': Could not read '{missing}' given by"
        " environment variable DB_PASS_FILE.\n"
    )


def test_directory_is_unreadable(runner, tmp_path):
    cli = _cli(envvar="DB_PASS", envvar_file_suffix="_KEYFILE")
    result = runner.invoke(cli, [], env={"DB_PASS_KEYFILE": str(tmp_path)})
    assert result.exit_code == 2
    assert f"Could not read '{tmp_path}' given by environment variable DB_PASS_KEYFILE." in (
        result.output
    )


def test_source_is_environment(monkeypatch, tmp_path):
    @click.command()
    @click.option("--level", envvar="LVL", envvar_file_suffix="_FILE")
    def cli(level):
        pass

    monkeypatch.setenv("LVL_FILE", _write(tmp_path, "lvl", "7\n"))
    ctx = cli.make_context("cli", [])
    assert ctx.params["level"] == "7"
    assert ctx.get_parameter_source("level") is ParameterSource.ENVIRONMENT
