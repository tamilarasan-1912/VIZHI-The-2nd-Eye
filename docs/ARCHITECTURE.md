# VIZHI — System Architecture

Status: **Phase 0 design baseline.** Latency figures are *budgets* (targets),
not measurements; they are verified in Phase 7 and results recorded in
`PROGRESS.md` / `docs/MODEL_EVALUATION.md`.

## 1. Goals and principles

1. **Safety first, offline first.** Everything that can warn about physical
   danger (P0/P1) runs on-device with no network dependency.
2. **Cloud augments, never gates.** The backend adds richer scene description,
   visual Q&A and high-accuracy OCR for user-requested (P3) and descriptive
   (P4) tasks. Every cloud path has an on-device fallback or an honest
   "not available offline" message.
3. **Honest uncertainty.** Every perception result carries a confidence; the
   speech layer turns low confidence into hedged language, never into a
   confident claim.
4. **Privacy by design.** No permanent raw frame storage, anywhere.
5. **Permissive licenses** for everything shipped (see §11).

## 2. System diagram

```mermaid
flowchart LR
  subgraph Device["Mobile app (Flutter, iOS 16+ / Android 26+)"]
    CAM[Camera pipeline\nadaptive IMU FPS, auto-torch,\nblur/sharpness gate]
    DET[Detector\nYOLOX-Nano / RF-DETR-Nano INT8\nONNX Runtime Mobile]
    TRK[ByteTrack tracker\napproach / recede velocity]
    DEP[Depth\nARCore Depth / ARKit LiDAR\nfallback: Depth Anything Small ONNX]
    OCRL[Offline OCR\nML Kit / Tesseract eng+tam]
    STT[Offline STT\nsherpa_onnx: IndicConformer ta,\nFastConformer en]
    HZ[Hazard & scene reasoner\n+ on-device guardrails]
    MEM[Short-term scene memory]
    PQ[Audio Priority Engine P0..P4]
    OUT[Native TTS AVSpeechSynthesizer / TextToSpeech\n+ spatial audio + haptics]
    MM[Model Manager\non-demand download, SHA-256 verify]
    UI[14 accessible screens\nRiverpod state]
    DB[(Local store\nprefs, alert history)]
  end

  subgraph Cloud["Backend (FastAPI, Python 3.12)"]
    GW[REST /api/v1/*\nWS /ws/v1/vision\nJWT device auth, rate limit]
    ORC[Vision Orchestrator]
    QG[Quality gate\ngradient-energy sharpness, luma]
    VLM[VLM client OpenAI-compatible\nvLLM / Ollama: Qwen VL / Gemma]
    POCR[PaddleOCR PP-OCRv5\nmulti-frame majority vote]
    PP[Post-processors\ncurrency, medicine, bus board]
    GR[Safety guardrail filter]
    PG[(PostgreSQL)]
    RD[(Redis\nrate limits, WS session state)]
  end

  CAM --> DET --> TRK --> HZ
  CAM --> DEP --> HZ
  CAM --> OCRL --> HZ
  STT --> UI
  HZ --> MEM --> PQ --> OUT
  UI --> PQ
  MM --> DET & DEP & STT & OCRL
  UI <--> DB
  UI -- "P3/P4 requests (opt-in cloud assist)" --> GW
  GW --> ORC --> QG --> VLM & POCR
  VLM & POCR --> PP --> GR --> GW
  GW --> PG
  GW --> RD
  GW -- "result (text + confidence)" --> PQ
```

## 3. Monorepo layout

```
mobile/          Flutter app
  lib/core/      theme, accessibility, l10n, logging, errors, result types
  lib/features/  splash, onboarding, a11y_setup, home, live_vision, ask_ai,
                 read_text, currency, medicine, transport, navigation,
                 alert_history, settings, privacy  (data/domain/presentation)
  lib/services/  camera, inference (onnx), depth, stt, tts, haptics,
                 spatial_audio, model_manager, backend_client, hardware_buttons
  test/          unit, widget, accessibility tests
backend/
  app/api/v1/    REST routers
  app/ws/        WebSocket vision endpoint
  app/ai/        orchestrator, vlm, ocr, quality, parsers, guardrails
  app/db/        engine/session, Alembic env
  app/models/    SQLAlchemy ORM models
  app/schemas/   Pydantic v2 request/response/WS schemas
  app/services/  auth, rate limiting, preferences, alerts
  app/core/      settings (env), logging, security
  alembic/       migrations (Phase 1)
  tests/
ai_training/     export / quantize / evaluate scripts
infra/           docker-compose.yml, deployment
docs/            this file, ENVIRONMENT_LIMITATIONS, API, STORE_LAUNCH_GUIDE …
```

