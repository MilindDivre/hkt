from __future__ import annotations

import asyncio
import logging
import time
import numpy as np

from aiortc import MediaStreamTrack, RTCPeerConnection

from app.copilot.broadcaster import hub
from app.copilot.pattern_b import pattern_b_manager
from app.copilot.mock_stream import MockTranscriptGenerator
from app.copilot.stt import stt_service
from app.copilot.store import CallSession
from app.settings import settings
from app.webrtc.vad import EnergyVAD

logger = logging.getLogger(__name__)

_BANNED_TRANSCRIPT_TERMS = {
    "liar",
    "dummy",
    "idiot",
    "stupid",
    "moron",
    "handgun",
    "gun",
    "shoot",
    "kill",
}

_FRAGMENT_TAIL_WORDS = {
    "a",
    "an",
    "the",
    "of",
    "to",
    "for",
    "with",
    "in",
    "on",
    "at",
    "from",
    "and",
    "or",
    "but",
}

_DUPLICATE_WINDOW_MS = 30_000
_MIN_PARTIAL_WORDS = 3
_ABSOLUTE_MIN_AUDIO_SECONDS = 0.55


async def start_background_loops(session: CallSession) -> None:
    if session.metrics_task is None or session.metrics_task.done():
        session.metrics_task = asyncio.create_task(_metrics_loop(session), name=f"metrics-{session.call_id}")
    if session.mock_mode:
        if session.mock_task is None or session.mock_task.done():
            session.mock_task = asyncio.create_task(_mock_heartbeat(session), name=f"mock-{session.call_id}")
    elif session.mock_task and not session.mock_task.done():
        session.mock_task.cancel()
        session.mock_task = None


async def stop_session(session: CallSession) -> None:
    tasks = [session.audio_task, session.metrics_task, session.mock_task, *session.audio_tasks.values()]
    for task in tasks:
        if task and not task.done():
            task.cancel()
    session.audio_tasks.clear()
    if session.pc:
        await session.pc.close()
        session.pc = None


async def attach_peer(session: CallSession, pc: RTCPeerConnection) -> None:
    session.pc = pc

    @pc.on("track")
    def on_track(track: MediaStreamTrack) -> None:
        if track.kind != "audio":
            return
        speaker = session.track_roles.get(track.id, settings.mic_speaker_role)
        asyncio.create_task(
            emit_transcript(
                session,
                "transcript.final",
                f"[system] audio track connected (speaker={speaker})",
                speaker="system",
            )
        )
        task = asyncio.create_task(process_audio_track(session, track, speaker), name=f"audio-{session.call_id}-{track.id}")
        session.audio_tasks[track.id] = task
        if session.audio_task is None or session.audio_task.done():
            session.audio_task = task


