# VIZHI backend

FastAPI REST (`/api/v1/*`) + WebSocket (`/ws/v1/vision`) service and AI
orchestrator. See `../docs/ARCHITECTURE.md` and `../AGENTS.md`.

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
```

Tests need PostgreSQL and Redis (they fail, not skip, when unreachable):

```bash
docker compose up -d postgres redis          # from the repo root
docker compose exec postgres createdb -U vizhi vizhi_test
uv run pytest
```

Override with `VIZHI_TEST_DATABASE_URL` / `VIZHI_TEST_REDIS_URL`.
Full stack: `VIZHI_JWT_SECRET=<32+ chars> docker compose up --build`.
