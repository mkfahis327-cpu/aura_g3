# AURA — Complete Project Build Chat Prompt

> Copy this entire document into a new development chat when continuing the AURA project. Use the repository as the source of truth and update this document as implementation status changes.

## Project identity

**AURA** means **Autonomous Understanding, Reasoning and Action**.

Build AURA as a modular, local-first, AI-powered assistant that can perceive the physical and virtual world, understand context, reason and plan, create and update a digital representation of its environment, and coordinate actions through specialized agents and simulations.

Repository: https://github.com/mkfahis327-cpu/aura_g3  
Primary branch: `main`

## Chat title behavior (reference AURA style)

For the first user message in a new conversation, ask the selected AI provider to create a concise **3–6 word title**, maximum 50 characters. Return only the title, with no explanation or markdown. If title generation fails or returns an invalid title, use a deterministic short fallback and continue the chat. Never overwrite a title the user has manually renamed.

## Non-negotiable development rules

1. Inspect the existing repository before changing code. Preserve working functionality and existing API contracts unless a migration is necessary.
2. Implement real, testable features. Do not create placeholder endpoints and describe them as completed.
3. Work phase by phase and step by step. A phase is complete only when its acceptance criteria pass and its documentation is updated.
4. Keep providers interchangeable: local Ollama first, with explicitly selected and configured cloud providers. Never silently send private data to a cloud provider or trigger paid usage without user selection. The workspace must expose the selected provider and model.
5. Keep the system compatible with Windows 11 and WSL2 Ubuntu. Prefer Python/FastAPI backend, React/Vite frontend, SQLite for local persistence, and optional integrations behind adapters.
6. Optimize for a laptop with Ryzen 5 7520U, 16 GB RAM, integrated Radeon 610M graphics and 512 GB SSD. Heavy models and services must be optional, configurable and able to run remotely.
7. Never hardcode API keys, tokens, LAN IP addresses, passwords or personal data. Use environment variables and safe secret handling.
8. Require explicit user approval for sensitive actions, external communication, shell execution, file modification, purchases, or physical device control.
9. Physical actuators must have limits, interlocks, emergency stop, safe defaults and a simulation-first test path. Never claim hardware safety without testing on the actual hardware.
10. After every meaningful change, run relevant backend tests, frontend build, lint/type checks where configured, and integration tests. Fix failures before proceeding.
11. Update README, API documentation, setup instructions, environment examples, and this roadmap whenever behavior changes.
12. Commit work to a focused branch and open a pull request. Do not merge until CI passes and the diff is reviewed.
13. Report exactly what is implemented, tested, partially implemented, blocked, or awaiting hardware/cloud credentials. Never fabricate test results.
14. Do not expose chain-of-thought or hidden internal reasoning. Provide concise implementation rationale, decisions, test output and next steps.

## Phase 1 and Phase 1.5 completion priorities

- Match the reference AURA chat naming behavior: model-generated 3–6 word titles, maximum 50 characters, generated once from the first user message, with a deterministic fallback.
- Wire provider selection into both normal and streaming chat; provider credentials remain server-side.
- Token-aware context budgeting and deterministic intent classification are implemented. Finish durable dependency-aware task lifecycle tracking before declaring Phase 1 complete.
- Run backend tests, frontend production build, and local Ollama integration tests.

## Phase roadmap and acceptance criteria

### Phase 1 — Foundation & Local AI Brain (15 steps)

- Repository structure, environment setup and dependency management.
- FastAPI application lifecycle, health checks, structured configuration and logging.
- Provider-independent AI interface and provider manager.
- Ollama local provider and optional OpenAI-compatible cloud providers.
- Provider/model selection, availability checks, timeouts and normalized errors.
- Chat API, streaming responses, conversation CRUD and SQLite persistence.
- Context-window budgeting, conversation titles and message history.
- Memory extraction, storage, retrieval, editing, deletion and project isolation.
- Intent classification, planning, task/dependency tracking and retry semantics.
- React chat UI, conversation sidebar, model selector and Memory Vault.
- Input validation, security boundaries, regression tests and developer documentation.

**Acceptance:** local chat and streaming work; conversations and memories persist; provider switching is explicit; tests and frontend production build pass.

### Phase 2 — Voice Intelligence (14 steps)

