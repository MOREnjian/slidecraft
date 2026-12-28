# SlideCraft Backend

FastAPI backend for SlideCraft. It exposes the task-to-download workflow:
create a persisted task, generate an outline in the background, confirm or edit
that outline, plan and validate slides, render an editable PPTX, and download it
through an artifact record. The DeepSeek provider is used by default and
`FakeProvider` supports deterministic offline runs.

## Local development

Run these commands from this directory after installing `uv`:

```powershell
uv sync
uv run pytest
uv run uvicorn slidecraft_backend.main:app --reload
```

Application startup creates the SQLite tables in `slidecraft.db` when needed.
It also marks tasks left in a running state by a previous process as
`INTERRUPTED`.

The database and generated files are local runtime data and are ignored by Git.
`ARTIFACT_STORAGE_DIR` controls the server-owned export directory; clients
never submit file paths.

The Stage 2 outline preview is available at `POST /api/v1/outlines`. It calls
DeepSeek by default and never accepts the API key from the request body. Set
`LLM_PROVIDER=fake` for a deterministic offline outline.

Copy `.env.example` to `.env` only when local model configuration is needed.
Never commit `.env`.

## Task API

All routes are under `/api/v1`:

| Method | Path | Behavior |
| --- | --- | --- |
| `POST` | `/tasks` | Create a task (`202`) and generate its outline in the background |
| `GET` | `/tasks?limit=20&offset=0` | Paginated task summaries |
| `GET` | `/tasks/{task_id}` | Task status, persisted outline, presentation ID and artifact ID |
| `POST` | `/tasks/{task_id}/confirm-outline` | Atomically accept the confirmed outline (`202`) and start planning/rendering |
| `GET` | `/presentations/{id}` | Presentation metadata |
| `GET` | `/presentations/{id}/slides` | Persisted slides ordered by `slide_index` |
| `GET` | `/artifacts/{id}/download` | Download the PPTX recorded for that artifact ID |

Typical status progression is `QUEUED → ANALYZING →
AWAITING_OUTLINE_CONFIRMATION → GENERATING → VALIDATING → EXPORTING →
COMPLETED`. Provider, planning, validation or renderer failures transition the
task to `FAILED` with a user-facing `error_message`. Confirming an outline in
any other state returns `409 TASK_STATE_CONFLICT`; an outline with the wrong
number of slides returns `422 OUTLINE_SLIDE_COUNT_MISMATCH`.

For a deterministic local demonstration, set `LLM_PROVIDER=fake` in `.env`.
Background work runs inside the API process. A process exit can therefore
interrupt active work; startup records those tasks as `INTERRUPTED`, and the
current version does not automatically resume them.