## 4. Mobile architecture

- **Clean Architecture.** `presentation` (widgets + Riverpod notifiers) →
  `domain` (pure Dart entities, use cases, safety logic) → `data`
  (repositories, platform/service adapters). Domain has no Flutter imports, so
  the priority engine, tracker, scene memory and guardrails are pure-Dart
  unit-testable.
- **State**: `flutter_riverpod` (MIT). One provider graph; services are
  injected via providers so tests override them with explicit `Fake*` classes.
- **Platform channels** (Kotlin / Swift) for: native TTS with interruption
  callbacks, ARCore Depth / ARKit scene depth, thermal state, hardware
  volume/media-button capture, screen curtain (brightness 0 + black overlay).
- **Concurrency**: camera frames are processed in a dedicated isolate; at most
  one frame in flight per model (drop-oldest back-pressure) so latency never
  accumulates.
- **Adaptive FPS**: target 15 fps walking, 5 fps stationary (IMU variance),
  stepped down further on thermal `serious`/`critical` while P0 detection is
  kept at the highest sustainable rate.

## 5. Hybrid on-device / cloud flow

| Capability | On-device (always available) | Cloud (opt-in, online) | Priority |
|---|---|---|---|
| Vehicle / obstacle / stairs hazard | Detector + tracker + depth | — (never) | P0/P1 |
| People proximity & direction | Detector + tracker | — (never) | P1 |
| Landmarks (door, footpath, bus board) | Detector classes | VLM confirmation for description | P2 |
| Read text (en/ta) | ML Kit / Tesseract | PaddleOCR multi-frame | P3 |
| Currency ₹10–₹500 | On-device classifier (Phase 5) | VLM + parser cross-check | P3 |
| Medicine packaging | Offline OCR → parser | PaddleOCR → parser | P3 |
| Bus route board | Offline OCR → parser | PaddleOCR + VLM → parser | P3 |
| Ask AI (visual Q&A) | "Needs internet" message + offline scene summary | VLM | P3 |
| Scene description | Detection summary from scene memory | VLM | P4 |

**Routing policy** (`RoutingPolicy` in the mobile domain layer):
1. Hazard path is never routed to the network.
2. If cloud assist is disabled, offline, or the request exceeds its deadline
   (§7), the on-device result is used and the user is told it is an offline
   result when quality may differ.
3. Cloud requests send a single quality-gated JPEG (or a short burst for OCR
   voting), downscaled to ≤ 1280 px long edge, over TLS WebSocket; the server
   processes in memory and discards frames after responding.

### Live perception sequence

```mermaid
sequenceDiagram
  participant C as Camera
  participant D as Detector+Tracker
  participant Z as Depth
  participant H as Hazard reasoner
  participant P as Priority engine
  participant T as TTS/Haptics
  C->>D: frame (YUV, isolate)
  C->>Z: frame / AR depth map
  D->>H: tracks (class, bbox, velocity, conf)
  Z->>H: depth per track (+confidence)
  H->>P: Alert{priority, key, text_en/ta, direction, conf}
  alt priority == P0
    P->>T: interrupt current utterance, haptic burst, spatial cue
  else lower priority
    P->>T: enqueue (dedupe via scene memory, throttle P4)
  end
```

## 6. Smart Audio Priority Engine

- **Queue**: one priority queue keyed by `(priority, enqueue_time)`; at most
  one utterance speaking.
- **Preemption**: a new alert preempts the current utterance iff its priority
  is strictly higher *and* (it is P0, or the current utterance is P3/P4).
  P0 always preempts everything including another P0 of a different hazard key.
- **Duplicate suppression**: each alert carries a semantic `key`
  (e.g. `vehicle:left:approaching`). Short-Term Scene Memory (rolling 30 s
  window) suppresses repeats unless state escalated (closer, faster, higher
  priority). P4 throttled to ≥ 8 s between descriptions (user-configurable).
- **Staleness**: queued P1/P2 alerts expire after 2 s (the world moved on);
  P3 responses wait until spoken or cancelled.
- **Outputs**: TTS text (localised), stereo pan from bearing (−1 left … +1
  right), haptic pattern per priority, earcon per category.
