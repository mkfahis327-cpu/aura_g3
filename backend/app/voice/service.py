import os
from functools import lru_cache


class VoiceService:
    """Optional local speech adapters with lazy, cached model initialization."""

    @staticmethod
    @lru_cache(maxsize=2)
    def _whisper_model(model_size: str):
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "Local speech recognition is not installed. Run: pip install faster-whisper"
            ) from exc
        device = os.getenv("AURA_WHISPER_DEVICE", "cpu")
        compute_type = os.getenv("AURA_WHISPER_COMPUTE_TYPE", "int8")
        return WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe_samples(self, samples) -> str:
        """Transcribe in-memory mono float32 PCM audio sampled at 16 kHz."""
        import numpy as np

        audio = np.asarray(samples, dtype=np.float32)
        if audio.size < 16000:
            return ""
        # Live mode prioritizes responsiveness on CPU-only laptops. Keep the
        # regular upload transcription model independently configurable.
        model_size = os.getenv("AURA_WHISPER_LIVE_MODEL", "tiny")
        language = os.getenv("AURA_WHISPER_LANGUAGE") or None
        model = self._whisper_model(model_size)
        segments, _ = model.transcribe(
            audio,
            language=language,
            beam_size=1,
            best_of=1,
            vad_filter=True,
            condition_on_previous_text=False,
            temperature=0,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    def transcribe(self, audio_path: str) -> str:
        # "small" is a useful accuracy/speed balance for CPU-only systems.
        model_size = os.getenv("AURA_WHISPER_MODEL", "small")
        language = os.getenv("AURA_WHISPER_LANGUAGE") or None
        model = self._whisper_model(model_size)
        segments, _ = model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            best_of=5,
            vad_filter=True,
            condition_on_previous_text=False,
            temperature=0,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    def speak_to_file(self, text: str, output_path: str) -> str:
        try:
            import pyttsx3
        except ImportError as exc:
            raise RuntimeError(
                "Local text-to-speech is not installed. Run: pip install pyttsx3"
            ) from exc
        engine = pyttsx3.init()
        engine.setProperty("rate", int(os.getenv("AURA_TTS_RATE", "175")))
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        engine.stop()
        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise RuntimeError("The local speech engine did not create an audio file.")
        return output_path


voice_service = VoiceService()