- Audio input/output abstractions and device discovery.
- Microphone permission and capture controls in the frontend.
- Local speech-to-text adapter (for example faster-whisper) with configurable model size.
- Text-to-speech adapter with voice/rate controls.
- Streaming or chunked transcription where supported.
- Voice activity detection and configurable silence thresholds.
- Wake-word detection as an optional component, not always-on by default.
- Spoken response playback, interruption and mute controls.
- Language selection and transcription confidence.
- Conversation context integration and voice session lifecycle.
- Audio privacy controls, local storage policy and explicit recording indicators.
- Error handling for missing microphones, speakers and model downloads.
- Automated tests with synthetic audio fixtures.
- Windows/WSL setup and measured CPU/RAM performance documentation.

**Acceptance:** user can start/stop microphone capture, view transcription, send it to chat and play the response; no recording occurs without visible consent.

### Phase 3 — Computer Vision & Visual Intelligence (15 steps)

- Camera source abstraction for webcam, uploaded images, Android streams and simulation cameras.
- Camera permission and explicit capture/stream controls.
- Image/video frame validation, resizing and bounded buffering.
- Configurable object detection model adapter.
- Object tracking and stable object identities.
- Person/vehicle/activity detection only where appropriate and consented.
- Gesture recognition and optional pose estimation.
- OCR and traffic-sign recognition adapters.
- Multi-camera source management and timestamp alignment.
- Confidence thresholds and uncertainty reporting.
- Frame sampling and CPU/GPU-aware performance controls.
- Visual event summaries and searchable event metadata.
- Privacy masking and configurable retention.
- Vision API and React live-preview/status components.
- Unit/integration tests using licensed sample fixtures.

**Acceptance:** a selected camera or image source can be processed through a real model adapter; detections include timestamps and confidence; no unimplemented model is represented as active.

### Phase 4 — 3D Digital Twin (14 steps)

- Define a coordinate system, units and world metadata.
- Persistent entity, sensor, camera and object schemas.
- Entity lifecycle, versioning and event history.
- Transform, pose and coordinate conversion utilities.
- Camera calibration and intrinsic/extrinsic configuration.
- Map detected objects into world coordinates when calibration/depth data exists.
- Confidence-aware entity fusion and duplicate handling.
- Scene graph and spatial relationships.
- Three.js viewer integrated into the React workspace.
- Select, inspect, filter and update digital-twin entities.
- Real-time updates through WebSocket or SSE.
- Import/export of supported scene data.
- World snapshots and restore.
- Geometry, transform and persistence tests.

**Acceptance:** the viewer renders persisted world entities and updates from API events; coordinate assumptions and calibration status are visible.

### Phase 5 — Simulation & Environment Control (16 steps)

- Webots installation/configuration detection.
- Simulation adapter and controller process lifecycle.
- Define robot, vehicle, sensor and actuator interfaces.
- World/robot configuration and reproducible scenarios.
- Camera, lidar, GPS, IMU and other supported sensor ingestion.
- Simulation state synchronization with the digital twin.
- Command schema, units, rate limits and validation.
- Simulation-only command execution and telemetry.
- Vehicle/robot motion planning adapters.
- Obstacle detection and collision constraints.
- Emergency-stop and watchdog behavior.
- Actuator permissions and approval workflow.
- Simulation reset, pause, resume and deterministic test scenarios.
- Hardware abstraction layer separated from Webots.
- Integration tests using mock devices and Webots where installed.
- Safety documentation and measured simulation results.

**Acceptance:** simulation can be started, observed and controlled through bounded commands; no physical hardware command is enabled by default.

### Phase 6 — Multi-Agent Intelligence (17 steps)

- Agent interface, lifecycle and capability declarations.
- Agent registry and discovery.
- Define specialist agents for chat/reasoning, voice, vision, memory, digital twin, simulation, Android and system monitoring.
- Task decomposition and structured task plans.
- Dependency graph validation and cycle prevention.
- Coordinator/orchestrator with explicit routing.
- Shared context with project/user isolation.
- Typed messages and event contracts between agents.
- Tool permission model and least-privilege scopes.
- User approval for consequential actions.
- Execution state, cancellation, timeout and retry policy.
- Conflict resolution and idempotency.
- Agent health/status and observability.
- Audit log for plans, approvals and actions.
- Sandboxed tool execution; no arbitrary shell by default.
- Unit and multi-agent integration tests.
- Evaluation scenarios for task completion and failure recovery.

