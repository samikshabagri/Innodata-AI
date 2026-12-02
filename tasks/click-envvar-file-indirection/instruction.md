# Read option values from files named by `*_FILE` environment variables

## Motivation

Container platforms (Docker/Compose secrets, Kubernetes secret volumes) hand secrets
to programs as **files**, and the widely used convention is to point at such a file
with a second variable carrying a `_FILE` suffix: many official images accept either
`POSTGRES_PASSWORD` or `POSTGRES_PASSWORD_FILE`. click applications currently have to
implement this by hand for every option. This request lets an option opt into the
convention.

## Proposed behaviour

### Public API

`click.Option` (and therefore `@click.option(...)`) accepts a new keyword argument:

```python
envvar_file_suffix: str | None = None
```

It is stored on the option as the attribute `envvar_file_suffix`. An empty string is
treated the same as `None` (the attribute is then `None`). When it is `None`, the
option behaves exactly as today. `to_info_dict()` output and help output (including
`show_envvar`) are unchanged.

### Lookup rules

When `envvar_file_suffix` is set, the option looks up its value from the environment
as follows. First build the ordered list of variable names the option consults today:

1. the names given in `envvar` (a single string, or each name of a list, in order);
2. then, if the option allows auto env vars (`allow_from_autoenv`, the default) and
   the context has an `auto_envvar_prefix`, the automatic name
   `{auto_envvar_prefix}_{NAME}` (the option's name upper-cased, as today).

Then, for each name `NAME` in that order:

- if the variable `NAME` is set to a non-empty value, that value is used;
- otherwise, if the variable `NAME + suffix` (for example `DB_PASSWORD_FILE`) is set
  to a non-empty value, it is a path: the file is read as UTF-8 text, **one**
  trailing line ending (`\n` or `\r\n`) is removed if present, and the result is
  used — unless it is empty, in which case the lookup continues with the next name;
- otherwise continue with the next name.

So a directly set variable always wins over its own file variant, and earlier names
win over later names. If nothing is found the option falls back to its default, as
today.

A value read from a file is treated exactly like a value read from an environment
variable: it is converted by the option's type, split for `multiple=True` or
`nargs > 1` options in the same way as environment values, and
`ctx.get_parameter_source(name)` reports `ParameterSource.ENVIRONMENT`. Values given
on the command line still take precedence over the environment.

### Errors

If the file named by a `*_FILE` variable cannot be read (it does not exist, is a
directory, permission denied, ...), click raises `click.BadParameter` for the option
with the message

```
Could not read '{path}' given by environment variable {name}.
```

where `{path}` is the value of the variable and `{name}` is the full name of the
`*_FILE` variable. On the command line this shows up as a normal
`Invalid value for ...` usage error with exit code 2, for example:

```
Error: Invalid value for '--password': Could not read '/run/secrets/missing' given by environment variable DB_PASSWORD_FILE.
```

## Examples

```python
import click

@click.command(context_settings={"auto_envvar_prefix": "APP"})
@click.option("--password", envvar="DB_PASSWORD", envvar_file_suffix="_FILE")
@click.option("--port", type=int, envvar_file_suffix="_FILE")
def serve(password, port):
    click.echo(f"{password} {port}")
```

```console
$ printf 's3cret\n' > /run/secrets/db
$ DB_PASSWORD_FILE=/run/secrets/db serve
s3cret None
$ DB_PASSWORD=direct DB_PASSWORD_FILE=/run/secrets/db serve
direct None
$ printf '8080\n' > /tmp/port
$ APP_PORT_FILE=/tmp/port serve
None 8080
```

The suffix is configurable, e.g. `envvar_file_suffix="_PATH"` makes the option read
`DB_PASSWORD_PATH`.

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing
  behaviour and the existing test-suite must keep working; options without
  `envvar_file_suffix` must not look at `*_FILE` variables at all.
