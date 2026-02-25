from __future__ import annotations

import time

from aiortc import RTCIceCandidate, RTCPeerConnection, RTCSessionDescription
from aiortc.sdp import candidate_from_sdp, candidate_to_sdp

from app.copilot.broadcaster import hub
from app.copilot.store import store
from app.settings import settings
from app.webrtc.peer import attach_peer, start_background_loops, stop_session


async def handle_signaling_message(call_id: str, message: dict) -> None:
    message_type = message.get("type")
    session = await store.get_or_create_session(call_id, settings.mock_mode)

    if message_type == "webrtc.offer":
        if session.pc and session.pc.connectionState != "closed":
            await session.pc.close()
        roles = message.get("track_roles") or {}
        if isinstance(roles, dict):
            session.track_roles = {
                str(track_id): str(role).lower()
                for track_id, role in roles.items()
                if str(role).lower() in {"agent", "customer", "system"}
            }

        pc = RTCPeerConnection()
        await attach_peer(session, pc)

        @pc.on("icecandidate")
        async def on_icecandidate(candidate: RTCIceCandidate | None) -> None:
            if candidate is None:
                return
            await hub.emit_signaling(
                call_id,
                {
                    "type": "webrtc.ice",
                    "call_id": call_id,
                    "candidate": {
                        "candidate": f"candidate:{candidate_to_sdp(candidate)}",
                        "sdpMid": candidate.sdpMid,
                        "sdpMLineIndex": candidate.sdpMLineIndex,
                    },
                },
            )

        offer = RTCSessionDescription(sdp=message["sdp"], type="offer")
        await pc.setRemoteDescription(offer)
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        await hub.emit_signaling(
            call_id,
            {
                "type": "webrtc.answer",
                "call_id": call_id,
                "sdp": pc.localDescription.sdp,
            },
        )
        await start_background_loops(session)
        return

    if message_type == "webrtc.ice":
        pc = session.pc
        if not pc:
            return
        candidate_data = message.get("candidate") or {}
        candidate_raw = candidate_data.get("candidate", "")
        if candidate_raw.startswith("candidate:"):
            candidate_raw = candidate_raw[len("candidate:") :]
        try:
            c = candidate_from_sdp(candidate_raw)
            c.sdpMid = candidate_data.get("sdpMid")
            c.sdpMLineIndex = candidate_data.get("sdpMLineIndex")
            await pc.addIceCandidate(c)
        except Exception:
            return
        return

    if message_type == "webrtc.end":
        await stop_session(session)
        await hub.emit_copilot(
            call_id,
            {
                "type": "transcript.final",
                "call_id": call_id,
                "text": "Call ended by agent.",
                "speaker": "system",
                "ts_ms": message.get("ts_ms") or int(time.time() * 1000),
            },
        )
