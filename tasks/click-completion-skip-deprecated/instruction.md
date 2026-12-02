# Stop suggesting deprecated options and commands in shell completion

## Motivation

click lets authors mark options (`@click.option(..., deprecated=True)`) and commands
(`@cli.command(deprecated=True)`) as deprecated, and prints a warning when they are
used. Shell completion, however, keeps advertising them next to their replacements,
so pressing <kbd>Tab</kbd> steers users straight toward names that are going away.

At the same time, completion should not break for people who still type an old name
on purpose. This request makes deprecated items a **fallback**: they are suggested
only when nothing that is not deprecated matches what the user typed.

## Proposed behaviour

No new public names are added. The change is in which `CompletionItem` objects
`Command.shell_complete` and `Group.shell_complete` return (and therefore in what
`click.shell_completion.ShellComplete.get_completions` returns for every shell).

### Definitions

- An option is deprecated when its `deprecated` attribute is truthy (`True` or a
  message string). The same holds for a command.
- Candidates are computed exactly as today first: names that start with the
  incomplete value, hidden options/commands excluded, already-given non-`multiple`
  options excluded, and so on.

### The fallback rule

Apply this rule **separately** to each of the following candidate lists:

1. **Option names** offered by `Command.shell_complete` when the incomplete value
   starts with a non-alphanumeric character (e.g. `-` or `--`). All names of an
   option (including secondary names such as `--no-color` of a `--color/--no-color`
   flag) share that option's deprecation status.
2. **Subcommand names** offered by `Group.shell_complete`.
3. **Sibling command names** offered inside a chained group (`chain=True`).

For each list:

- if at least one candidate is **not** deprecated, return only the candidates that
  are not deprecated;
- otherwise (every matching candidate is deprecated, or there are none), return the
  candidates unchanged.

The relative order of the returned candidates is the same as today, and their `help`
text is unchanged. The rule never removes a candidate that is not deprecated, never
makes hidden items appear, and does not affect anything else: completion of option
**values** (for example the choices of a deprecated `--level` option) works as
before, and using deprecated options/commands on the command line is unchanged.

## Example

```python
import click

@click.group()
@click.option("--color")
@click.option("--colour", deprecated=True)
def cli(color, colour):
    pass

@cli.command()
def start():
    """Start the service."""

@cli.command(deprecated=True)
def stop():
    """Stop the service."""
```

| typed            | suggestions before    | suggestions after |
|------------------|-----------------------|-------------------|
| `cli <TAB>`      | `start`, `stop`       | `start`           |
| `cli st<TAB>`    | `start`, `stop`       | `start`           |
| `cli sto<TAB>`   | `stop`                | `stop` (fallback: only deprecated matches) |
| `cli --col<TAB>` | `--color`, `--colour` | `--color`         |
| `cli --colou<TAB>` | `--colour`          | `--colour`        |

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing
  behaviour and the existing test-suite must keep working; CLIs without deprecated
  options or commands complete exactly as before.
