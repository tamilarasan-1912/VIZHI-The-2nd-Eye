# PROGRESS

Milestone checklist. A phase is checked only when its automated tests and
lint pass; the exact commands and real results are recorded below. Nothing
here is estimated or simulated.

## Milestones

- [x] **Phase 0 — Environment audit & architecture** (2026-12-08)
- [ ] Phase 1 — Backend core, database & security
- [ ] Phase 2 — Core AI services (backend + on-device contracts)
- [ ] Phase 3 — Smart Audio Priority Engine & scene memory
- [ ] Phase 4 — On-device vision, speech & offline engine
- [ ] Phase 5 — Specialized modules (currency, medicine, transport, people, traffic)
- [ ] Phase 6 — Accessible UI (14 screens) & voice navigation
- [ ] Phase 7 — QA, security, performance & offline verification
- [ ] Phase 8 — App Store & Play Store release packaging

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
