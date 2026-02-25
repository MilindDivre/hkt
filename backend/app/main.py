from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.copilot import rag as rag_service
from app.copilot.acw import build_acw_report
from app.copilot.broadcaster import hub
from app.copilot.llm import LLMService
from app.copilot.pattern_b import pattern_b_manager
from app.copilot.stt import stt_service
from app.copilot.tts import tts_service
from app.copilot.schemas import (
    EndCallRequest,
    EndCallResponse,
    HealthResponse,
    RagSearchRequest,
    RagSearchResponse,
    SuggestRequest,
    SuggestResponse,
    SupervisorListResponse,
    TTSRequest,
)
from app.copilot.store import store
from app.settings import settings
from app.webrtc.peer import start_background_loops, stop_session
from app.webrtc.signaling import handle_signaling_message

app = FastAPI(title=settings.app_name)
llm_service = LLMService(provider=settings.llm_provider, model=settings.openai_model, api_key=settings.openai_api_key)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins + ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    kb_path = Path(__file__).resolve().parent / "data" / "kb.json"
    persist_dir = Path(settings.rag_persist_dir)
    rag_service.init_rag_engine(kb_path=kb_path, backend=settings.rag_backend, persist_dir=persist_dir)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(ok=True)


@app.post("/api/rag/search", response_model=RagSearchResponse)
async def rag_search(payload: RagSearchRequest) -> RagSearchResponse:
    results = rag_service.rag_engine.search(payload.query, payload.top_k) if rag_service.rag_engine else []
    return RagSearchResponse(results=results)


@app.post("/api/suggest", response_model=SuggestResponse)
async def suggest(payload: SuggestRequest) -> SuggestResponse:
    msg_dicts = [{"role": m.role, "text": m.text} for m in payload.messages]
    text = " ".join([m["text"] for m in msg_dicts[-6:]])
    results = rag_service.rag_engine.search(text or "support policy", 3) if rag_service.rag_engine else []
    confidence = results[0]["confidence"] if results else "low"
    reply = (
        "Thanks for flagging this. I have reviewed your account and can help right now. "
        "First, I will validate the latest charge and apply the documented billing policy. "
        "Then I will confirm the exact next step before we close this chat."
    )
    if msg_dicts:
        latest = msg_dicts[-1]["text"]
        reply = f"I understand the issue: '{latest[:80]}'. I can resolve this by checking policy eligibility and confirming the fix now."
    llm_reply = await llm_service.suggest_reply(messages=msg_dicts, sources=results, call_context=payload.call_context)
    if llm_reply:
        reply = llm_reply["reply"]
        confidence = llm_reply["confidence"]
    return SuggestResponse(reply=reply, confidence=confidence, sources=results)


@app.post("/api/call/end", response_model=EndCallResponse)
async def end_call(payload: EndCallRequest) -> EndCallResponse:
    session = await store.get_session(payload.call_id)
    if not session:
        session = await store.get_or_create_session(payload.call_id, settings.mock_mode)
    report = build_acw_report(session)
    report = await llm_service.acw_report(session, report)
    await store.save_report(payload.call_id, report)
    await hub.emit_copilot(payload.call_id, report)
    await stop_session(session)
    return EndCallResponse(report=report)


@app.get("/api/supervisor/calls", response_model=SupervisorListResponse)
async def supervisor_calls() -> SupervisorListResponse:
    calls = await store.list_calls()
    return SupervisorListResponse(calls=calls)


@app.get("/api/supervisor/report/{call_id}")
async def supervisor_report(call_id: str) -> dict:
    report = await store.get_report(call_id)
    return report or {"error": "not_found", "call_id": call_id}


@app.get("/api/crm/{customer_id}")
async def crm_profile(customer_id: str) -> dict:
    crm_path = Path(__file__).resolve().parent / "data" / "crm_mock.json"
    with crm_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    profile = data.get(customer_id) or data.get("default")
    return {"customer_id": customer_id, "profile": profile}


@app.post("/api/stt/transcribe")
async def stt_transcribe(file: UploadFile = File(...), language: str | None = Form(None)) -> dict:
    if not stt_service.enabled:
        raise HTTPException(status_code=503, detail="stt_not_configured")
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="empty_audio")
    text = await stt_service.transcribe_audio_file(
        file_bytes=payload,
        filename=file.filename or "audio.webm",
        content_type=file.content_type or "audio/webm",
        language=language,
    )
    return {"ok": bool(text), "text": text or ""}


