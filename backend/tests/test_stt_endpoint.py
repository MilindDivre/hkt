from fastapi.testclient import TestClient

from app.main import app
from app.copilot.stt import stt_service


client = TestClient(app)


def test_stt_transcribe_endpoint(monkeypatch) -> None:
    monkeypatch.setattr(stt_service, "provider", "openai")
    monkeypatch.setattr(stt_service, "_client", object())

    async def fake_transcribe_audio_file(**kwargs) -> str:
        return "test transcript"

    monkeypatch.setattr(stt_service, "transcribe_audio_file", fake_transcribe_audio_file)

    files = {"file": ("sample.webm", b"dummy-audio", "audio/webm")}
    response = client.post("/api/stt/transcribe", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["text"] == "test transcript"
