# Backend - Contact Center AI Copilot

## Setup (Windows)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Environment

Optional `.env` values:

```env
MOCK_MODE=true
VAD_ENERGY_THRESHOLD=0.02
METRICS_EMIT_SECONDS=2
```

`backend/app/config.json` also supports:

```json
{
  "RAG_BACKEND": "chroma",
  "RAG_PERSIST_DIR": "app/data/.chroma",
  "LLM_PROVIDER": "local",
  "OPENAI_API_KEY": "",
  "OPENAI_MODEL": "gpt-4o-mini",
  "STT_PROVIDER": "none",
  "STT_MODEL": "whisper-1",
  "STT_OPENAI_API_KEY": ""
}
```

Use `"RAG_BACKEND": "tfidf"` to fall back to in-memory TF-IDF search.

Use `"LLM_PROVIDER": "openai"` with `OPENAI_API_KEY` to enable OpenAI for:
- `/api/suggest`
- WebSocket `copilot.request_suggestion`
- ACW report enhancement on call stop/end

If provider/key is missing, backend automatically falls back to local heuristic generation.

Whisper STT (for real spoken transcript):
- Set `"STT_PROVIDER": "openai"`
- Set `"STT_MODEL": "gpt-4o-transcribe"` (recommended) or `"whisper-1"`
- Set `"STT_OPENAI_API_KEY"` (or reuse `OPENAI_API_KEY`)
- Optional quality tuning:
  - `"VAD_ENERGY_THRESHOLD": 0.03`
  - `"STT_PARTIAL_INTERVAL_SECONDS": 2.8`
  - `"STT_MIN_AUDIO_SECONDS": 2.2`
  - `"STT_FINALIZE_SILENCE_MS": 1400`
  - `"MIC_SPEAKER_ROLE": "agent"` (or `"customer"`)

If Whisper is not configured, transcript falls back to VAD-driven mock text even when `MOCK_MODE=false`.

## Test

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
```
