from __future__ import annotations

import asyncio
from io import BytesIO
import logging
import wave

from app.settings import settings

logger = logging.getLogger(__name__)

_BAD_STT_LINES = (
    "transcribe only clear human speech",
    "ignore fan noise",
    "keyboard sounds",
    "background ambience",
    "###",
)


class STTService:
    def __init__(self, provider: str, model: str, api_key: str | None):
        provider_normalized = provider.strip().lower()
        if provider_normalized == "openai_whisper":
            provider_normalized = "openai"
        self.provider = provider_normalized
        self.model = model
        self.api_key = api_key or settings.openai_api_key
        self._client = None
        if self.provider == "openai" and self.api_key:
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(api_key=self.api_key)
            except Exception:
                self._client = None

    @property
    def enabled(self) -> bool:
        return self.provider == "openai" and self._client is not None

    async def transcribe_pcm16_mono(self, pcm_bytes: bytes, sample_rate: int = 16000) -> str | None:
        if not self.enabled or not pcm_bytes:
            return None
        try:
            wav_bytes = _pcm16_to_wav_bytes(pcm_bytes, sample_rate=sample_rate, channels=1)
            response = await asyncio.wait_for(
                self._client.audio.transcriptions.create(
                    model=self.model,
                    file=("audio.wav", wav_bytes, "audio/wav"),
                    response_format="text",
                    language=settings.stt_language,
                    prompt=settings.stt_prompt or None,
                    temperature=0,
                ),
                timeout=float(settings.stt_request_timeout_seconds),
            )
            if isinstance(response, str):
                clean = response.strip()
            else:
                clean = str(response).strip()
            clean = _sanitize_transcribed_text(clean)
            if clean:
                logger.info(
                    "stt.transcription_ok model=%s sample_rate=%s bytes=%s text_len=%s",
                    self.model,
                    sample_rate,
                    len(pcm_bytes),
                    len(clean),
                )
            else:
                logger.info(
                    "stt.transcription_empty model=%s sample_rate=%s bytes=%s",
                    self.model,
                    sample_rate,
                    len(pcm_bytes),
                )
            return clean or None
        except Exception:
            logger.exception(
                "stt.transcription_failed model=%s sample_rate=%s bytes=%s",
                self.model,
                sample_rate,
                len(pcm_bytes),
            )
            return None

    async def transcribe_audio_file(
        self,
        file_bytes: bytes,
        filename: str = "audio.webm",
        content_type: str = "audio/webm",
        language: str | None = None,
    ) -> str | None:
        if not self.enabled or not file_bytes:
            return None
        try:
            response = await asyncio.wait_for(
                self._client.audio.transcriptions.create(
                    model=self.model,
                    file=(filename, file_bytes, content_type),
                    response_format="text",
                    language=language or settings.stt_language,
                    prompt=settings.stt_prompt or None,
                    temperature=0,
                ),
                timeout=float(settings.stt_request_timeout_seconds),
            )
            if isinstance(response, str):
                clean = response.strip()
            else:
                clean = str(response).strip()
            clean = _sanitize_transcribed_text(clean)
            if clean:
                logger.info(
                    "stt.file_transcription_ok model=%s filename=%s bytes=%s text_len=%s",
                    self.model,
                    filename,
                    len(file_bytes),
                    len(clean),
                )
            else:
                logger.info(
                    "stt.file_transcription_empty model=%s filename=%s bytes=%s",
                    self.model,
                    filename,
                    len(file_bytes),
                )
            return clean or None
        except Exception:
            logger.exception(
                "stt.file_transcription_failed model=%s filename=%s bytes=%s",
                self.model,
                filename,
                len(file_bytes),
            )
            return None


def _pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int, channels: int) -> bytes:
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_bytes)
    return buffer.getvalue()


def _sanitize_transcribed_text(text: str) -> str:
    lines = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split()).strip()
        if not line:
            continue
        lowered = line.lower()
        if lowered in {"###", "##", "#"}:
            continue
        if any(marker in lowered for marker in _BAD_STT_LINES):
            continue
        lines.append(line)
    return " ".join(lines).strip()


stt_service = STTService(
    provider=settings.stt_provider,
    model=settings.stt_model,
    api_key=settings.stt_openai_api_key,
)
