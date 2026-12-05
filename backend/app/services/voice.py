from typing import Dict

from app.core.config import get_settings


def transcribe_audio_bytes(audio_bytes: bytes, mime_type: str, filename: str) -> Dict[str, str]:
    """
    Server-side voice transcription supporting Gemini multimodal audio transcription
    or optional faster-whisper when installed locally.
    """
    if not audio_bytes:
        raise ValueError("Empty audio payload")

    settings = get_settings()

    # Option 1: Gemini multimodal transcription
    if settings.gemini_configured and settings.VOICE_SERVER_PROVIDER in ("gemini", "auto"):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            resp = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type or "audio/webm"),
                    "Transcribe the spoken question accurately in plain text. Return only the transcription text.",
                ],
            )
            transcript = (resp.text or "").strip()
            if transcript:
                return {"transcript": transcript, "provider": f"gemini:{settings.GEMINI_MODEL}"}
        except Exception as exc:
            raise RuntimeError(f"Gemini audio transcription failed: {exc}") from exc

    # Option 2: Optional local faster-whisper if installed
    try:
        import tempfile
        from faster_whisper import WhisperModel  # type: ignore

        with tempfile.NamedTemporaryFile(suffix=f"_{filename}", delete=True) as tmp:
            tmp.write(audio_bytes)
            tmp.flush()
            model = WhisperModel("base", device="cpu", compute_type="int8")
            segments, _ = model.transcribe(tmp.name)
            text = " ".join(seg.text.strip() for seg in segments).strip()
            if text:
                return {"transcript": text, "provider": "faster-whisper-base"}
    except ImportError:
        pass
    except Exception as exc:
        raise RuntimeError(f"Whisper transcription failed: {exc}") from exc

    raise RuntimeError(
        "Server-side voice transcription requires GEMINI_API_KEY (or optional faster-whisper package). "
        "Browser Web Speech API remains available directly in supported browsers."
    )
