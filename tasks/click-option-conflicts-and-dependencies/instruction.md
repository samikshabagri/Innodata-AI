# Declare options that conflict with, or depend on, other parameters

## Motivation

"Mutually exclusive options" (`--json` vs `--yaml`) and "this option needs that
option" (`--key` needs `--cert`) are among the most frequently requested click
features. Today authors write callbacks that inspect `ctx.params`, which is
error-prone (callbacks run before later parameters are processed) and produces
inconsistent error messages. This request adds two declarative keyword arguments to
`click.Option`.

## Proposed behaviour

### Public API

`click.Option` (and therefore `@click.option(...)`) accepts two new keyword
arguments:

```python
conflicts_with: str | Sequence[str] = ()
depends_on: str | Sequence[str] = ()
```

- Each entry is the **name of another parameter of the same command** — the Python
  name that the parameter's value is stored under in `ctx.params`
  (e.g. `"as_yaml"` for `@click.option("--yaml", "as_yaml")`, `"cert"` for
  `--cert`, `"names"` for `@click.argument("names")`). Options and arguments can
  both be named.
- A single string is treated as a one-element list (`conflicts_with="yaml"` is the
  same as `conflicts_with=["yaml"]`).
- The values are stored on the option as **tuples** in the attributes
  `conflicts_with` and `depends_on` (both `()` by default).
- Help output and `to_info_dict()` output are unchanged.

### When is a parameter "provided"?

A parameter counts as **provided** when its value came from the command line, from
an environment variable, or from an interactive prompt — i.e. when
`ctx.get_parameter_source(name)` is `ParameterSource.COMMANDLINE`,
`ParameterSource.ENVIRONMENT` or `ParameterSource.PROMPT`. Values that come from
`default=` or from the context's `default_map` do **not** count as provided.

### The checks

The checks run when the command parses its arguments, **after all of the command's
parameters have been processed** (so declaration order does not matter), and before
the command callback is invoked.

For each option of the command that declares `conflicts_with`/`depends_on`, in the
command's parameter order (`Command.get_params`):

1. **Unknown names.** Every name in `conflicts_with` and `depends_on` must be the name
   of a parameter of the same command. Otherwise a `TypeError` is raised whose
   message contains the unknown name (in quotes, `repr()` style). This check is done
   every time the command parses arguments, whether or not the option was given.
2. If the option was **not provided**, nothing else is checked for it.
3. **Conflicts.** For each name in `conflicts_with`, in order: if that parameter was
   also provided, raise `click.UsageError` with the message

   `Option {option} cannot be used together with {other}.`

4. **Dependencies.** Then, for each name in `depends_on`, in order: if that
   parameter was **not** provided, raise `click.UsageError` with the message

   `Option {option} requires {other}.`

Only the first violation found is reported. In both messages `{option}` and
`{other}` are the parameters' **error hints** — the exact text click already uses to
name a parameter in errors such as `Invalid value for ...`, i.e.
`Parameter.get_error_hint(ctx)`. For example:

- `@click.option("-j", "--json")` → `'-j' / '--json'`
- an option with `envvar="TOK", show_envvar=True` → `'--token' (env var: 'TOK')`
- `@click.argument("names", nargs=-1)` → `'[NAMES]...'`

A conflict only needs to be declared on one side: `--json` declaring
`conflicts_with="as_yaml"` rejects `--json --yaml` even if `--yaml` declares nothing.

When the context uses resilient parsing (shell completion), the conflict and
dependency checks are skipped (the unknown-name `TypeError` still applies).

As usage errors, violations exit with code **2** and print click's usual usage
error output (`Usage: ...`, `Try '... --help' for help.`, `Error: <message>`).

## Examples

```python
import click

@click.command()
@click.option("-j", "--json", "as_json", is_flag=True, conflicts_with="as_yaml")
@click.option("--yaml", "as_yaml", is_flag=True)
@click.option("--key", depends_on=["cert"])
@click.option("--cert", default="default.pem")
def export(as_json, as_yaml, key, cert):
    ...
```

```console
$ export -j --yaml
Usage: export [OPTIONS]
Try 'export --help' for help.

Error: Option '-j' / '--json' cannot be used together with '--yaml'.

$ export --key k.pem
Usage: export [OPTIONS]
Try 'export --help' for help.

Error: Option '--key' requires '--cert'.

$ export --key k.pem --cert c.pem      # OK
$ export --json                       # OK: --yaml was not provided
```

Note that `--key k.pem` alone fails even though `--cert` has a default: a default
value is not "provided".

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing
  behaviour and the existing test-suite must keep working; commands that don't use
  the new arguments behave exactly as before.