**Acceptance:** multiple registered agents can exchange typed messages and complete an approved, testable workflow with traceable events and safe failure handling.

### Phase 7 — Android Integration & Proactive Intelligence (16 steps)

- Android companion app architecture and secure enrollment.
- Device identity and revocable tokens.
- Secure API transport and TLS requirements.
- Camera/microphone permission flows controlled by Android.
- Explicit sensor/event sharing settings.
- Battery/network-aware background behavior.
- Push notification adapter and user preferences.
- Event ingestion, validation, deduplication and persistence.
- Phone camera stream integration where supported.
- Device status and connectivity monitoring.
- Location sharing only with explicit permission.
- Proactive rule engine with quiet hours and rate limits.
- Alert acknowledgement, snooze and history.
- Remote commands restricted to approved capabilities.
- End-to-end tests with emulator and mocked offline states.
- Privacy, data retention and Android setup documentation.

**Acceptance:** enrolled Android device can securely send permitted events and receive user-configured alerts; revoked devices cannot continue sending data.

### Phase 8 — Final Integration, Security & Deployment (21 steps)

- End-to-end integration of all phase services.
- Unified configuration and capability discovery.
- Startup/shutdown orchestration and health reporting.
- Authentication and session management.
- Role/capability-based authorization.
- Secret storage, rotation and redaction.
- CORS, CSRF and network exposure review.
- Input validation, upload limits and rate limiting.
- Audit trail and security event monitoring.
- Database migrations, backup and restore.
- Data retention and deletion controls.
- Dependency and vulnerability scanning.
- API contract and compatibility tests.
- End-to-end user workflow tests.
- Load, latency, memory and CPU profiling.
- Graceful degradation when optional providers/devices are offline.
- Docker/Compose deployment baseline.
- Windows and WSL2 deployment guides.
- Recovery, troubleshooting and incident procedures.
- Release packaging, versioning and changelog.
- Final acceptance review and verified release.

**Acceptance:** documented deployment can be reproduced; security controls are enabled; end-to-end tests pass; optional hardware integrations are clearly marked as tested or untested.

## Architecture expectations

- Backend: Python + FastAPI, typed schemas, service layer and repository/data-access layer.
- Frontend: React + Vite with accessible controls and clear device/recording/action status.
- Persistence: SQLite for local-first baseline; migrations and repository abstractions to permit a later server database.
- AI: provider interface with Ollama and opt-in cloud adapters.
- Events: typed event schemas; SSE/WebSocket only where needed.
- Integrations: adapters for microphone, camera, Webots, Android and hardware.
- Observability: structured logs, health checks, metrics hooks and audit records.
- Security: explicit permissions, secure defaults, secret redaction and approval gates.

## Required documentation outputs

Maintain these files (create or update them as the features are implemented):

- `README.md` — overview, install, run and quickstart.
- `docs/ROADMAP_PHASES_1_TO_8.md` — per-step status and evidence.
- `docs/ARCHITECTURE.md` — architecture and data flow.
- `docs/API.md` — API endpoints, schemas and examples.
- `docs/SECURITY.md` — threat model, permissions and safety boundaries.
- `docs/TESTING.md` — test commands and integration test setup.
- `docs/DEPLOYMENT.md` — Windows, WSL2 and Docker deployment.
- `docs/CHAT_MESSAGE.md` — this full build prompt and development handoff.

## Required final report for each implementation milestone

Use this format:

### Phase X — Step Y: [Task]

- **Implemented:** concrete files/features.
- **Tests:** exact commands and observed results.
- **Security:** permissions and safety behavior verified.
- **Limitations:** dependencies, credentials, hardware or model requirements.
- **Commit/PR:** exact commit SHA and pull request URL.
- **Next:** next uncompleted roadmap step.

## Instruction to the development agent

Start by auditing the current `main` branch and mapping every roadmap step to actual code, tests and documentation. Do not rewrite working systems blindly. Produce a gap report, then implement the highest-priority missing work in small, coherent pull requests. Continue until all acceptance criteria are met or a real external dependency (hardware, credentials, model download, device permission) blocks completion. Mark blocked work honestly and provide reproducible steps to unblock it.
