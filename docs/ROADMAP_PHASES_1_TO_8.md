# AURA Master Roadmap — Phases 1–8

AURA means **Autonomous Understanding, Reasoning and Action**. The eight-phase master roadmap contains 128 steps.

| Phase | Title | Steps |
|---|---|---:|
| 1 | Foundation & Local AI Brain | 15 |
| 2 | Voice Intelligence | 14 |
| 3 | Computer Vision & Visual Intelligence | 15 |
| 4 | 3D Digital Twin | 14 |
| 5 | Simulation & Environment Control | 16 |
| 6 | Multi-Agent Intelligence | 17 |
| 7 | Android Integration & Proactive Intelligence | 16 |
| 8 | Final Integration, Security & Deployment | 21 |
| **Total** | | **128** |

## Repository implementation status
- Phase 1: FastAPI, browser chat, Ollama, SQLite conversations, streaming and tests.
- Phase 1.5 bridge: provider interface and opt-in provider manager for Ollama and configured OpenAI-compatible APIs.
- Phase 2 foundation: optional local Whisper STT and pyttsx3 TTS adapters; microphone capture and voice UI remain to be connected.
- Phase 3 foundation: image upload validation and OpenCV metadata inspection; trained object/face/action models are not bundled.
- Phase 4 foundation: persistent 3D entity state with coordinates, confidence, properties and timestamps; Three.js viewer and calibration remain to be built.
- Phase 5 foundation: Webots configuration/status boundary; live controller bridge and actuator safety layer remain integration work.
- Phase 6 foundation: specialist registry and approval-gated coordinator; arbitrary shell/code execution is intentionally absent.
- Phase 7 foundation: Android event ingestion and persistent event log; companion app, push notifications and background monitoring remain integration work.
- Phase 8 foundation: explicit CORS policy, optional device token, safe secret status, audit events, tests and Docker baseline.

## Limitations
Cloud adapters use an OpenAI-compatible chat-completions contract; verify provider-specific model names and API compatibility before use. Cloud keys are read from environment variables and are never returned by the API. Cloud usage is not automatically selected. Optional voice and vision packages are not installed by default. Simulation/device actions are not executed without a dedicated bridge and explicit authorization.

## Remaining milestones
1. Run tests on the target Python version.
2. Connect microphone capture and speech playback UI.
3. Add and benchmark a selected vision model on laptop/phone streams.
4. Build the Three.js digital-twin viewer and camera-to-world calibration.
5. Implement Webots control with command limits, emergency stop and simulation-only testing.
6. Build Android enrollment, companion app and notifications.
7. Add production authentication, HTTPS, backups and end-to-end security tests.
