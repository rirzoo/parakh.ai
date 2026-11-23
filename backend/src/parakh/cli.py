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


@app.command()
def ingest() -> None:
    """Load the files in data/manifest.csv into Postgres, then embed passages that have no
    embedding yet. Safe to re-run: files already loaded are skipped, and embedding resumes."""
    from google.genai.errors import APIError
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from parakh import embed
    from parakh.config import get_settings
    from parakh.db import Chunk, get_engine
    from parakh.ingest import embed_missing
    from parakh.ingest import ingest as load

    settings = get_settings()
    with Session(get_engine()) as session:
        count = 0
        for line in load(session, settings.data_dir):
            typer.echo(line)
            count += 1
        if count == 0:
            typer.echo("nothing new to load")

        todo = session.scalar(select(func.count()).where(Chunk.embedding.is_(None)))
        if todo == 0:
            return
        if not settings.gemini_api_key:
            typer.echo(f"{todo} chunks not embedded: set GEMINI_API_KEY in .env")
            return
        gemini = embed.client(settings.gemini_api_key)
        done = 0
        try:
            for n in embed_missing(session, lambda texts: embed.embed_documents(gemini, texts)):
                done += n
                if done % 1000 < n or done == todo:
                    typer.echo(f"embedded {done}/{todo} chunks")
        except APIError as e:
            typer.echo(f"stopped after {done}/{todo} chunks: {e.code} {e.message}")
            typer.echo("run `parakh ingest` again later to carry on")
            raise typer.Exit(1) from e


@app.callback()
def main() -> None:
    # Forces Typer into multi-command mode so `parakh version` stays a subcommand.
    pass