- **Stop Speaking** (hardware/BT button or UI) flushes P2–P4; P0/P1 still
  fire if new hazards appear.

## 7. Latency budgets (targets, to be measured in Phase 7)

Reference devices: Android mid-tier (Snapdragon 7-series class, e.g. Pixel
6a) and iPhone 12. p95 values.

| Stage | Budget |
|---|---|
| Frame capture → detector output | ≤ 80 ms |
| ByteTrack update | ≤ 5 ms |
| Depth: native ARCore/ARKit sample | ≤ 35 ms |
| Depth: ONNX fallback (reduced rate, ~5 Hz) | ≤ 150 ms |
| Hazard reasoning + priority decision | ≤ 10 ms |
| **P0: frame → haptic onset** | **≤ 250 ms** |
| **P0: frame → speech onset (incl. interrupt)** | **≤ 400 ms** |
| Interrupt current speech on P0 | ≤ 100 ms |
| Offline STT final result after end of speech | ≤ 800 ms |
| Offline OCR (single frame) | ≤ 1.2 s |
| Cloud OCR round trip (burst + vote) | ≤ 2.0 s, deadline 4 s |
| Cloud VLM first token | ≤ 2.5 s |
| Cloud VLM complete answer | ≤ 6 s, deadline 10 s → offline fallback |

## 8. Backend architecture

- **FastAPI** app factory (`app.main:create_app`), Pydantic v2 settings from
  env (`VIZHI_*`), uvicorn workers behind a TLS-terminating proxy.
- **Persistence**: PostgreSQL via SQLAlchemy 2 async (`asyncpg`), Alembic
  migrations. **Redis** for rate-limit counters, WS session state, and
  short-lived per-session conversational memory (TTL ≤ 30 min, text only).
- **Auth**: anonymous device registration → short-lived JWT access token
  (15 min, HS256/EdDSA key from env) + rotating opaque refresh token (stored
  hashed). No account/PII required to use VIZHI.
- **Rate limiting**: per device and per IP sliding window in Redis
  (e.g. 60 REST req/min, 2 vision frames/s, 20 VLM requests/min).
- **Logging**: structured JSON (request id, device id hash, route, latency,
  model, outcome). Never logs image bytes, OCR text of medicine/currency, or
  emergency-contact data.
- **AI orchestrator** (`app/ai`):
  - `quality`: gradient-energy (Laplacian variance / Tenengrad) sharpness and
    mean-luma checks → rejects with actionable framing guidance.
  - `vlm`: OpenAI-compatible async client (`VIZHI_VLM_BASE_URL`,
    `VIZHI_VLM_MODEL`, `VIZHI_VLM_API_KEY`) for vLLM/Ollama; system prompts
    embed the safety invariants; streaming supported.
  - `ocr`: PaddleOCR PP-OCRv5 (en + ta + Indic) worker; multi-frame majority
    voting at line level.
  - `parsers`: currency, medicine, bus board → strict Pydantic outputs with
    confidence and thresholds.
  - `guardrails`: final filter on every outgoing text (forbidden-claim
    detection, medical-advice stripping, mandatory reminders, sensitive
    attribute removal).
  - `MockVlmAdapter` exists **only** for CI (`VIZHI_ENV=ci`) and is labelled
    as such in responses (`"model": "ci-mock"`).

## 9. API contracts

All REST under `/api/v1`, JSON, `Authorization: Bearer <access_jwt>` except
auth bootstrap and health. Errors: RFC 9457 `application/problem+json`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Liveness (no auth) |
| GET | `/api/v1/ready` | Readiness: DB + Redis (Phase 1); VLM + OCR checks added in Phase 2 |
| POST | `/api/v1/auth/device` | Register device `{platform, app_version, install_id}` → `{access_token, refresh_token, token_type, expires_in, device_id}` |
| POST | `/api/v1/auth/refresh` | Rotate refresh token (single use; reuse revokes every token of the device) |
| POST | `/api/v1/auth/revoke` | Revoke current device tokens |
| GET / PUT | `/api/v1/preferences` | User preferences (§10) |
| GET / POST | `/api/v1/emergency-contacts` | List / create |
| PUT / DELETE | `/api/v1/emergency-contacts/{id}` | Update / delete |
| POST | `/api/v1/sessions` | Start a usage session `{mode, network_mode}` |
| PATCH | `/api/v1/sessions/{id}` | End session `{ended: true}` (idempotent) |
| GET | `/api/v1/alerts?priority=&since=&before=&limit=` | Synced alert history, newest first |
| POST | `/api/v1/alerts:batch` | Upload alert history entries; 403 unless `history_sync_enabled` |
| DELETE | `/api/v1/alerts` | One-tap delete all synced history |
| DELETE | `/api/v1/me` | Delete device and all associated data |
| GET | `/api/v1/models/manifest` | Model pack manifest (URL, size, SHA-256, license, version) — implemented with the Model Manager in Phase 4 |