async def process_audio_track(session: CallSession, track: MediaStreamTrack, speaker: str) -> None:
    vad = EnergyVAD(threshold=settings.vad_energy_threshold)
    generator = MockTranscriptGenerator()
    speech_buffer = bytearray()
    sample_rate_hz = 16000
    last_partial_emit = 0.0
    silence_ms = 0.0
    speaking_streak_ms = 0.0
    voiced_ms = 0.0
    last_partial_text = ""
    last_final_text = ""
    while True:
        try:
            frame = await track.recv()
            audio = frame.to_ndarray()
            sample_rate_hz = int(getattr(frame, "sample_rate", 16000) or 16000)
            speaking = vad.is_speaking(audio)
            pcm16 = _to_pcm16_mono_bytes(audio)
            frame_ms = _frame_duration_ms(pcm16, sample_rate_hz)
            if speaker == "customer":
                session.metrics.update(speaking)
            elif speaker == "agent" and speaking:
                session.metrics.register_agent_audio_ms(frame_ms)

            if speaking:
                speaking_streak_ms += frame_ms
                if speaking_streak_ms >= float(settings.vad_min_speech_ms):
                    speech_buffer.extend(pcm16)
                    voiced_ms += frame_ms
                silence_ms = 0.0
            else:
                speaking_streak_ms = 0.0
                if speech_buffer:
                    silence_ms += frame_ms

            if stt_service.enabled and not session.mock_mode:
                now = time.monotonic()
                min_bytes = int(sample_rate_hz * 2 * settings.stt_min_audio_seconds)
                max_bytes = int(sample_rate_hz * 2 * settings.stt_max_segment_seconds)

                # Emit partial at a controlled cadence while customer keeps speaking.
                if (
                    settings.stt_emit_partials
                    and speaking
                    and (now - last_partial_emit) >= settings.stt_partial_interval_seconds
                    and len(speech_buffer) >= min_bytes
                    and voiced_ms >= float(settings.stt_min_voiced_ms)
                ):
                    text = await stt_service.transcribe_pcm16_mono(bytes(speech_buffer), sample_rate_hz)
                    clean, reject_reason = _clean_transcript_with_reason(text, strict=session.strict_transcript)
                    if reject_reason:
                        logger.info(
                            "transcript.partial_rejected call_id=%s speaker=%s reason=%s",
                            session.call_id,
                            speaker,
                            reject_reason,
                        )
                    if clean and len(clean.split()) < _MIN_PARTIAL_WORDS:
                        logger.info(
                            "transcript.partial_rejected call_id=%s speaker=%s reason=short_partial words=%s text=%r",
                            session.call_id,
                            speaker,
                            len(clean.split()),
                            clean,
                        )
                        clean = None
                    if clean and clean != last_partial_text:
                        await emit_transcript(session, "transcript.partial", clean, speaker=speaker)
                        last_partial_text = clean
                    last_partial_emit = now

                # Finalize only after enough trailing silence to avoid choppy fragments.
                absolute_min_bytes = int(sample_rate_hz * 2 * _ABSOLUTE_MIN_AUDIO_SECONDS)
                ready_for_finalize = (
                    len(speech_buffer) >= min_bytes
                    or (voiced_ms >= float(settings.stt_min_voiced_ms) and len(speech_buffer) >= absolute_min_bytes)
                )
                if ready_for_finalize and (
                    ((not speaking) and silence_ms >= float(settings.stt_finalize_silence_ms))
                    or len(speech_buffer) >= max_bytes
                ):
                    text = await stt_service.transcribe_pcm16_mono(bytes(speech_buffer), sample_rate_hz)
                    clean, reject_reason = _clean_transcript_with_reason(text, strict=session.strict_transcript)
                    if reject_reason:
                        logger.info(
                            "transcript.final_rejected call_id=%s speaker=%s reason=%s",
                            session.call_id,
                            speaker,
                            reject_reason,
                        )
                    if clean and clean.strip().lower() != last_final_text.strip().lower():
                        await emit_transcript(session, "transcript.final", clean, speaker=speaker)
                        last_final_text = clean
                    speech_buffer.clear()
                    silence_ms = 0.0
                    voiced_ms = 0.0
                    speaking_streak_ms = 0.0
                    last_partial_text = ""
            else:
                # Fallback mode: deterministic fake transcript from VAD segments.
                maybe = generator.step(speaking)
                if maybe:
                    event_type, text = maybe
                    await emit_transcript(session, event_type, text, speaker=speaker)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("audio.track_processing_failed call_id=%s speaker=%s", session.call_id, speaker)
            if str(getattr(track, "readyState", "")).lower() == "ended":
                await emit_transcript(
                    session,
                    "transcript.final",
                    f"[system] audio track ended (speaker={speaker})",
                    speaker="system",
                )
                break
            # Recover from transient receive/codec errors without killing transcription.
            await asyncio.sleep(0.06)
            continue
    session.audio_tasks.pop(track.id, None)


def _to_pcm16_mono_bytes(audio: np.ndarray) -> bytes:
    arr = audio.astype(np.float32, copy=False)
    if arr.ndim > 1:
        # aiortc often returns shape (channels, samples); average channels to mono.
        arr = np.mean(arr, axis=0)
    max_abs = float(np.max(np.abs(arr))) if arr.size else 0.0
    if max_abs <= 1.5:
        arr = arr * 32767.0
    arr = np.clip(arr, -32768.0, 32767.0).astype(np.int16)
    return arr.tobytes()


def _frame_duration_ms(pcm16: bytes, sample_rate_hz: int) -> float:
    if sample_rate_hz <= 0:
        return 0.0
    samples = len(pcm16) // 2
    return (samples / float(sample_rate_hz)) * 1000.0


