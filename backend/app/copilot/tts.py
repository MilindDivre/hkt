from __future__ import annotations

import httpx

from app.settings import settings


class TTSService:
    def __init__(self) -> None:
        self.api_key = settings.openai_api_key
        self.model = settings.tts_model
        self.voice = settings.tts_voice
        self.response_format = settings.tts_response_format
        self.speed = settings.tts_speed
        self.timeout = settings.tts_request_timeout_seconds

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    async def synthesize(self, text: str, voice: str | None = None, speed: float | None = None) -> bytes:
        if not self.enabled:
            raise RuntimeError("tts_not_configured")

        payload = {
            "model": self.model,
            "voice": voice or self.voice,
            "input": text,
            "response_format": self.response_format,
            "speed": float(speed if speed is not None else self.speed),
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=float(self.timeout)) as client:
            resp = await client.post("https://api.openai.com/v1/audio/speech", json=payload, headers=headers)

        if resp.status_code >= 400:
            detail = resp.text[:500]
            raise RuntimeError(f"tts_upstream_error status={resp.status_code} detail={detail}")

        return resp.content


tts_service = TTSService()