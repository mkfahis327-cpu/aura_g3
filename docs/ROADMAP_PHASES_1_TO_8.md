# AURA Master Roadmap — Phases 1–8

AURA means **Autonomous Understanding, Reasoning and Action**. The master roadmap contains 128 steps across eight phases. Phase 1.5 is the provider/memory/UI integration milestone between the foundation and voice phases.

| Phase | Title | Steps |
|---|---|---:|
| 1 | Foundation & Local AI Brain | 15 |
| 1.5 | Provider Independence, Memory and Workspace Integration | 8 |
| 2 | Voice Intelligence | 14 |
| 3 | Computer Vision & Visual Intelligence | 15 |
| 4 | 3D Digital Twin | 14 |
| 5 | Simulation & Environment Control | 16 |
| 6 | Multi-Agent Intelligence | 17 |
| 7 | Android Integration & Proactive Intelligence | 16 |
| 8 | Final Integration, Security & Deployment | 21 |

## Phase 1 — Foundation & Local AI Brain

| Step | Scope | Repository status |
|---|---|---|
| 1 | Repository and environment foundation | Implemented |
| 2 | FastAPI application, lifecycle and health | Implemented |
| 3 | SQLite conversation/message persistence | Implemented |
| 4 | Ollama local inference adapter | Implemented |
| 5 | Chat request/response API | Implemented |
| 6 | Streaming chat API | Implemented |
| 7 | Conversation history, create, rename and delete | Implemented |
| 8 | Automatic conversation titles | Model-generated 3–6 word titles added; CI verification pending |
| 9 | Memory CRUD and settings | Implemented |
| 10 | Memory retrieval and context injection | Implemented; keyword-based retrieval |
| 11 | Automatic memory extraction | Implemented; extraction is best-effort |
| 12 | React workspace and chat UI | Implemented |
| 13 | Model selection and UI/backend API integration | Implemented for local Ollama models |
| 14 | Context budgeting and intent classification | Implemented with a 6,000-token estimated budget, recent-turn prioritization and an intent classification endpoint; durable dependency-aware task tracking remains partial |
| 15 | Regression tests, optimization and documentation | In progress; require latest CI and target-machine verification |


### Phase 3 progress

- Step 1: architecture, source/task contracts, privacy and lifecycle boundaries documented.
- Step 2: Pydantic source, frame, bounding-box, detection and observation models with validation tests added; locally verified: 7 focused tests and 50 total tests passed.
- Step 3: CPU-friendly vision settings, environment overrides, and truthful package/model/source capability reporting added; locally verified (15 focused tests and 59 total tests passed).\n- Step 4: bounded uploaded-image/video ingestion and normalized frame metadata implemented; locally verified (6 focused tests and 65 total tests passed; pip check clean).\n- Step 5: explicit USB webcam start/status/frame/stop adapter and lifecycle tests implemented; software verified (6 focused tests, 70 total); physical webcam verification pending.\n- Step 6: explicit IP/RTSP/HTTP(S) camera adapter, source lifecycle endpoints and redacted connection diagnostics committed; real Android IP Webcam connection verified by user (FFMPEG backend, streaming, frame capture and stop).\n- Step 7: lazy local ONNX object detector for raw YOLOv5/YOLOv8 exports, configurable model/labels/thresholds, image detection API and deterministic adapter tests added; local verification pending.

**Phase 1 exit status: not yet certified complete.** The remaining Phase 1 gap is durable dependency-aware task planning and its lifecycle tests, followed by target-machine integration verification.

## Phase 1.5 — Provider Independence, Memory and Workspace Integration

| Step | Scope | Repository status |
|---|---|---|
| 1 | Provider interface and provider manager | Implemented |
| 2 | Ollama provider | Implemented |
| 3 | Optional OpenAI-compatible providers (OpenAI, Groq, Gemini) | Implemented when keys are configured |
| 4 | Optional Claude provider | Implemented when key is configured |
| 5 | Explicit provider selection for normal and streaming chat and memory extraction | Implemented in this branch; CI pending |
| 6 | Provider catalog and availability endpoints | Implemented in this branch; CI pending |
| 7 | React provider selector and cloud model-name input | Implemented in this branch; frontend build pending |
| 8 | Model-generated conversation title in reference style | Implemented: selected model asked for 3–6 words and maximum 50 characters; deterministic fallback preserves chat availability |

**Phase 1.5 exit status: implementation added; awaiting CI and local provider tests.** Cloud providers remain opt-in and appear only when their environment key is configured. The provider catalog never returns credentials. Ollama remains the default.

## Current cross-phase foundations

- Phase 2: optional local Whisper STT and pyttsx3 TTS adapters; browser microphone capture and voice playback UI are not complete.
- Phase 3: vision architecture and source/task contracts documented in [the Phase 3 design](PHASE_3_COMPUTER_VISION.md); uploaded-image inspection exists, while live camera adapters, object detection/tracking models and live vision UI are not complete.
- Phase 4: persistent world entity records; Three.js viewer, calibration and spatial fusion are not complete.
- Phase 5: Webots configuration/status boundary; controller bridge, bounded simulation commands and emergency stop are not complete.
- Phase 6: specialist registry and approval-gated coordinator; full multi-agent task execution is not complete.
- Phase 7: Android event ingestion; companion app, enrollment and push notifications are not complete.
- Phase 8: CORS, optional device token, secret status, audit events and Docker baseline; production authentication, HTTPS, backups and release verification are not complete.

## Verification requirements

For each milestone, verify:
1. python -m pip check
2. pytest -q
3. npm install and npm run build in frontend-react
4. Ollama chat and SSE streaming on the actual local machine
5. Provider selection with Ollama and each configured cloud key (never require cloud keys in CI)
6. Conversation titles, manual rename, history persistence and memory CRUD
7. The exact commit SHA tested by CI

Do not mark a phase complete from a code review alone. Record the tested commit SHA and actual test results.

## Limitations

Cloud adapters use provider APIs and model identifiers configured by the user. Provider availability does not guarantee a specific model name is valid. Optional voice and vision packages are not installed by default. Simulation and physical device actions are not enabled by this foundation.
