# Option constraints: conflicts, dependencies and value-conditional requirements

## Motivation

"Mutually exclusive options" (`--json` vs `--yaml`), "this option needs that option"
(`--key` needs `--cert`) and "this option is required in that mode" (`--host` is required
when `--mode remote`) are among the most requested click features. Today authors write
callbacks that inspect `ctx.params`, which is error-prone (callbacks run before later
parameters are processed) and gives inconsistent errors. This request adds three
declarative keyword arguments to `click.Option`.

## Public API

`click.Option` (and therefore `@click.option(...)`) accepts:

```python
conflicts_with: str | Sequence[str] = ()
depends_on: str | Sequence[str] = ()
required_when: Mapping[str, Any] | None = None
```

- Every name refers to **another parameter of the same command**, by the Python name its
  value is stored under in `ctx.params` (`"as_yaml"` for
  `@click.option("--yaml", "as_yaml")`, `"cert"` for `--cert`, `"names"` for
  `@click.argument("names")`). Options and arguments can be named.
- For `conflicts_with` / `depends_on`, a single string is a one-element list. They are
  stored as **tuples** in the attributes `conflicts_with` and `depends_on` (`()` by
  default).
- `required_when` maps parameter names to values. It is stored as a new `dict` in the
  attribute `required_when` (`{}` by default).
- Help output and `to_info_dict()` output are unchanged.

## Two different notions of "present"

- A parameter counts as **provided** when its value came from the command line, an
  environment variable or an interactive prompt, i.e. `ctx.get_parameter_source(name)`
  is `COMMANDLINE`, `ENVIRONMENT` or `PROMPT`. Values from `default=` or the context's
  `default_map` are **not** provided. `conflicts_with` and `depends_on` use provided-ness,
  and so does "the option itself was given" for `required_when`.
- `required_when` conditions compare the other parameter's **final value** in
  `ctx.params` — after type conversion, wherever it came from, **including defaults and
  `default_map`** — with `==` against the configured value.

## The checks

They run when the command parses its arguments, **after all of the command's parameters
have been processed** (declaration order does not matter), and before the callback is
invoked. For each option of the command, in parameter order (`Command.get_params`):

1. **Unknown names.** Every name in `conflicts_with`, `depends_on` and the keys of
   `required_when` must be a parameter of the same command; otherwise a `TypeError` is
   raised whose message contains the unknown name in quotes (`repr()` style). This is
   checked every time the command parses arguments, whether or not the option was given.
2. When the context uses resilient parsing (shell completion), nothing else is checked.
3. If the option **was provided**:
   1. for each name in `conflicts_with`, in order: if that parameter was also provided,
      raise `click.UsageError("Option {option} cannot be used together with {other}.")`;
   2. then for each name in `depends_on`, in order: if that parameter was not provided,
      raise `click.UsageError("Option {option} requires {other}.")`.
4. If the option **was not provided**: for each `name: value` of `required_when`, in
   insertion order: if `ctx.params` holds `name` and its value `== value`, raise
   `click.UsageError("Option {option} is required when {other} is {value}.")`, where
   `{value}` is `repr()` of the configured value (e.g. `'remote'` or `443`).

Only the first violation found is reported. `{option}` and `{other}` are the
parameters' **error hints** — the exact text click already uses in errors such as
`Invalid value for ...` (`Parameter.get_error_hint(ctx)`), for example `'-j' / '--json'`,
`'--token' (env var: 'TOK')` for an option with `show_envvar=True`, or `'[NAMES]...'`
for `@click.argument("names", nargs=-1)`.

A conflict only needs to be declared on one side. Violations are usage errors: exit code
**2** with click's usual usage-error output.

## Examples

```python
import click

@click.command()
@click.option("-j", "--json", "as_json", is_flag=True, conflicts_with="as_yaml")
@click.option("--yaml", "as_yaml", is_flag=True)
@click.option("--key", depends_on=["cert"])
@click.option("--cert", default="default.pem")
@click.option("--mode", type=click.Choice(["local", "remote"]), default="remote")
@click.option("--host", required_when={"mode": "remote"})
def export(as_json, as_yaml, key, cert, mode, host):
    ...
```

```console
$ export -j --yaml --host h
Error: Option '-j' / '--json' cannot be used together with '--yaml'.
$ export --host h --key k.pem
Error: Option '--key' requires '--cert'.
$ export
Error: Option '--host' is required when '--mode' is 'remote'.
$ export --mode local          # OK
$ export --host h              # OK
```

(Each error is preceded by the usual `Usage:` and `Try ... for help.` lines.) Note that
`--key k.pem` fails although `--cert` has a default — a default is not "provided" — while
`--host` is required although `--mode` was not given, because its default value is
`"remote"`.

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing behaviour and
  the existing test-suite must keep working.
