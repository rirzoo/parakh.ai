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
    mode: str = typer.Option("hybrid", help="Passage search: hybrid or vector (rag only)."),
    engine: str = typer.Option(
        "rag",
        help="rag: one Gemini call over fixed retrieval. agent: an ADK agent with tools. "
        "multi: planner, parallel retrievers and answerer (ADK workflow).",
    ),
) -> None:
    """Answer a question from the filings, citing a source for every claim."""
    from sqlalchemy.orm import Session

    from parakh import tracing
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
    tracing.setup()
    if engine in ("agent", "multi"):
        from parakh import agent, multi_agent

        a = (agent if engine == "agent" else multi_agent).ask(question, settings.answer_model)
    else:
        # Questions are embedded one at a time, which gains nothing from the iGPU, and the GPU
        # plugin sometimes fails mid-run (CL_OUT_OF_RESOURCES). CPU vectors match (cosine 0.9999).
        embedder = Embedder(settings.embedding_model_dir, "CPU")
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
    price = tracing.cost(a.model_version, a.prompt_tokens, a.output_tokens)
    typer.echo(
        f"\n{a.model_version}, {a.prompt_tokens} + {a.output_tokens} tokens, {a.seconds:.1f} s"
        + (f", ${price:.4f}" if price is not None else "")
        + f", trace {a.trace_id}"
    )