### WebSocket `/ws/v1/vision`

Auth via `Sec-WebSocket-Protocol: vizhi.v1, bearer.<jwt>`. JSON text frames;
image payloads base64 JPEG (binary frames considered later).

Client → server:

```json
{"type": "request", "request_id": "uuid", "task": "scene|vqa|ocr|currency|medicine|transport",
 "locale": "en|ta", "question": "optional, vqa only",
 "frames": [{"jpeg_b64": "...", "client_sharpness": 123.4, "client_luma": 0.42}],
 "deadline_ms": 6000}
{"type": "cancel", "request_id": "uuid"}
{"type": "ping"}
```

Server → client:

```json
{"type": "ack", "request_id": "uuid"}
{"type": "quality_rejected", "request_id": "uuid", "reason": "blur|dark|overexposed|no_text",
 "guidance": "Hold the phone steady and move a little closer."}
{"type": "partial", "request_id": "uuid", "text": "..."}
{"type": "result", "request_id": "uuid", "task": "currency", "priority": 3,
 "text": "This appears to be a 500 rupee note. Please verify before using it.",
 "confidence": 0.93, "confirmed": true, "data": {"denomination": 500},
 "model": "qwen-vl@vllm", "latency_ms": 1840, "guardrail_actions": ["append_currency_reminder"]}
{"type": "error", "request_id": "uuid", "code": "rate_limited|timeout|unavailable|invalid", "retry_after_ms": 1000}
{"type": "pong"}
```

Task-specific `data` schemas:

- `currency`: `{denomination: 10|20|50|100|200|500|null, confirmed: bool}` —
  `confirmed` only when confidence ≥ threshold *and* quality gate passed.
- `medicine`: `{brand?, manufacturer?, expiry?, batch?, unclear_fields: []}` —
  never dosage/usage.
- `transport`: `{route_number?, destination?, via?: []}` with hedged text.
- `ocr`: `{lines: [{text, lang, confidence}], script: "latin|tamil|mixed"}`.

## 10. Database schema (PostgreSQL)

```mermaid
erDiagram
  devices ||--o{ refresh_tokens : has
  devices ||--|| user_preferences : has
  devices ||--o{ sessions : has
  devices ||--o{ alert_history : has
  devices ||--o{ emergency_contacts : has
  sessions ||--o{ alert_history : groups
```

| Table | Columns |
|---|---|
| `devices` | `id uuid pk`, `install_id_hash text unique`, `platform text check in ('ios','android')`, `app_version text`, `token_version int` (bumped on revoke to invalidate outstanding access JWTs), `created_at timestamptz`, `last_seen_at timestamptz`, `revoked_at timestamptz null` |
| `refresh_tokens` | `id uuid pk`, `device_id fk`, `token_hash text unique`, `issued_at`, `expires_at`, `revoked_at null`, `replaced_by uuid null` |
| `user_preferences` | `device_id pk fk`, `locale text check in ('en','ta')`, `speech_rate real (0.5–2.0)`, `haptics_enabled bool`, `spatial_audio_enabled bool`, `alert_frequency text ('low','normal','high')`, `p4_min_interval_s int`, `screen_curtain_default bool`, `auto_torch bool`, `cloud_assist_enabled bool`, `history_sync_enabled bool`, `updated_at` |
| `sessions` | `id uuid pk`, `device_id fk`, `mode text`, `network_mode text ('online','offline')`, `started_at`, `ended_at null` |
| `alert_history` | `id uuid pk`, `device_id fk`, `session_id fk null`, `priority smallint check 0..4`, `category text`, `message text`, `locale text`, `source text ('on_device','cloud')`, `confidence real null`, `created_at`; index `(device_id, created_at desc)`, `(device_id, priority)` |
| `emergency_contacts` | `id uuid pk`, `device_id fk`, `name text`, `phone_e164 text`, `relationship text null`, `is_primary bool`, `created_at`, `updated_at`; partial unique index one primary per device |

