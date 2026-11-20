from importlib.metadata import version as pkg_version

import typer

app = typer.Typer(
    help="parakh: cited answers over Indian listed-company filings.", no_args_is_help=True
)


@app.command()
def version() -> None:
    """Print the installed parakh version."""
    typer.echo(pkg_version("parakh"))


@app.callback()
def main() -> None:
    # Forces Typer into multi-command mode so `parakh version` stays a subcommand.
    pass
