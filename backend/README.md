# VIZHI backend

FastAPI REST (`/api/v1/*`) + WebSocket (`/ws/v1/vision`) service and AI
orchestrator. See `../docs/ARCHITECTURE.md` and `../AGENTS.md`.

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
```
