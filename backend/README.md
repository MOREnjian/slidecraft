# SlideCraft Backend

FastAPI backend for SlideCraft. The current backend exposes service metadata
and a health endpoint, and contains the domain models, task state machine,
SQLite schema, and task persistence service. Generation workflows and task HTTP
endpoints beyond outline preview are intentionally not implemented yet.

## Local development

Run these commands from this directory after installing `uv`:

```powershell
uv sync
uv run pytest
uv run uvicorn slidecraft_backend.main:app --reload
```

Application startup creates the SQLite tables in `slidecraft.db` when needed.
The database file is local runtime data and is ignored by Git.

The Stage 2 outline preview is available at `POST /api/v1/outlines`. It calls
DeepSeek by default and never accepts the API key from the request body. Set
`LLM_PROVIDER=fake` for a deterministic offline outline.

Copy `.env.example` to `.env` only when local model configuration is needed.
Never commit `.env`.
