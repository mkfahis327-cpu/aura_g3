# AURA Phase 2 — Voice Intelligence

## Included in this milestone

- Local speech-to-text endpoint: `POST /api/voice/transcribe` (faster-whisper).
- Local text-to-speech endpoint: `POST /api/voice/speak` (pyttsx3).
- React voice controls in the chat composer: record audio, transcribe it into the message box, read the latest assistant response aloud, and enable a browser-based “Hey AURA” wake phrase listener.
- Lazy, cached Whisper model loading; model size, device and compute type are configurable.
- Voice dependencies are optional so the base AURA installation remains lightweight.

## Install on Windows

Activate the same virtual environment used by AURA:

```powershell
python -m pip install faster-whisper pyttsx3
python -m pip check
```

The first Whisper transcription downloads the configured model and can take time. The default is `base`, CPU and int8 to limit memory use. For a smaller/faster model set `AURA_WHISPER_MODEL=tiny`; for higher accuracy try `small` if memory and latency permit.

Add to the root `.env` if desired:

```dotenv
AURA_WHISPER_MODEL=base
AURA_WHISPER_DEVICE=cpu
AURA_WHISPER_COMPUTE_TYPE=int8
AURA_TTS_RATE=175
```

Restart FastAPI after changing environment variables.

## Use in the React chat

- Microphone button: records a short audio clip; press Stop to upload it for local transcription. The transcript is inserted into the composer; the user reviews and sends it.
- Wake button: enables the browser SpeechRecognition listener and watches for “Hey AURA”. A command spoken after the wake phrase is inserted into the composer. If no command follows, use the microphone button to record.
- Speaker button: generates a WAV file from the latest assistant message using local pyttsx3 and plays it in the browser.

Microphone access requires HTTPS or localhost. Wake-word listening depends on browser Web Speech API support (typically Chrome/Edge) and may use the browser's speech service; it is not a fully offline acoustic wake-word model. The record/transcribe path is local when faster-whisper is installed.

## API

- `POST /api/voice/transcribe`: multipart form field `file`; maximum upload 25 MB.
- `POST /api/voice/speak`: JSON `{"text":"..." }`; maximum text 5,000 characters; response is WAV audio.

If the optional dependency is absent, the endpoint returns HTTP 501 with an installation hint. The base server still starts.

## Verification checklist

1. Install optional dependencies and run `python -m pip check`.
2. Start AURA and open the React chat on localhost.
3. Grant microphone permission, record speech, stop, and confirm transcription appears in the composer.
4. Send a chat prompt and use the speaker button to hear the latest assistant response.
5. Enable the wake listener, say “Hey AURA”, then speak a short command; verify it appears in the composer.
6. Test browser permission denial and confirm the app reports a readable status.

## Known boundaries

Phase 2's voice interface is an opt-in push-to-talk workflow plus browser wake phrase detection. It does not continuously stream microphone audio to the backend, does not auto-send recognized speech, and does not run an always-on local wake-word neural model. Browser wake phrase detection may rely on a browser/cloud speech service. These limitations are deliberate for privacy and predictable resource use. Full duplex low-latency speech conversation and offline openWakeWord integration remain follow-up work, not certified complete here.
