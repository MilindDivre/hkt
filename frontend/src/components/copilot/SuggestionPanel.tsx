import { useEffect, useRef, useState } from "react";

import type { AssistantCheckpointPayload } from "../../types/events";

const apiBase = (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000";

type Props = {
  reply: string;
  confidence: string;
  checkpoint: AssistantCheckpointPayload | null;
};

export function SuggestionPanel({
  reply,
  confidence,
  checkpoint,
}: Props) {
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [ttsState, setTtsState] = useState<"idle" | "loading" | "speaking" | "error">("idle");
  const [ttsError, setTtsError] = useState("");

  const lastSpokenRef = useRef("");
  const autoSpeakTimerRef = useRef<number | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const playJobRef = useRef(0);

  const cleanupAudio = () => {
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
  };

  const stopSpeaking = () => {
    playJobRef.current += 1;
    cleanupAudio();
    setTtsState("idle");
  };

  const speak = async (text: string) => {
    const content = text.trim();
    if (!content) return;
    stopSpeaking();
    const job = ++playJobRef.current;
    setTtsState("loading");
    setTtsError("");

    try {
      const response = await fetch(`${apiBase}/api/tts/speak`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: content }),
      });
      if (!response.ok) {
        const body = await response.text();
        throw new Error(`TTS failed (${response.status}): ${body}`);
      }
      const blob = await response.blob();
      if (!blob.size) {
        throw new Error("TTS returned empty audio");
      }

      if (job !== playJobRef.current) return;

      const audioUrl = URL.createObjectURL(blob);
      const audio = new Audio(audioUrl);
      audioRef.current = audio;
      audioUrlRef.current = audioUrl;

      audio.onended = () => {
        if (job !== playJobRef.current) return;
        setTtsState("idle");
      };
      audio.onerror = () => {
        if (job !== playJobRef.current) return;
        setTtsState("error");
        setTtsError("Audio playback failed");
      };

      await audio.play();
      if (job !== playJobRef.current) return;
      setTtsState("speaking");
      lastSpokenRef.current = content;
    } catch (error) {
      if (job !== playJobRef.current) return;
      setTtsState("error");
      setTtsError(error instanceof Error ? error.message : "Unknown TTS error");
    }
  };

  useEffect(() => {
    return () => {
      stopSpeaking();
    };
  }, []);

  useEffect(() => {
    if (!ttsEnabled) return;
    const text = reply.trim();
    if (!text || text === lastSpokenRef.current) return;
    if (autoSpeakTimerRef.current) window.clearTimeout(autoSpeakTimerRef.current);
    autoSpeakTimerRef.current = window.setTimeout(() => {
      if (text.length >= 24) {
        void speak(text);
      }
    }, 900);
    return () => {
      if (autoSpeakTimerRef.current) {
        window.clearTimeout(autoSpeakTimerRef.current);
        autoSpeakTimerRef.current = null;
      }
    };
  }, [reply, ttsEnabled]);

  return (
    <section className="panel glass fade-in">
      <div className="panel-head">
        <h3>AI Suggestion</h3>
        <div className="suggestion-actions">
          <button className="btn-soft" onClick={() => void speak(reply)} disabled={!reply.trim()}>Play TTS</button>
          <button className="btn-soft" onClick={stopSpeaking}>Stop</button>
        </div>
      </div>
      <label className="toggle">
        <input type="checkbox" checked={ttsEnabled} onChange={(e) => setTtsEnabled(e.target.checked)} />
        Auto-speak suggestions
      </label>
      <div className="meta">TTS: {ttsState} | provider: openai{ttsError ? ` | ${ttsError}` : ""}</div>
      <div className="suggestion-text">{reply || "Speak to start live RAG suggestions."}</div>
      <span className={`badge ${confidence}`}>{confidence}</span>

      <h4>Checkpoint</h4>
      <div className="source-item">
        {checkpoint ? (
          <>
            <div><strong>agent_say:</strong> {checkpoint.agent_say}</div>
            <div><strong>next_question:</strong> {checkpoint.next_question}</div>
            <div><strong>actions:</strong> {checkpoint.actions.join(" | ")}</div>
            <div><strong>compliance_note:</strong> {checkpoint.compliance_note}</div>
            <div><strong>citations:</strong> {checkpoint.citations.join(", ")}</div>
            {checkpoint.alternative_suggestions && checkpoint.alternative_suggestions.length > 0 ? (
              <div style={{ marginTop: 8 }}>
                <strong>alternative_suggestions:</strong>
                <ul style={{ margin: "6px 0 0 18px", padding: 0 }}>
                  {checkpoint.alternative_suggestions.map((item, idx) => (
                    <li key={`${item.slice(0, 20)}-${idx}`}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </>
        ) : (
          <div className="meta">No checkpoint yet.</div>
        )}
      </div>
    </section>
  );
}
