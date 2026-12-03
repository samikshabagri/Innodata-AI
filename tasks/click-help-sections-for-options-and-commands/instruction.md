# Custom help sections for options and subcommands, with explicit section order

## Motivation

Commands with many options produce one long `Options:` list, and groups with many
subcommands produce one long `Commands:` list. Users scan help for "the connection
options" or "the maintenance commands", and several third-party packages exist only to
split these lists into sections. click already renders help in sections, so letting
options and subcommands name the section they belong to — and letting the author decide
the order of those sections — is a natural extension.

## Public API

1. `click.Option` (and `@click.option`) gets a keyword argument
   `help_group: str | None = None`, stored as the attribute `help_group`.
2. `click.Command` (and therefore `Group`, `@click.command`, `@group.command`, ...) gets
   two keyword arguments:
   - `help_group: str | None = None` — stored as the attribute `help_group`; the name of
     the section this command is listed under **in its parent group's help**;
   - `help_sections_order: Sequence[str] | None = None` — stored as the attribute
     `help_sections_order`, always a `tuple` (`()` when not given).

Parsing, invocation, `to_info_dict()` output and `get_help_record` are unchanged.
Commands and groups that use none of these arguments render byte-for-byte the same help
as before.

## Option sections (`Command.format_options`)

1. Options **without** a `help_group` stay in the existing `Options:` section, exactly as
   today (this includes the automatic `--help` option). If no ungrouped option has a help
   record, `Options:` is not written.
2. Options **with** a `help_group` are not listed in `Options:`. Each distinct group name
   gets its own section after `Options:`, with the group name as the heading (the normal
   click heading: the name verbatim followed by a colon). Within a section, options keep
   their parameter order.
3. Options without a help record (e.g. `hidden=True`) are not shown, and a group whose
   options are all hidden produces no section.
4. Arguments are unaffected (`Positional arguments:` works as before).

## Command sections (`Group.format_commands`)

1. Visible subcommands (not `hidden`) **without** a `help_group` stay in the existing
   `Commands:` section; if there are none, `Commands:` is not written.
2. Subcommands **with** a `help_group` are listed in a section named after their group,
   written after `Commands:`. Within a section, subcommands keep the order of
   `list_commands` (alphabetical for a normal `Group`).
3. Hidden subcommands are not shown and do not create sections.
4. Short help is truncated per section: for each section, the limit passed to
   `get_short_help_str` is `formatter.width - 6 - <length of the longest subcommand name
   in that section>` (today's rule, applied per section). Each section's columns are laid
   out on their own.
5. Command sections always come after all option sections. Option sections and command
   sections are separate even if they share a name (two sections with the same heading are
   then written).

## Section order (`help_sections_order`)

The order of the **named** sections is decided by the command whose help is being
rendered:

- names listed in its `help_sections_order` come first, in that order;
- the remaining named sections follow in order of first use (first option in parameter
  order, or first subcommand in `list_commands` order);
- names in `help_sections_order` that are not used are ignored.

This rule is applied separately to the option sections and to the command sections. The
built-in `Options:` and `Commands:` sections are not named sections: they always stay
first among their kind. A command's own `help_sections_order` does not affect any other
command's help.

## Example

```python
import click

@click.group(help_sections_order=["Maintenance", "Output"])
@click.option("--color/--no-color", help_group="Output", help="Colorize output.")
@click.option("--profile", help_group="Config", help="Config profile.")
@click.option("--retries", type=int, help_group="Maintenance", help="Retry count.")
def cli(color, profile, retries):
    pass

@cli.command()
def run():
    """Run the thing."""

@cli.command(help_group="Maintenance")
def vacuum():
    """Reclaim space."""

@cli.command(help_group="Inspection")
def stats():
    """Show statistics."""
```

```console
$ cli --help
Usage: cli [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Maintenance:
  --retries INTEGER  Retry count.

Output:
  --color / --no-color  Colorize output.

Config:
  --profile TEXT  Config profile.

Commands:
  run  Run the thing.

Maintenance:
  vacuum  Reclaim space.

Inspection:
  stats  Show statistics.
```

## Notes

- Make the change in `src/click/` (only changes there are graded). Existing behaviour and
  the existing test-suite must keep working.
