# Reference Repository Comparison — AURA

Reviewed on 2026-12-22.

## Repositories
- Reference: https://github.com/fahismkvakeri-cpu/AURA (default branch: main).
- Primary implementation: https://github.com/mkfahis327-cpu/aura_g3 (default branch: main).

These are separate repositories, not a clean upstream/fork pair. Do not merge or replace the primary implementation wholesale.

## Summary
The primary aura_g3 repository is the more complete platform foundation. It contains provider abstraction, platform APIs, voice and vision adapters, world-entity persistence, agent registry/orchestration, Android event ingestion, audit logging, security boundaries, CI, tests, and the Phase 1–8 roadmap.

The reference repository contains an earlier implementation of the Phase 1 chat/memory/planning foundation, plus a separate React/Vite UI refresh under ui_update/. Its root README is empty. Repository metadata shows its latest push predates this review, so this comparison is based on the current default-branch tree and fetched source files.

## Feature comparison

| Area | Reference AURA | Primary aura_g3 | Decision |
|---|---|---|---|
| FastAPI + Ollama chat | Present | Present | Keep primary implementation |
| SQLite conversation persistence | Present | Present | Keep primary implementation |
| Context, memory and planning | Earlier services and tests | Current platform baseline and roadmap | Preserve primary services; port only verified improvements |
| Provider abstraction | Not present in inspected tree | Ollama, OpenAI-compatible and Claude adapters with manager | Keep primary implementation |
| Voice | Not present in inspected tree | Optional STT/TTS adapters and routes | Keep primary implementation |
| Vision | Not present in inspected tree | Image inspection route and OpenCV adapter | Keep primary implementation |
| Digital-twin data | Not present in inspected tree | Persistent world entities and APIs | Keep primary implementation |
| Simulation | Not present in inspected tree | Webots status boundary | Keep primary implementation; live bridge remains future work |
| Multi-agent | Task planner/reasoning services | Specialist registry and approval-gated orchestrator | Keep primary platform boundary; compare planner logic separately |
| Android integration | Not present in inspected tree | Device event ingestion | Keep primary implementation |
| Audit, security and CI | Earlier baseline | Audit, permissions/secrets boundaries, CI and tests | Keep primary implementation |
| Frontend | React/Vite UI plus newer minimalist ui_update | Lightweight vanilla JS workspace and 3D World pages | Reference UI is strongest candidate for controlled migration |

## Valuable reference material
1. ui_update/: React/Vite minimalist black-and-white workspace, responsive sidebar, conversation search, Memory Vault, Pulse/Core views, model selector, and Dot-Matrix Pulse animation.
2. backend/app/services/reasoning_service.py, task_planner.py and task_tracker.py: useful for a future side-by-side review of task decomposition, dependency validation and task lifecycle.
3. Existing reference tests: useful as additional behavioral test cases, but adapt them to the current package structure rather than copying blindly.

## Integration risks found
- The reference UI API service hardcodes a private LAN IP (10.49.87.212). Replace this with a configurable same-origin or environment-based API base URL.
- The reference UI was written against the earlier backend response shapes. Check conversation/model/message payloads and streaming framing against the current aura_g3 API before switching frontends.
- The reference UI stream parser expects newline-delimited JSON records, while the current frontend consumes Server-Sent Events. This is not a safe drop-in replacement.
- The reference UI uses React 19 and Vite 8; validate local Node/npm versions and build before adopting it.
- The reference root contains an accidentally named “tatus --short” file and backup files. Do not copy these into the primary repository.

## Integration decision
No backend files were replaced. The primary repository remains the source of truth for backend architecture and its Phase 1–8 roadmap.

Recommended sequence:
1. Port the ui_update visual system into the primary frontend as a dedicated React/Vite frontend, preserving the existing backend.
2. Implement an API adapter using the primary repository's actual response schemas and SSE contract; remove all private-IP literals.
3. Add frontend build/lint checks and smoke tests.
4. Review the reference task-planning code against current planner behavior and port only missing, tested capabilities.
5. Run the full backend and frontend test/build suite before making the new UI the default.

## Scope of this update
This change adds the comparison and links it from the main README. It does not claim that the reference React UI has been migrated or that all Phase 1–8 integrations are complete.
