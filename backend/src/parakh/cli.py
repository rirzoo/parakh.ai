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
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from parakh.config import get_settings
    from parakh.db import Chunk, get_engine
    from parakh.embed import Embedder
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
        if not (settings.embedding_model_dir / "openvino_model.xml").exists():
            typer.echo(f"{todo} chunks not embedded: export the model first (backend/README.md)")
            return
        embedder = Embedder(settings.embedding_model_dir, settings.embedding_device)
        done = 0
        for n in embed_missing(session, embedder):
            done += n
            typer.echo(f"embedded {done}/{todo} chunks")


@app.command()
def ask(
    question: str,
    mode: str = typer.Option("hybrid", help="Passage search: hybrid or vector."),
) -> None:
    """Answer a question from the filings, citing a source for every claim."""
    from sqlalchemy.orm import Session

    from parakh.answer import ask as answer
    from parakh.answer import make_client, show_value
    from parakh.config import get_settings
    from parakh.db import get_engine
    from parakh.embed import Embedder
    from parakh.figures import PERIOD_LABELS

    settings = get_settings()
    if not settings.gemini_api_key:
        typer.echo("set GEMINI_API_KEY in .env (a key from Google AI Studio)")
        raise typer.Exit(1)
    embedder = Embedder(settings.embedding_model_dir, settings.embedding_device)
    client = make_client(settings.gemini_api_key)
    with Session(get_engine()) as session:
        a = answer(session, embedder, client, question, model=settings.answer_model, mode=mode)

    typer.echo(a.text)
    if a.figures:
        typer.echo("\nFigures:")
        for f in a.figures:
            typer.echo(
                f"  {f.symbol} FY{f.fiscal_year % 100} {f.statement}: {f.label}, "
                f"{PERIOD_LABELS[f.period]}: {show_value(f)}"
            )
    if a.not_found:
        typer.echo("\nNot found in the filings:")
        for item in a.not_found:
            typer.echo(f"  - {item}")
    typer.echo("\nSources:")
    for s in a.sources:
        if s.passage:
            p = s.passage
            typer.echo(
                f"  [{s.id}] {p.symbol} FY{p.fiscal_year % 100} annual report, page "
                f'{p.page}: "{s.quote}"  {p.source_url}#page={p.page}'
            )
        else:
            f = s.figure
            typer.echo(
                f"  [{s.id}] {f.symbol} FY{f.fiscal_year % 100} {f.statement} XBRL "
                f"{f.concept}  {f.source_url}"
            )
    typer.echo(
        f"\n{a.model_version}, {a.prompt_tokens} + {a.output_tokens} tokens, {a.seconds:.1f} s"
    )


@app.callback()
def main() -> None:
    # Forces Typer into multi-command mode so `parakh version` stays a subcommand.
    pass