@app.command(name="eval")
def eval_(
    subset: str = typer.Option("all", help="all, or a tag such as smoke"),
    mode: str = typer.Option("hybrid", help="Passage search: hybrid or vector."),
    engine: str = typer.Option(
        "rag", help="rag (one Gemini call), agent (ADK agent) or multi (ADK workflow)."
    ),
    retrieval_only: bool = typer.Option(
        False, "--retrieval-only", help="Score passage retrieval only; no Gemini calls."
    ),
    wait_for_quota: bool = typer.Option(
        False, "--wait-for-quota", help="At the daily Gemini limit, sleep until it resets."
    ),
) -> None:
    """Run the eval set (backend/evals/v0.jsonl) and print a row for docs/EVALS.md."""
    import datetime
    import json
    import subprocess
    import time

    from google.genai.errors import APIError
    from sqlalchemy.orm import Session

    from parakh import agent, evals, multi_agent, tracing
    from parakh.agent import NoAnswer
    from parakh.answer import ask as answer
    from parakh.answer import make_client
    from parakh.config import get_settings
    from parakh.db import get_engine
    from parakh.embed import Embedder
    from parakh.question import parse
    from parakh.retrieval import embed_question, search_passages

    settings = get_settings()
    if not retrieval_only and not settings.gemini_api_key:
        typer.echo("set GEMINI_API_KEY in .env, or pass --retrieval-only")
        raise typer.Exit(1)
    cases = evals.load(subset=subset)
    tracing.setup()
    # Questions are embedded one at a time, which gains nothing from the iGPU, and the GPU
    # plugin sometimes fails mid-run (CL_OUT_OF_RESOURCES). CPU vectors match (cosine 0.9999).
    embedder = Embedder(settings.embedding_model_dir, "CPU")
    client = None if retrieval_only else make_client(settings.gemini_api_key)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    log = settings.data_dir / "evals" / f"{stamp}-{subset}-{engine}-{mode}.jsonl"
    log.parent.mkdir(exist_ok=True)

    results = []
    with Session(get_engine()) as session, log.open("w") as out:
        for case in cases:
            r = evals.Result(case)
            q = case["question"]
            if retrieval_only:
                if case["kind"] == "passage":
                    scope = parse(q)
                    found = search_passages(
                        session,
                        embed_question(embedder, q),
                        q,
                        symbols=scope.symbols or None,
                        years=scope.years or None,
                        mode=mode,
                    )
                    r.hit = evals.gold_pages(session, [p.chunk_id for p in found], case["gold"])
            else:
                # The client already retries 429/5xx for about 2.5 minutes. When Gemini stays
                # overloaded longer, pause and try the question again, then record it as an
                # error (scored as a failure) rather than lose the whole run.
                attempt, a = 0, None
                while attempt < 3:
                    try:
                        if engine in ("agent", "multi"):
                            run = (agent if engine == "agent" else multi_agent).ask
                            a = run(q, settings.answer_model)
                        else:
                            a = answer(
                                session, embedder, client, q, model=settings.answer_model, mode=mode
                            )
                        break
                    except NoAnswer as e:
                        typer.echo(f"{case['id']}  {e}")
                        break
                    except APIError as e:
                        if e.code == 429 and "PerDay" in str(e):  # waiting won't help today
                            if not wait_for_quota:
                                typer.echo(f"{case['id']}  daily Gemini quota used up; stopping")
                                raise typer.Exit(2) from e
                            wait = evals.seconds_to_quota_reset()
                            typer.echo(
                                f"{case['id']}  daily quota used up; waiting {wait / 3600:.1f} h"
                            )
                            time.sleep(wait)
                            continue  # the wait doesn't use up an attempt
                        attempt += 1
                        typer.echo(f"{case['id']}  Gemini error {e.code}, attempt {attempt}")
                        time.sleep(120)
                if a is None:
                    r.correct, r.error = False, True
                    out.write(json.dumps({"id": case["id"], "error": True}) + "\n")
                    results.append(r)
                    typer.echo(f"{case['id']}  ERROR (counted as a failure)")
                    continue
                r.answer, r.correct = a, evals.correct(session, case, a)
                r.citations = evals.citation_checks(a)
                if case["kind"] == "passage":
                    r.hit = evals.gold_pages(session, a.retrieved, case["gold"])
                out.write(
                    json.dumps(
                        {
                            "id": case["id"],
                            "correct": r.correct,
                            "hit": r.hit,
                            "citations": r.citations,
                            "text": a.text,
                            "not_found": a.not_found,
                            "sources": [s.id for s in a.sources],
                            "bad_ids": a.bad_ids,
                            "uncited": a.uncited,
                            "quotes": {s.id: s.quote for s in a.sources if s.quote},
                            "calls": a.calls,
                            "tokens": a.prompt_tokens + a.output_tokens,
                            "seconds": round(a.seconds, 1),
                            "model": a.model_version,
                            "trace_id": a.trace_id,
                        }
                    )
                    + "\n"
                )
            results.append(r)
            mark = {True: "pass", False: "FAIL", None: "-"}
            typer.echo(f"{case['id']}  answer {mark[r.correct]}  retrieval {mark[r.hit]}")

    scores = evals.summary(results)
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    cols = [
        "n",
        "numeric",
        "passage",
        "citation support",
        "refusal",
        "false refusal",
        "retrieval hit@10",
        "p50 s",
        "p95 s",
        "tokens/q",
        "model",
    ]
    typer.echo("\n| date | commit | subset | engine | search | " + " | ".join(cols) + " |")
    typer.echo(
        f"| {datetime.date.today()} | `{commit}` | {subset} | {engine} | {mode} | "
        + " | ".join(scores.get(c, "-") for c in cols)
        + " |"
    )
    if not retrieval_only:
        typer.echo(f"\nper-question log: {log}")


