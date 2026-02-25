from __future__ import annotations

import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Contact Center AI Copilot"
    mock_mode: bool = True
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    vad_energy_threshold: float = 0.03
    vad_min_speech_ms: int = 160
    metrics_emit_seconds: float = 2.0
    rag_backend: str = "chroma"
    rag_persist_dir: str = "app/data/.chroma"
    llm_provider: str = "local"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    tts_model: str = "gpt-4o-mini-tts"
    tts_voice: str = "alloy"
    tts_response_format: str = "mp3"
    tts_speed: float = 1.0
    tts_request_timeout_seconds: float = 30.0
    stt_provider: str = "none"
    stt_model: str = "gpt-4o-transcribe"
    stt_openai_api_key: str | None = None
    stt_request_timeout_seconds: float = 20.0
    stt_language: str = "en"
    stt_prompt: str = ""
    stt_partial_interval_seconds: float = 2.8
    stt_min_audio_seconds: float = 1.0
    stt_finalize_silence_ms: int = 900
    stt_emit_partials: bool = True
    stt_max_segment_seconds: float = 6.0
    stt_min_voiced_ms: int = 500
    mic_speaker_role: str = "agent"
    stt_strict_default: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")



def _load_file_config() -> dict:
    config_path = Path(__file__).resolve().parent / "config.json"
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


file_config = _load_file_config()
settings = Settings(
    mock_mode=file_config.get("MOCK_MODE", True),
    vad_energy_threshold=file_config.get("VAD_ENERGY_THRESHOLD", 0.03),
    vad_min_speech_ms=file_config.get("VAD_MIN_SPEECH_MS", 160),
    metrics_emit_seconds=file_config.get("METRICS_EMIT_SECONDS", 2.0),
    rag_backend=file_config.get("RAG_BACKEND", "chroma"),
    rag_persist_dir=file_config.get("RAG_PERSIST_DIR", "app/data/.chroma"),
    llm_provider=file_config.get("LLM_PROVIDER", "local"),
    openai_api_key=file_config.get("OPENAI_API_KEY"),
    openai_model=file_config.get("OPENAI_MODEL", "gpt-4o-mini"),
    tts_model=file_config.get("TTS_MODEL", "gpt-4o-mini-tts"),
    tts_voice=file_config.get("TTS_VOICE", "alloy"),
    tts_response_format=file_config.get("TTS_RESPONSE_FORMAT", "mp3"),
    tts_speed=file_config.get("TTS_SPEED", 1.0),
    tts_request_timeout_seconds=file_config.get("TTS_REQUEST_TIMEOUT_SECONDS", 30.0),
    stt_provider=file_config.get("STT_PROVIDER", "none"),
    stt_model=file_config.get("STT_MODEL", "gpt-4o-transcribe"),
    stt_openai_api_key=file_config.get("STT_OPENAI_API_KEY"),
    stt_request_timeout_seconds=file_config.get("STT_REQUEST_TIMEOUT_SECONDS", 20.0),
    stt_language=file_config.get("STT_LANGUAGE", "en"),
    stt_prompt=file_config.get("STT_PROMPT", ""),
    stt_partial_interval_seconds=file_config.get("STT_PARTIAL_INTERVAL_SECONDS", 2.8),
    stt_min_audio_seconds=file_config.get("STT_MIN_AUDIO_SECONDS", 1.0),
    stt_finalize_silence_ms=file_config.get("STT_FINALIZE_SILENCE_MS", 900),
    stt_emit_partials=file_config.get("STT_EMIT_PARTIALS", True),
    stt_max_segment_seconds=file_config.get("STT_MAX_SEGMENT_SECONDS", 6.0),
    stt_min_voiced_ms=file_config.get("STT_MIN_VOICED_MS", 500),
    mic_speaker_role=file_config.get("MIC_SPEAKER_ROLE", "agent"),
    stt_strict_default=file_config.get("STT_STRICT_DEFAULT", True),
)