All child rows `ON DELETE CASCADE` from `devices` so `DELETE /api/v1/me` erases
everything. No table stores images, audio, or video. Alert history lives on
device by default; server copy exists only when `history_sync_enabled`.

## 11. Dependency & model license register

Code licenses verified from upstream repositories on 2026-12-08 (GitHub
license metadata). **Weights** licenses must be verified per checkpoint before
bundling or in-app download (status column).

| Component | Use | Code license | Weights status |
|---|---|---|---|
| Flutter / Dart SDK | Mobile framework | BSD-3-Clause | n/a |
| flutter_riverpod | State management | MIT | n/a |
| ONNX Runtime (Mobile) | On-device inference | MIT | n/a |
| YOLOX (Megvii) | Detector (Nano) | Apache-2.0 | Verify (released with repo) |
| RF-DETR (Roboflow) | Detector alternative (Nano) | Apache-2.0 | Verify per size (Nano expected Apache-2.0) |
| ByteTrack | Tracker (re-implemented in Dart) | MIT | n/a |
| Depth Anything 3 | Depth fallback (Small) | Apache-2.0 (code) | **Verify per checkpoint** — larger DA checkpoints have used non-commercial licenses |
| Depth Anything V2 Small | Depth fallback alternative | Apache-2.0 | Small checkpoint Apache-2.0 (larger are CC-BY-NC — excluded) |
| sherpa-onnx | Offline STT runtime | Apache-2.0 | n/a |
| AI4Bharat IndicConformer | Tamil STT | MIT | Verify model card |
| NVIDIA NeMo FastConformer | English STT | Apache-2.0 (code) | Verify model card (often CC-BY-4.0 → attribution required) |
| Tesseract (`eng`, `tam`) | Offline OCR fallback | Apache-2.0 | tessdata Apache-2.0 |
| Google ML Kit Text Recognition | Offline OCR (Latin; Devanagari etc.) | Google APIs ToS (proprietary, free) | Tamil script support must be confirmed; else Tesseract |
| PaddleOCR PP-OCRv5 | Backend OCR | Apache-2.0 | Apache-2.0 |
| vLLM | VLM serving | Apache-2.0 | n/a |
| Ollama | VLM serving (alt) | MIT | n/a |
| Qwen VL family | VLM | Apache-2.0 (code) | **Verify per size** (some Qwen VL sizes used non-Apache licenses) |
| Gemma | VLM alternative | — | **Verify Gemma terms for chosen version** |
| FastAPI, Pydantic, SQLAlchemy, Alembic | Backend | MIT | n/a |
| **Ultralytics YOLO** | — | **AGPL-3.0 — excluded** (denylisted in `scripts/check_repo.py`) | — |

## 12. Safety guardrail architecture

Guardrails exist in two places with identical rule sets (shared test vectors
in `docs/` JSON fixtures, Phase 2):

1. **Backend** `app/ai/guardrails`: applied to every VLM/OCR-derived string.
2. **On-device** `lib/features/*/domain/guardrails`: applied to offline
   results and as defence-in-depth on cloud results.

Rules: block/rewrite "safe to cross / path is clear / you can go"; strip
dosage/prescription/medical advice and append pharmacist/doctor advice;
enforce currency verification reminder and unconfirmed wording below
threshold; hedge transport text and append driver reminder; remove identity
or sensitive attribute statements about people; downgrade exact distances to
qualitative ranges when depth confidence < threshold.

## 13. Privacy & security

- Camera/mic permissions requested just-in-time with spoken rationale;
  persistent on-screen + periodic audio indicator while camera is live.
- Frames: in memory only on device; backend never writes frames to disk,
  DB, logs, or object storage.
- TLS everywhere; certificate pinning considered for release (Phase 8).
- Secrets via env / platform secret stores; signing keys never in git.
- iOS `PrivacyInfo.xcprivacy` + Play Data Safety derived from this section
  (Phase 8).

## 14. Observability

Backend: JSON logs, Prometheus-style metrics (request latency histograms per
task/model, guardrail action counts, quality-rejection rates). Mobile: local,
opt-in, PII-free performance counters (inference ms, dropped frames, thermal
state) exportable for benchmarking; no third-party analytics by default.

## 15. Deployment

`infra/docker-compose.yml` (Phase 1): `api`, `postgres`, `redis`, and a
CI-only `vlm-mock` service. Production: containerised API behind TLS proxy,
managed PostgreSQL/Redis, GPU node running vLLM (or Ollama) and PaddleOCR
worker, all configured via env.