@app.command(name="trace")
def trace_(
    trace_id: str = typer.Argument("", help="A trace id (or its start) from `parakh ask`."),
    n: int = typer.Option(10, "-n", help="How many recent questions to list."),
) -> None:
    """List recent questions, or show every step of one answer with its time, tokens and cost."""
    from sqlalchemy.orm import Session

    from parakh import tracing
    from parakh.db import get_engine

    with Session(get_engine()) as session:
        if not trace_id:
            for s in tracing.recent(session, n):
                a = s.attributes
                tokens = a.get("parakh.prompt_tokens", 0) + a.get("parakh.output_tokens", 0)
                price = f"${a['parakh.cost_usd']:.4f}" if "parakh.cost_usd" in a else "-"
                typer.echo(
                    f"{s.start_time.astimezone():%Y-%m-%d %H:%M}  {a['parakh.engine']:<5} "
                    f"{s.duration_ms / 1000:5.1f} s {tokens:6} tok {price:>8}  {s.trace_id}  "
                    + ("ERROR " if s.status == "ERROR" else "")
                    + a["parakh.question"]
                )
            return
        steps = tracing.tree(session, trace_id)
        if not steps:
            typer.echo(f"no trace starting with {trace_id}")
            raise typer.Exit(1)
        if len({s.trace_id for _, s in steps}) > 1:
            typer.echo(f"{trace_id} starts more than one trace id: give more of it")
            raise typer.Exit(1)
        typer.echo(f"trace {steps[0][1].trace_id}: {steps[0][1].attributes.get('parakh.question')}")
        for depth, s in steps:
            a, notes = s.attributes, []
            if "gen_ai.usage.input_tokens" in a:
                # A blocked or cut-short reply has a prompt count but may have no output count.
                tin = int(a["gen_ai.usage.input_tokens"])
                tout = int(a.get("gen_ai.usage.output_tokens", 0))
                price = tracing.cost(a.get("gen_ai.request.model", ""), tin, tout)
                notes.append(
                    f"{tin} + {tout} tokens" + (f", ${price:.4f}" if price is not None else "")
                )
            if s.status == "ERROR":
                notes.append("ERROR")
            typer.echo(
                f"{'  ' * depth}{s.name}  {s.duration_ms:.0f} ms"
                + (f"  ({'; '.join(notes)})" if notes else "")
            )


@app.command()
def stats(
    engine: str = typer.Option("", help="Only this engine: rag, agent or multi."),
    last: int = typer.Option(100, help="How many of each engine's latest questions to count."),
) -> None:
    """Latency (p50/p95), tokens/s and cost per request, from the stored traces."""
    from sqlalchemy.orm import Session

    from parakh import tracing
    from parakh.db import get_engine

    rows = {}
    with Session(get_engine()) as session:
        for e in [engine] if engine else ["rag", "agent", "multi"]:
            asks = tracing.recent(session, last, e)
            if asks:
                answered = [s.trace_id for s in asks if s.status != "ERROR"]
                rows[e] = tracing.stats(asks, tracing.model_ms(session, answered))
    if not rows:
        typer.echo("no traces yet: `parakh ask` and `parakh eval` record them")
        raise typer.Exit(1)
    cols = list(max(rows.values(), key=len))
    typer.echo("| engine | " + " | ".join(cols) + " |")
    typer.echo("|---" * (len(cols) + 1) + "|")
    for e, row in rows.items():
        typer.echo(f"| {e} | " + " | ".join(row.get(c, "-") for c in cols) + " |")


users = typer.Typer(help="API users: who may sign in, which companies they see, their budget.")
app.add_typer(users, name="user")


@users.command("add")
def user_add(
    email: str,
    symbols: str = typer.Option(
        "", help="Companies they may ask about, e.g. TCS,INFY. Empty: all."
    ),
    daily_tokens: int = typer.Option(50_000, help="Model tokens they may use a day (UTC)."),
    password: str = typer.Option(..., prompt=True, hide_input=True, confirmation_prompt=True),
) -> None:
    """Add an API user, or replace the one with this email."""
    from sqlalchemy import delete
    from sqlalchemy.orm import Session

    from parakh.auth import hash_password
    from parakh.db import User, get_engine

    allowed = [s.strip().upper() for s in symbols.split(",") if s.strip()] or None
    with Session(get_engine()) as session, session.begin():
        session.execute(delete(User).where(User.email == email))
        session.add(
            User(
                email=email,
                password_hash=hash_password(password),
                symbols=allowed,
                daily_tokens=daily_tokens,
            )
        )
    who = ", ".join(allowed) if allowed else "every company"
    typer.echo(f"{email}: {who}, {daily_tokens} tokens a day")


@app.callback()
def main() -> None:
    # Forces Typer into multi-command mode so `parakh version` stays a subcommand.
    pass
