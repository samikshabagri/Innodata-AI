# Deprecated choice values, and deprecated items as a shell-completion fallback

## Motivation

click lets authors deprecate options (`@click.option(..., deprecated=True)`) and commands
(`@cli.command(deprecated=True)`), but shell completion keeps advertising them next to
their replacements, and there is no way at all to deprecate a single *value* of a
`click.Choice` (say `--size xl` being replaced by `--size large`). This request adds
deprecated choice values and makes every deprecated item a **fallback** in completion:
offered only when nothing that is not deprecated matches what the user typed.

## Public API

`click.Choice` accepts a new keyword argument:

```python
Choice(choices, case_sensitive=True, deprecated_choices=())
```

- `deprecated_choices` is an iterable of values from `choices`; it is stored as a tuple
  in the attribute `deprecated_choices`.
- If a value of `deprecated_choices` is not in `choices`, the constructor raises
  `ValueError` whose message contains that value (`repr()` style).
- `Choice.to_info_dict()` output is unchanged.

No other new names are added.

## Deprecated choice values

1. **Still accepted.** Conversion is unchanged: a deprecated value converts to its choice
   like any other, with the usual case-insensitivity and token normalization.
2. **Warning.** When a parameter whose type is such a `Choice` gets its value from the
   command line, an environment variable or a prompt (not from `default=` or
   `default_map`), click writes, for each **distinct** deprecated choice in the value (in
   order of first appearance; for `multiple=True` / `nargs` values every element counts),
   one line to **stderr**:

   ```
   DeprecationWarning: The choice {choice!r} of {param_type} {name!r} is deprecated.
   ```

   `choice` is the converted choice value, `param_type` is `option` or `argument`
   (`Parameter.param_type_name`) and `name` is the parameter's Python name (e.g.
   `'size'`). Like click's existing deprecation warnings it is styled red (the colour is
   stripped when output is not a terminal). The command still runs normally.
3. **Hidden from listings.** While at least one choice is not deprecated, deprecated
   choices are left out of:
   - the help metavar (`--size [small|medium|large]`), including the variant shown when
     `show_choices=False` (type names are computed from the listed choices only);
   - the invalid-choice error message (`'huge' is not one of 'small', 'medium', 'large'.`;
     the singular form `'x' is not 'small'.` is used when exactly one choice is listed);
   - the missing-value message (`Choose from: ...`).

   If every choice is deprecated, all choices are listed as before.

## Shell completion: the fallback rule

Apply this rule **separately** to each of these candidate lists:

1. **Option names** offered by `Command.shell_complete` when the incomplete value starts
   with a non-alphanumeric character. All names of an option (including secondary names
   such as `--no-color`) share the option's deprecation status (`deprecated` truthy).
2. **Subcommand names** offered by `Group.shell_complete`.
3. **Sibling command names** offered inside a chained group (`chain=True`).
4. **Choice values** offered by `Choice.shell_complete`, where a value is deprecated if it
   is in `deprecated_choices`.

Candidates are first computed exactly as today (prefix match, case-insensitive for
case-insensitive choices, hidden items excluded, already-given options excluded, a chained
sibling that was already used is not offered again, ...). Then: if at least one candidate
is not deprecated, return only the non-deprecated candidates; otherwise return the
candidates unchanged. Order and `help` text are unchanged, hidden items never appear, and
completion of values of a deprecated *option* is unaffected.

## Example

```python
import click

@click.group()
@click.option("--color")
@click.option("--colour", deprecated=True)
def cli(color, colour):
    pass

@cli.command()
@click.option("--size",
              type=click.Choice(["small", "medium", "large", "xl", "xxl"],
                                deprecated_choices=["xl", "xxl"]))
def order(size):
    click.echo(size)

@cli.command(deprecated=True)
def stop():
    pass
```

| typed | suggestions before | suggestions after |
|---|---|---|
| `cli --col<TAB>` | `--color`, `--colour` | `--color` |
| `cli s<TAB>` | `stop` | `stop` (fallback) |
| `cli order --size <TAB>` | all five sizes | `small`, `medium`, `large` |
| `cli order --size x<TAB>` | `xl`, `xxl` | `xl`, `xxl` (fallback) |

```console
$ cli order --size xxl
DeprecationWarning: The choice 'xxl' of option 'size' is deprecated.
xxl
$ cli order --help
...
  --size [small|medium|large]
```

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing behaviour and
  the existing test-suite must keep working.
