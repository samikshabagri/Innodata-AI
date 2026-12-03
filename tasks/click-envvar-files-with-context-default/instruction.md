# Read option values from files named by `*_FILE` environment variables

## Motivation

Container platforms (Docker/Compose secrets, Kubernetes secret volumes) hand secrets to
programs as **files** and point to them with a second variable carrying a `_FILE`
suffix: many official images accept either `POSTGRES_PASSWORD` or
`POSTGRES_PASSWORD_FILE`. click applications have to implement this by hand for every
option. This request lets an option — or a whole command tree — opt into the convention.

## Public API

1. `click.Option` (and `@click.option`) accepts
   `envvar_file_suffix: str | False | None = None`, stored as the attribute
   `envvar_file_suffix` (an empty string is stored as `None`):
   - a string: use that suffix for this option;
   - `None` (default): use the context's `auto_envvar_file_suffix` (below);
   - `False`: never read files for this option, even if the context sets a suffix.
2. `click.Context` accepts `auto_envvar_file_suffix: str | None = None` (normally given
   through `context_settings`), stored as the attribute `auto_envvar_file_suffix` (an
   empty string is stored as `None`). When it is `None` and the context has a parent, the
   parent's value is used — so setting it on a group applies to all its subcommands.

The option's **effective suffix** is its own string, or `None` if it is `False`, or else
the context's `auto_envvar_file_suffix`. With no effective suffix, the option behaves
exactly as today and never looks at file variables. `to_info_dict()` output (for options
and contexts) and error hints are unchanged.

## Lookup rules

With an effective suffix, first build the ordered list of variable names the option
consults today:

1. the names given in `envvar` (a string, or each name of a list, in order);
2. then, if the option allows auto env vars (`allow_from_autoenv`, the default) and the
   context has an `auto_envvar_prefix`, the automatic name `{auto_envvar_prefix}_{NAME}`
   (as today; for a subcommand this already includes the subcommand name, e.g.
   `APP_RUN_TOKEN`).

Then, for each name `NAME` in that order:

- if `NAME` is set to a non-empty value, that value is used (and it is **not** treated as
  a file value);
- otherwise, if `NAME + suffix` is set to a non-empty value, it is a path: the file is
  read as UTF-8 **without newline translation**, exactly **one** trailing line ending
  (`\n` or `\r\n`) is removed if present, and the result is used — unless it is empty,
  in which case the lookup continues with the next name;
- otherwise continue with the next name.

A directly set variable wins over its own file variant; earlier names win over later
names; command-line values still win over the environment; if nothing is found the option
falls back to its default. `ctx.get_parameter_source(name)` reports
`ParameterSource.ENVIRONMENT` for values read from files.

## Values that come from a file

A value read from a file is converted by the option's type like any environment value,
with one difference for options that take several values (`multiple=True` and/or
`nargs != 1`): the file content is split into **lines** (each line is one value, lines
are not split further, and blank or whitespace-only lines are ignored) instead of being
split by the type's environment-variable splitting. For `multiple=True` with
`nargs > 1`, the lines are then grouped into tuples of `nargs`, exactly as click groups
split environment values today. Values from a directly set variable keep today's
splitting rules.

## Help output

When the option shows its environment variables (`show_envvar=True`) and has an effective
suffix, every listed variable is followed by its file variant, e.g.
`[env var: DB_PASSWORD, DB_PASSWORD_FILE]`. Without an effective suffix the listing is
unchanged.

## Errors

If the file named by a `*_FILE` variable cannot be read (does not exist, is a directory,
permission denied, ...), click raises `click.BadParameter` for the option with the
message

```
Could not read '{path}' given by environment variable {name}.
```

where `{path}` is the variable's value and `{name}` the full name of the file variable.
On the command line it is a normal `Invalid value for ...` usage error with exit code 2.

## Examples

```python
import click

@click.group(context_settings={"auto_envvar_prefix": "APP",
                               "auto_envvar_file_suffix": "_FILE"})
def cli():
    pass

@cli.command()
@click.option("--token", show_envvar=True)
@click.option("--tag", "tags", multiple=True, envvar="TAGS")
@click.option("--plain", envvar="PLAIN", envvar_file_suffix=False)
def run(token, tags, plain):
    click.echo(f"{token} {tags} {plain}")
```

```console
$ printf 'tok\n' > /run/secrets/token
$ printf 'red\nlight blue\n' > /tmp/tags
$ APP_RUN_TOKEN_FILE=/run/secrets/token TAGS_FILE=/tmp/tags PLAIN_FILE=/tmp/x cli run
tok ('red', 'light blue') None
$ TAGS="red blue" cli run
None ('red', 'blue') None
$ cli run --help
...
  --token TEXT  [env var: APP_RUN_TOKEN, APP_RUN_TOKEN_FILE]
...
```

A single option can also choose its own suffix: `envvar_file_suffix="_PATH"` makes it
read `NAME_PATH` instead.

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing behaviour and
  the existing test-suite must keep working.
