# Security and Safety

- Keep API keys in local environment variables or a secrets manager. Never commit real keys.
- Copy `.env.example` to `.env`; `.env` is ignored by Git.
- Cloud providers are opt-in. Configure keys and deliberately select a provider; no automatic cloud billing is enabled.
- Set `AURA_DEVICE_TOKEN` to require the `X-AURA-Device-Token` header for device event ingestion.
- Agent plans are proposals. The baseline does not execute shell commands, arbitrary code, robot movement, purchases or external actions.
- Do not expose the development server publicly. Add HTTPS, authentication, firewall rules and a reverse proxy before remote access.
- Treat camera frames, voice recordings and device telemetry as sensitive. Obtain consent and minimize retention.
- Before connecting actuators, add a physical emergency stop, speed/force limits, watchdogs, simulation tests and human confirmation.
