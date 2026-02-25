# IB Contact Center Streaming RAG (Pattern B) - Chroma Local

End-to-end fictional demo for a contact-center agent assist flow with two parallel lanes:

- Fast lane: retrieval updates while typing (`retrieval.update`)
- Stable lane: token streaming only on final transcript (`assistant.tokens` + `assistant.checkpoint`)

No real STT and no real bank documents are used.

## Repo Layout

```text
ib-agent-assist/
  backend/
    app.py
    session.py
    retrieval.py
    chroma_store.py
    embeddings.py
    prompts.py
    llm.py
    models.py
    requirements.txt
  frontend/
    package.json
    vite.config.js
    src/
      App.jsx
      ws.js
      styles.css
      components/
        TranscriptPanel.jsx
        EvidencePanel.jsx
        SuggestionPanel.jsx
        CheckpointCard.jsx
  fake_docs/
    README.md
    docs/
  scripts/
    generate_fake_docs.py
    ingest_to_chroma.py
    reset_chroma.py
  chroma_store/
  README.md
  .env.example
```

## Setup

1. Backend setup:

```bash
cd ib-agent-assist/backend
pip install -r requirements.txt
```

2. Copy env file and adjust if needed:

```bash
cd ..
copy .env.example .env
```

3. Generate docs:

```bash
python scripts/generate_fake_docs.py
```

4. Reset and ingest:

```bash
python scripts/reset_chroma.py
python scripts/ingest_to_chroma.py
```

5. Run backend:

```bash
uvicorn backend.app:app --reload --port 8000
```

6. Run frontend:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL (typically `http://localhost:5173`).

## Demo Script Phrases

Type and send final for each phrase:

- "I need to recall an international wire I sent today"
- "Customer is a PEP - what extra checks are required?"
- "My card was used fraudulently, I want to dispute this charge"
- "My trading order is stuck pending, what is the settlement timeline?"
- "I can't login, MFA device changed"

## Expected Behavior

- Evidence cards update while typing (debounced fast lane)
- Suggested reply tokens stream only after final transcript
- Final checkpoint card shows:
  - `agent_say`
  - `next_question`
  - `actions`
  - `compliance_note`
  - `citations`
- Filters (region/product) alter retrieval via Chroma metadata filter

## Notes

- If Chroma is empty, backend sends a friendly error over WebSocket.
- Embeddings provider selection:
  - `EMBEDDINGS_PROVIDER=openai` and valid `OPENAI_API_KEY` -> OpenAI embeddings
  - otherwise -> local `sentence-transformers/all-MiniLM-L6-v2`
- Chroma persists in `./chroma_store`.