def _clean_transcript_with_reason(text: str | None, strict: bool = False) -> tuple[str | None, str | None]:
    if not text:
        return None, "empty"
    raw = text.strip()
    lowered_raw = raw.lower()
    banned_fragments = [
        "transcribe clearly in english",
        "transcribed by",
        "translated by",
        "otter.ai",
        "es0",
        "eso",
        "https://",
        "http://",
    ]
    if any(fragment in lowered_raw for fragment in banned_fragments):
        return None, "banned_fragment"

    words = [w for w in raw.split() if w]
    if not words:
        return None, "no_words"
    if len(words) == 1 and len(words[0]) < 4:
        return None, "single_short_word"

    # Collapse excessive consecutive repeats that often appear in noisy chunks.
    collapsed: list[str] = []
    last = ""
    repeat_count = 0
    for w in words:
        key = w.lower().strip(".,!?")
        if key == last:
            repeat_count += 1
            if repeat_count > 2:
                continue
        else:
            repeat_count = 1
        collapsed.append(w)
        last = key

    if not collapsed:
        return None, "collapsed_empty"

    unique = len({w.lower().strip(".,!?") for w in collapsed})
    ratio = unique / max(1, len(collapsed))
    # Reject very repetitive gibberish fragments.
    if len(collapsed) >= 6 and ratio < (0.5 if strict else 0.34):
        return None, "repetitive_gibberish"

    cleaned = " ".join(collapsed).strip()
    lowered = cleaned.lower()
    if any(fragment in lowered for fragment in banned_fragments):
        return None, "banned_fragment"
    cleaned_terms = {w.lower().strip(".,!?") for w in cleaned.split()}
    if cleaned_terms.intersection(_BANNED_TRANSCRIPT_TERMS):
        return None, "unsafe_term"
    if len(cleaned) < 2:
        return None, "too_short"
    # Avoid publishing very short one-word artifacts.
    min_words = 3 if strict else 2
    cleaned_words = cleaned.split()
    if len(cleaned_words) < min_words:
        return None, "too_few_words"
    if len(cleaned_words) <= 5 and cleaned_words[-1].lower().strip(".,!?") in _FRAGMENT_TAIL_WORDS:
        return None, "incomplete_fragment"
    if strict and cleaned.endswith("?") and len(cleaned.split()) < 5:
        return None, "strict_short_question"
    return cleaned, None


def _clean_transcript(text: str | None, strict: bool = False) -> str | None:
    cleaned, _ = _clean_transcript_with_reason(text=text, strict=strict)
    return cleaned


async def _mock_heartbeat(session: CallSession) -> None:
    # Ensures demo stream emits events even without live microphone speech.
    generator = MockTranscriptGenerator()
    speaking = False
    while True:
        await asyncio.sleep(1.0)
        speaking = not speaking if int(time.time()) % 4 == 0 else speaking
        session.metrics.update(speaking)
        maybe = generator.step(speaking)
        if maybe:
            event_type, text = maybe
            await emit_transcript(session, event_type, text, speaker="customer")


async def _metrics_loop(session: CallSession) -> None:
    while True:
        await asyncio.sleep(settings.metrics_emit_seconds)
        snapshot = session.metrics.snapshot()
        sentiment_label = "positive" if session.sentiment_score > 0.25 else "negative" if session.sentiment_score < -0.2 else "neutral"
        event = {
            "type": "metrics.voice",
            "call_id": session.call_id,
            **snapshot,
            "sentiment_score": round(session.sentiment_score, 3),
            "sentiment_label": sentiment_label,
            "risk_level": session.risk_level,
            "ts_ms": int(time.time() * 1000),
        }
        await hub.emit_copilot(session.call_id, event)


async def emit_transcript(session: CallSession, event_type: str, text: str, speaker: str | None = None) -> None:
    now_ms = int(time.time() * 1000)
    normalized = " ".join(text.split()).strip().lower()
    if not normalized:
        return
    for past in reversed(session.transcript):
        past_ts = int(past.get("ts_ms", 0) or 0)
        if (now_ms - past_ts) > _DUPLICATE_WINDOW_MS:
            break
        if past.get("type") != event_type or past.get("speaker") != speaker:
            continue
        past_text = str(past.get("text", ""))
        past_normalized = " ".join(past_text.split()).strip().lower()
        if past_normalized == normalized:
            logger.info(
                "transcript.duplicate_suppressed call_id=%s speaker=%s type=%s text=%r",
                session.call_id,
                speaker,
                event_type,
                text,
            )
            return
    payload = {
        "type": event_type,
        "call_id": session.call_id,
        "text": text,
        "ts_ms": now_ms,
    }
    if speaker:
        payload["speaker"] = speaker
    session.transcript.append(payload)
    session.last_transcript_ts_ms = now_ms
    if event_type == "transcript.final" and speaker == "customer":
        session.update_sentiment(text)
    await hub.emit_copilot(session.call_id, payload)
    await pattern_b_manager.on_transcript_event(
        call_id=session.call_id,
        event_type=event_type,
        text=text,
        ts_ms=now_ms,
        speaker=speaker,
    )
