# PROGRESS

Milestone checklist. A phase is checked only when its automated tests and
lint pass; the exact commands and real results are recorded below. Nothing
here is estimated or simulated.

## Milestones

- [x] **Phase 0 — Environment audit & architecture** (2026-12-08)
- [x] **Phase 1 — Backend core, database & security** (2026-12-08)
- [ ] Phase 2 — Core AI services (backend + on-device contracts)
- [ ] Phase 3 — Smart Audio Priority Engine & scene memory
- [ ] Phase 4 — On-device vision, speech & offline engine
- [ ] Phase 5 — Specialized modules (currency, medicine, transport, people, traffic)
- [ ] Phase 6 — Accessible UI (14 screens) & voice navigation
- [ ] Phase 7 — QA, security, performance & offline verification
- [ ] Phase 8 — App Store & Play Store release packaging

## Phase 1 — Backend core, database & security

### Delivered

- FastAPI app factory `app.main:create_app` with lifespan-managed async
  SQLAlchemy engine and Redis client; typed `VIZHI_*` settings
  (`app/core/config.py`, JWT secret ≥ 32 chars, no defaults for secrets).
- PostgreSQL models (`app/models/entities.py`): `devices`, `refresh_tokens`,
  `user_preferences`, `sessions`, `alert_history`, `emergency_contacts`;
  check constraints, partial unique index (one primary contact per device),
  `ON DELETE CASCADE` from `devices`. Alembic migration `0001_initial_schema`.
- Auth: anonymous device registration (install ID stored only as SHA-256),
  15-min HS256 access JWT (`typ`, `iss`, `tv` claims), single-use rotating
  refresh tokens stored hashed; reuse of a rotated token revokes the whole
  device family; `token_version` bump invalidates outstanding access tokens.
- Redis sliding-window rate limiting: per IP on `/auth/*`, per device on
  authenticated routes; `429` + `Retry-After`.
- Structured JSON logging (one line per request: request id, method, path,
  status, latency; never bodies, tokens or query strings), `X-Request-ID`
  propagation, RFC 9457 `application/problem+json` errors incl. 404/422/500.
- REST: `/health`, `/ready`, `/auth/{device,refresh,revoke}`,
  `/preferences`, `/emergency-contacts[/{id}]`, `/sessions[/{id}]`,
  `/alerts` (GET/DELETE), `/alerts:batch` (requires `history_sync_enabled`),
  `DELETE /me` (erases the device and all linked rows). Turning
  `history_sync_enabled` off deletes the server copy of alert history.
- Hardening: request bodies capped (`VIZHI_MAX_REQUEST_BODY_BYTES`, 1 MiB)
  before auth; per-device row lock serializes token rotation/revocation and
  contact writes; SQL bound parameters hidden from logs; compose binds
  Postgres/Redis to 127.0.0.1.
- `backend/Dockerfile` (multi-stage, uv, non-root), root
  `docker-compose.yml` (postgres, redis, one-shot `migrate`, api),
  `backend/.env.example`.
- CI: backend job now runs pytest against PostgreSQL 17 + Redis 7 service
  containers; new `backend-image` job builds the image and smoke-tests the
  compose stack (`/api/v1/ready`).

### Verification (run on the dev VM, 2026-12-08)

Postgres 17 and Redis 7 ran as local containers (`mirror.gcr.io` images,
Docker Hub was rate-limited).

| Command | Result |
|---|---|
| `python3 scripts/check_repo.py` | `check_repo: OK (10 required paths, 3 manifests scanned)` |
| `python3 -m unittest discover -s scripts` | `Ran 4 tests … OK` |
| `backend$ uv run ruff check .` | `All checks passed!` |
| `backend$ uv run ruff format --check .` | `51 files already formatted` |
| `backend$ uv run mypy` | `Success: no issues found in 48 source files` |
| `backend$ uv run pytest` | `48 passed` (real Postgres + Redis: auth/rotation/reuse/revoke, rate limits, 413 body limit, concurrent contact creates, preferences, contacts, sessions, alerts, `DELETE /me` cascade, `alembic check`, downgrade/upgrade round trip, JWT + logging units) |
| `docker compose up --build -d --wait api` | migrate exited 0, api healthy; `GET /api/v1/ready` → `{"status":"ready","checks":{"database":"ok","redis":"ok"}}`; `POST /api/v1/auth/device` → 200; container runs as `vizhi`; logs are JSON lines |

### Deferred (by design, not stubbed)

- `GET /api/v1/models/manifest` → Phase 4 (On-Demand Model Manager).
- CI-only `MockVlmAdapter` compose service → Phase 2, together with the VLM client it fakes.
- WebSocket `/ws/v1/vision` → Phase 2.

## Phase 0 — Environment audit & architecture

### Delivered

- Environment audit: `docs/ENVIRONMENT_LIMITATIONS.md` (no macOS/Xcode, no
  GPU, no physical device; registry rate-limit workaround).
- Toolchains installed on the VM: Python 3.12.16 (uv), Flutter 3.50.2 /
  Dart 3.14.2, Android SDK (platforms 35/36, build-tools 28.0.3/35/36,
  NDK 28.2 auto-installed by Gradle).
- `AGENTS.md`, `docs/ARCHITECTURE.md`, `PROGRESS.md`.
- Monorepo skeleton:
  - `mobile/` — `flutter create` project (`ai.vizhi.vizhi`), Android
    `minSdk = 26`, iOS deployment target 16.0, `flutter_riverpod`, strict
    analyzer, Clean Architecture folders, WCAG AAA high-contrast dark theme
    + contrast utilities, `BootstrapScreen` that tells the user no
    assistive features exist yet (replaced by the real Splash in Phase 6).
  - `backend/` — Python 3.12 package with `app/{api/v1,ws,ai,db,models,schemas,services,core}`,
    ruff / mypy-strict / pytest config, `uv.lock`.
  - `ai_training/`, `infra/` — README placeholders describing their phase.
- `scripts/check_repo.py` — required-path check + AGPL/copyleft dependency
  denylist (e.g. `ultralytics`).
- `.github/workflows/ci.yml` — repo check, backend (ruff, format, mypy,
  pytest), mobile (format, analyze, test).

### Verification (run on the dev VM, 2026-12-08)

| Command | Result |
|---|---|
| `python3 scripts/check_repo.py` | `check_repo: OK (10 required paths, 3 manifests scanned)` |
| `python3 -m unittest discover -s scripts` | `Ran 4 tests … OK` (denylist: PEP 508 extras/markers/`!=`, comments ignored) |
| `backend$ uv run ruff check .` | `All checks passed!` |
| `backend$ uv run ruff format --check .` | `13 files already formatted` |
| `backend$ uv run mypy` | `Success: no issues found in 12 source files` |
| `backend$ uv run pytest` | `1 passed` |
| `mobile$ dart format --output=none --set-exit-if-changed lib test` | no changes |
| `mobile$ flutter analyze` | `No issues found!` |
| `mobile$ flutter test` | `All tests passed!` (12 tests: contrast math, AAA theme pairs, 56dp targets, bootstrap semantics + text-contrast guideline, no clipping at 200% text on a 568×320 landscape screen) |
| `mobile$ flutter build apk --debug` | `✓ Built build/app/outputs/flutter-apk/app-debug.apk` (160 MB debug, `sdkVersion 26`, `targetSdkVersion 36` per `aapt dump badging`) |

### Not verified in Phase 0

- iOS build (no macOS/Xcode on this VM).
- App run on emulator/device (no runtime features exist yet).
- Model weights licenses marked "Verify" in `docs/ARCHITECTURE.md` §11.
