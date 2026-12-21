class VoiceService:
    """Optional local voice adapters. Heavy audio dependencies are installed separately."""
    def transcribe(self, audio_path: str) -> str:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("Speech recognition is optional. Install faster-whisper to enable local STT.") from exc
        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(audio_path)
        return " ".join(segment.text.strip() for segment in segments).strip()
    def speak_to_file(self, text: str, output_path: str) -> str:
        try:
            import pyttsx3
        except ImportError as exc:
            raise RuntimeError("Local TTS is optional. Install pyttsx3 to enable speech output.") from exc
        engine=pyttsx3.init()
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        return output_path
voice_service = VoiceService()
