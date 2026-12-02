# Group options under custom headings in `--help` output

## Motivation

Commands with many options produce a single, long `Options:` list in `--help`.
Users scan for "the network options" or "the output options", and several
third-party packages exist only to split that list into sections. click already
renders help in sections (`Usage`, `Positional arguments`, `Options`, `Commands`),
so letting an option name the section it belongs to is a small, natural extension.

## Proposed behaviour

### Public API

`click.Option` (and therefore `@click.option(...)`) gets a new keyword argument:

```python
help_group: str | None = None
```

The value is stored on the option as the attribute `help_group`
(`None` when not given). Nothing else about the option changes: parsing,
defaults, prompts, `to_info_dict()` output and the option's own help record
(`get_help_record`) are unchanged.

### Help rendering

`Command.format_options` (used for commands and groups) renders options like this:

1. Options **without** a `help_group` are listed in the existing `Options:`
   section, exactly as today. This includes click's automatic `--help` option.
   If no ungrouped option has a help record, the `Options:` section is not written.
2. Options **with** a `help_group` are not listed in `Options:`. Instead, every
   distinct group name gets its own section, written **after** the `Options:`
   section. The section heading is the group name followed by a colon (the normal
   click section heading format, e.g. `Connection:`), and the group name is used
   verbatim (it is not translated or re-cased).
3. Group sections appear in the order in which each group name is **first used**
   by the command's parameters (in `get_params` order). Within a section, options
   keep their parameter order.
4. Options that have no help record (for example `hidden=True` options) are not
   shown anywhere, as today; a group whose options are all hidden produces no
   section.
5. Arguments are not affected (`Positional arguments` works as before).
6. For a `Group`, the `Commands:` section still comes after all option sections.
7. Each section is laid out on its own, like any separate help section (column
   widths are computed per section).

Options of different commands never share sections: grouping is per command.

## Example

```python
import click

@click.command()
@click.option("--host", help_group="Connection", help="Server host.")
@click.option("--verbose", is_flag=True, help="Be loud.")
@click.option("--port", type=int, help_group="Connection", help="Server port.")
@click.option("--color/--no-color", help_group="Output", help="Colorize output.")
def run(host, verbose, port, color):
    """Run things."""
```

```console
$ run --help
Usage: run [OPTIONS]

  Run things.

Options:
  --verbose  Be loud.
  --help     Show this message and exit.

Connection:
  --host TEXT     Server host.
  --port INTEGER  Server port.

Output:
  --color / --no-color  Colorize output.
```

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing
  behaviour and the existing test-suite must keep working: commands that do not
  use `help_group` must render byte-for-byte the same help as before.