@app.post("/api/tts/speak")
async def tts_speak(payload: TTSRequest) -> Response:
    if not tts_service.enabled:
        raise HTTPException(status_code=503, detail="tts_not_configured")
    try:
        audio_bytes = await tts_service.synthesize(payload.text, voice=payload.voice, speed=payload.speed)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


@app.websocket("/ws/signaling/{call_id}")
async def signaling_ws(ws: WebSocket, call_id: str) -> None:
    await ws.accept()
    await hub.connect("signaling", call_id, ws)
    try:
        while True:
            message = await ws.receive_json()
            await handle_signaling_message(call_id, message)
    except (WebSocketDisconnect, RuntimeError):
        await hub.disconnect("signaling", call_id, ws)


@app.websocket("/ws/copilot/{call_id}")
async def copilot_ws(ws: WebSocket, call_id: str) -> None:
    await ws.accept()
    await hub.connect("copilot", call_id, ws)
    session = await store.get_or_create_session(call_id, settings.mock_mode)
    session.strict_transcript = settings.stt_strict_default
    await start_background_loops(session)

    try:
        while True:
            message = await ws.receive_json()
            msg_type = message.get("type")

            if msg_type == "call.start":
                session.mock_mode = bool(message.get("mock_mode", settings.mock_mode))
                session.strict_transcript = bool(message.get("strict_transcript", settings.stt_strict_default))
                await start_background_loops(session)
                continue

            if msg_type == "chat.message":
                role = message.get("role", "agent")
                text = message.get("text", "")
                session.chat_messages.append({"role": role, "text": text})
                if role == "agent":
                    session.metrics.register_agent_text(text)
                if role == "customer":
                    session.update_sentiment(text)
                continue

            if msg_type == "copilot.request_suggestion":
                messages = message.get("messages", [])
                combined = " ".join([m.get("text", "") for m in messages[-6:]])
                sources = rag_service.rag_engine.search(combined or "support", 3) if rag_service.rag_engine else []
                confidence = sources[0]["confidence"] if sources else "low"
                full = (
                    "I can definitely help with this. "
                    "I will verify eligibility, apply the documented resolution workflow, and confirm the final status before we close."
                )
                if messages:
                    full = f"I understand your concern about '{messages[-1].get('text', '')[:72]}'. I will check your account now and confirm the precise resolution."
                llm_reply = await llm_service.suggest_reply(messages=messages, sources=sources, call_context={"call_id": call_id})
                if llm_reply:
                    full = llm_reply["reply"]
                    confidence = llm_reply["confidence"]

                current = ""
                for token in full.split(" "):
                    current = f"{current} {token}".strip()
                    await hub.emit_copilot(
                        call_id,
                        {
                            "type": "copilot.suggestion",
                            "call_id": call_id,
                            "reply": current,
                            "confidence": confidence,
                            "sources": sources,
                            "ts_ms": int(time.time() * 1000),
                        },
                    )
                    await asyncio.sleep(0.06)
                continue

            if msg_type in {"transcript.partial", "transcript.final"}:
                text = str(message.get("text", "")).strip()
                if not text:
                    continue
                speaker = str(message.get("speaker", "agent"))
                payload = {
                    "type": msg_type,
                    "call_id": call_id,
                    "text": text,
                    "speaker": speaker,
                    "ts_ms": int(time.time() * 1000),
                }
                session.transcript.append(payload)
                session.last_transcript_ts_ms = payload["ts_ms"]
                if msg_type == "transcript.final" and speaker == "customer":
                    session.update_sentiment(text)
                await hub.emit_copilot(call_id, payload)
                await pattern_b_manager.on_transcript_event(
                    call_id=call_id,
                    event_type=msg_type,
                    text=text,
                    ts_ms=payload["ts_ms"],
                    speaker=speaker,
                )
                continue

            if msg_type == "call.stop":
                report = build_acw_report(session)
                report = await llm_service.acw_report(session, report)
                await store.save_report(call_id, report)
                await hub.emit_copilot(call_id, report)
                await pattern_b_manager.close_call(call_id)
                continue
    except (WebSocketDisconnect, RuntimeError):
        await hub.disconnect("copilot", call_id, ws)
    finally:
        await pattern_b_manager.close_call(call_id)
