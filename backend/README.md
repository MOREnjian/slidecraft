# SlideCraft Backend

FastAPI backend for SlideCraft. The current stage only exposes service metadata
and a health endpoint; generation workflows are intentionally not implemented
yet.

## Local development

Run these commands from this directory after installing `uv`:

```powershell
uv sync
uv run pytest
uv run uvicorn slidecraft_backend.main:app --reload
```

Copy `.env.example` to `.env` only when local model configuration is needed.
Never commit `.env`.
