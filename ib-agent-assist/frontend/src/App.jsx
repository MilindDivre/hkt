import { useEffect, useRef, useState } from "react";
import TranscriptPanel from "./components/TranscriptPanel";
import EvidencePanel from "./components/EvidencePanel";
import SuggestionPanel from "./components/SuggestionPanel";
import { createWs } from "./ws";

function nowMs() {
  return Date.now();
}

export default function App() {
  const [status, setStatus] = useState("connecting");
  const [draft, setDraft] = useState("");
  const [finals, setFinals] = useState([]);
  const [query, setQuery] = useState("");
  const [evidence, setEvidence] = useState([]);
  const [streamText, setStreamText] = useState("");
  const [checkpoint, setCheckpoint] = useState(null);
  const [filters, setFilters] = useState({ region: "", product: "" });

  const wsRef = useRef(null);
  const partialTimerRef = useRef(null);

  useEffect(() => {
    const sessionId = `sess-${Math.random().toString(16).slice(2, 10)}`;
    const ws = createWs(
      (msg) => {
        if (msg.type === "session.ready") {
          setStatus("ready");
        } else if (msg.type === "retrieval.update") {
          setQuery(msg.query || "");
          setEvidence(msg.items || []);
        } else if (msg.type === "assistant.tokens") {
          setStreamText((prev) => prev + (msg.text || ""));
        } else if (msg.type === "assistant.checkpoint") {
          setCheckpoint(msg.payload || null);
        } else if (msg.type === "error") {
          setStatus("warning");
          console.warn(msg.message);
        }
      },
      (s) => {
        setStatus(s);
      }
    );

    wsRef.current = ws;

    const startTimer = setTimeout(() => {
      ws.send({ type: "session.start", session_id: sessionId, agent_id: "A1" });
    }, 50);

    return () => {
      clearTimeout(startTimer);
      clearTimeout(partialTimerRef.current);
      ws.close();
    };
  }, []);

  function sendPartial(text) {
    wsRef.current?.send({ type: "transcript.partial", text, ts_ms: nowMs() });
  }

  function handleDraftChange(next) {
    setDraft(next);
    clearTimeout(partialTimerRef.current);
    partialTimerRef.current = setTimeout(() => sendPartial(next), 200);
  }

  function handleSendFinal() {
    if (!draft.trim()) return;
    wsRef.current?.send({ type: "transcript.final", text: draft, ts_ms: nowMs() });
    setFinals((prev) => [...prev, draft]);
    setDraft("");
    setStreamText("");
  }

  function handleFilterChange(key, value) {
    const next = { ...filters, [key]: value };
    setFilters(next);
    const payload = {};
    if (next.region) payload.region = next.region;
    if (next.product) payload.product = next.product;
    wsRef.current?.send({ type: "filters.set", filters: payload });
  }

  return (
    <main className="app-shell">
      <header className="hero">
        <h1>IB Contact Center Streaming RAG</h1>
        <p>Pattern B: Fast evidence lane + stable suggested reply lane</p>
      </header>
      <section className="grid-3">
        <TranscriptPanel
          status={status}
          draft={draft}
          finals={finals}
          onDraftChange={handleDraftChange}
          onSendFinal={handleSendFinal}
          filters={filters}
          onFilterChange={handleFilterChange}
        />
        <EvidencePanel query={query} items={evidence} />
        <SuggestionPanel streamText={streamText} checkpoint={checkpoint} />
      </section>
    </main>
  );
}