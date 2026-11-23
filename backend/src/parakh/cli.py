from importlib.metadata import version as pkg_version

import typer

app = typer.Typer(
    help="parakh: cited answers over Indian listed-company filings.", no_args_is_help=True
)


@app.command()
def version() -> None:
    """Print the installed parakh version."""
    typer.echo(pkg_version("parakh"))


@app.command()
def inbox(
    symbol: str | None = typer.Option(
        None, help="NSE symbol of the company in the inbox, e.g. BAJAJ-AUTO. Names every file."
    ),
) -> None:
    """Sort downloaded filings in data/inbox into data/raw and record them in the manifest."""
    from parakh.config import get_settings
    from parakh.inbox import sort_inbox

    added, skipped = sort_inbox(get_settings().data_dir, symbol)
    for r in added:
        typer.echo(f"added    {r['path']}")
    for f in skipped:
        typer.echo(f"skipped  {f.name} (not recognised, or its slot is already taken)")


@app.callback()
def main() -> None:
    # Forces Typer into multi-command mode so `parakh version` stays a subcommand.
    pass
