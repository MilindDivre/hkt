# Contact Center AI Copilot (Hackathon Monorepo)

Premium voice + chat agent console with live copilot events, local RAG, WebRTC audio, and ACW/QA automation.

## Monorepo Structure

```text
backend/   FastAPI + aiortc + copilot event engine
frontend/  React + Vite + TypeScript premium dashboard
```

## Quick Start (Windows)

### 1) Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend runs on `http://localhost:8000`

### 2) Frontend

Open a new terminal:

```powershell
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`

## Key Endpoints

- `GET /health`
- `POST /api/rag/search`
- `POST /api/suggest`
- `POST /api/call/end`
- `GET /api/supervisor/calls`
- `GET /api/supervisor/report/{call_id}`
- `GET /api/crm/{customer_id}`

## WebSockets

- Signaling: `ws://localhost:8000/ws/signaling/{call_id}`
- Copilot: `ws://localhost:8000/ws/copilot/{call_id}`

## MOCK MODE

Configured in `backend/app/config.json`:

```json
{
  "MOCK_MODE": true
}
```

When true, demo still streams transcript + metrics every 1-2 seconds even without real STT.

## RAG Backend

Backend supports real local vector DB via ChromaDB:

- `RAG_BACKEND=chroma` (default): persistent local vector index at `RAG_PERSIST_DIR`
- `RAG_BACKEND=tfidf`: fallback in-memory TF-IDF retrieval

## Optional OpenAI LLM

Set in `backend/app/config.json`:

```json
{
  "LLM_PROVIDER": "openai",
  "OPENAI_API_KEY": "sk-...",
  "OPENAI_MODEL": "gpt-4o-mini"
}
```

When enabled, OpenAI powers suggestions and ACW/QA enhancement.  
When disabled or key is missing, local fallback logic remains active.

For real speech transcript with Whisper, configure backend:

```json
{
  "STT_PROVIDER": "openai",
  "STT_MODEL": "whisper-1",
  "STT_OPENAI_API_KEY": "sk-..."
}
```

## Dual-Track Speaker Separation

The UI now supports selecting:
- `Agent Mic` (required)
- `Customer Mic` (optional second input)
- `Strict Transcript` toggle (higher precision, fewer low-confidence lines)

When both are selected, frontend sends two WebRTC audio tracks and includes `track_roles` in `webrtc.offer`.  
Backend transcribes each track independently and emits transcript events with `speaker: "agent"` or `speaker: "customer"`.

Agent Console also shows live input level meters (`Agent In`, `Customer In`) to verify correct audio source before starting a call.

## Tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
```
