# parakh backend

The Python package behind parakh.ai: ingestion, retrieval, agents, and the API. [uv](https://docs.astral.sh/uv/) manages it.

## Setup

```
cd backend
uv sync
```

`uv sync` creates `.venv` with Python 3.12 and installs the exact versions in `uv.lock`, plus `parakh` itself in editable mode.

## Commands

```
uv run parakh --help     # list commands
uv run parakh version    # print the installed version
uv run pytest            # tests
uv run ruff check        # lint
uv run ruff format       # format
```

`docs/ARCHITECTURE.md` explains the packaging under "Packaging & runtime".
