# AGENTS.md — VIZHI engineering rules

Rules for every human and AI contributor. VIZHI is used by blind and visually
impaired people while moving through the world; correctness and honesty about
uncertainty outrank features.

## 1. Operating protocol

1. **Never fabricate** test results, model outputs, detections, latencies or
   builds. If something was not run, say so in `PROGRESS.md`.
2. **No stubs in production code.** No placeholder implementations, fake or
   hardcoded detections, or `TODO: implement` code paths under `mobile/lib/`
   or `backend/app/`. A feature that is not built is absent (or explicitly
   reported as unavailable to the user), never simulated.
3. **Mocks/fakes only in test suites**, named `Fake*`/`Mock*` and kept under
   `mobile/test/`, `backend/tests/`, or a CI-only adapter explicitly labelled
   as such (e.g. `MockVlmAdapter` enabled only when `VIZHI_ENV=ci`).
4. **Phase-gated delivery.** A phase is complete only when its tests and lint
   pass and the commands + results are recorded in `PROGRESS.md`.
5. **Zero hardcoded secrets.** Configuration comes from environment variables
   (`.env`, never committed; `.env.example` documents keys).

## 2. Repository layout

| Path | Stack | Notes |
|---|---|---|
| `mobile/` | Flutter (Dart 3, null-safe), Riverpod | Clean Architecture: `lib/core/`, `lib/features/<feature>/{data,domain,presentation}/`, `lib/services/` |
| `backend/` | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic | `app/api/v1`, `app/ws`, `app/ai`, `app/db`, `app/models`, `app/schemas`, `app/services`, `app/core` |
| `ai_training/` | Python | Export/quantize/evaluate models; never commit weights |
| `infra/` | Docker Compose | Local + CI stack |
| `docs/` | Markdown | Architecture, limitations, store guides |

## 3. Test & lint commands (must pass before any commit)

```bash
# Repo invariants (required files, license denylist)
python3 scripts/check_repo.py
python3 -m unittest discover -s scripts

# Backend
cd backend
uv sync --python 3.12
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest

# Mobile
cd mobile
flutter pub get
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test
```

## 4. Coding standards

- **Dart**: `flutter_lints` + strict analyzer modes (`analysis_options.yaml`);
  `dart format`; immutable state classes; Riverpod providers own state, widgets
  stay declarative; no `print` (use the structured logger).
- **Python**: `ruff` (lint + format), `mypy --strict`, full type hints,
  Pydantic v2 models for every request/response/WS message, async I/O only in
  request paths, structured JSON logging (no raw image bytes or PII in logs).
- Small, focused modules; prefer pure functions for safety-critical logic
  (priority engine, guardrails, parsers) so they are exhaustively unit-testable.
- Every safety invariant in §6 has at least one dedicated test, including
  adversarial cases.

## 5. Accessibility rules (blind-first)

- Every interactive widget has a `Semantics` label (English + Tamil strings
  from localisation files, never hardcoded in widgets).
- Minimum touch target **56 × 56 dp** (`A11y.minTouchTarget`).
- High-contrast dark theme; every text colour pair **≥ 7:1** (WCAG AAA),
  enforced by `mobile/test/core/theme_test.dart`.
- Respect system text scaling up to 200 % without clipping.
- All state changes that matter are announced (live regions / TTS), not only
  shown visually.
- Hardware volume / Bluetooth media buttons: Ask AI, Read Text, Stop Speaking.
- Never rely on colour, position, or animation alone to convey information.
- Widget tests use `meetsGuideline(textContrastGuideline)`,
  `androidTapTargetGuideline`, `iOSTapTargetGuideline`, `labeledTapTargetGuideline`.

## 6. Safety invariants (non-negotiable)

1. **Audio priority P0–P4.** P0 (fast-approaching vehicle, collision course,
   drop-off/stairs) interrupts any speech immediately with haptic burst and
   spatial cue. P1 nearby hazards/approaching people. P2 navigation landmarks.
   P3 user-requested OCR/currency/medicine/Ask AI. P4 general scene
   description (throttled, duplicate-suppressed). Lower priority never
   preempts higher.
2. **P0/P1 never depend on the network.** Hazard alerts run fully on-device.
3. **Road/navigation**: never say a path or crossing is "safe" / "clear to
   cross"; never position VIZHI as a replacement for cane, guide dog, or O&M.
4. **Depth honesty**: never state exact distances when depth confidence is
   low; use qualitative, uncertainty-aware phrasing.
5. **Medicine**: read visible packaging text only (brand, expiry,
   manufacturer). No dosage, prescription, interaction, or medical advice.
   Unclear text → advise consulting a pharmacist or doctor.
6. **Currency (₹10/20/50/100/200/500)**: quality gate (blur, lighting) first;
   never announce a low-confidence denomination as confirmed; always append a
   short verification reminder.
7. **Public transport**: uncertainty phrasing ("appears to display route …")
   and a reminder to confirm with the driver.
8. **People awareness**: proximity and direction only. No facial recognition,
   identity, age, gender, ethnicity, emotion, or other sensitive attributes.
9. **Privacy**: explicit camera/mic consent; persistent indicator while the
   camera is live; no permanent raw video/image storage (frames are processed
   in memory, cloud requests are not persisted); one-tap history deletion.

All model/VLM output passes through the guardrail filter
(`backend/app/ai/guardrails` and its on-device mirror) before reaching TTS.

## 7. License discipline

- Default to Apache-2.0 / MIT / BSD (and similarly permissive) dependencies.
- **No AGPL/GPL** code in the app or default backend. Anything copyleft must
  be isolated behind an optional, self-hosted backend flag and documented.
  `scripts/check_repo.py` enforces a denylist (e.g. `ultralytics`).
- Model **weights** have their own licenses; record each in
  `docs/ARCHITECTURE.md` §11 before bundling or downloading in-app.

## 8. Git & PR conventions

- Branch per phase; PR title `Phase N — <summary>`.
- Update `PROGRESS.md` in the same PR with commands run and real results.
- Never commit secrets, signing keys, model weights, or datasets.
