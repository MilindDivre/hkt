import { useEffect, useMemo, useRef, useState } from "react";
import { Mic, PhoneOff, MessageSquareMore } from "lucide-react";

import { ChatPanel } from "../components/chat/ChatPanel";
import { ReportModal } from "../components/cards/ReportModal";
import { EvidencePanel } from "../components/copilot/EvidencePanel";
import { SuggestionPanel } from "../components/copilot/SuggestionPanel";
import { MetricsPanel } from "../components/metrics/MetricsPanel";
import { TranscriptPanel } from "../components/transcript/TranscriptPanel";
import type {
  ACWReport,
  AssistantCheckpointPayload,
  CopilotEvent,
  TranscriptEvent,
  VoiceMetricsEvent,
} from "../types/events";
import { CopilotClient } from "../ws/copilot";
import { SignalingClient } from "../ws/signaling";

const apiBase = (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000";

type ChatMessage = { role: "agent" | "customer"; text: string };

export function AgentConsole() {
  const [mockMode, setMockMode] = useState(false);
  const [strictTranscript, setStrictTranscript] = useState(false);
  const [started, setStarted] = useState(false);
  const [chatOpen, setChatOpen] = useState(true);
  const [transcript, setTranscript] = useState<TranscriptEvent[]>([]);
  const [metrics, setMetrics] = useState<VoiceMetricsEvent | null>(null);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [suggestion, setSuggestion] = useState({ reply: "", confidence: "low", sources: [] as any[] });
  const [checkpoint, setCheckpoint] = useState<AssistantCheckpointPayload | null>(null);
  const [retrievalQuery, setRetrievalQuery] = useState("");
  const [retrievalLatencyMs, setRetrievalLatencyMs] = useState<number | undefined>(undefined);
  const [report, setReport] = useState<ACWReport | null>(null);
  const [audioDevices, setAudioDevices] = useState<MediaDeviceInfo[]>([]);
  const [agentDeviceId, setAgentDeviceId] = useState("");
  const [customerDeviceId, setCustomerDeviceId] = useState("");
  const [agentLevel, setAgentLevel] = useState(0);
  const [customerLevel, setCustomerLevel] = useState(0);
  const [sttProbeBusy, setSttProbeBusy] = useState(false);
  const [sttProbeText, setSttProbeText] = useState("");
  const [sttProbeError, setSttProbeError] = useState("");
  const [liveSttError, setLiveSttError] = useState("");

  const callId = useMemo(() => `call-${Date.now()}`, []);
  const copilot = useRef<CopilotClient | null>(null);
  const signaling = useRef<SignalingClient | null>(null);
  const liveSttStopRef = useRef<(() => void) | null>(null);
  const liveSttRecentRef = useRef<Array<{ text: string; ts: number }>>([]);
  const liveSttPendingRef = useRef<{ text: string; ts: number } | null>(null);

  const onCopilotEvent = (event: CopilotEvent) => {
    if (event.type === "transcript.partial" || event.type === "transcript.final") {
      setTranscript((prev) => [...prev, event]);
      if (event.type === "transcript.final" && (event.speaker ?? "customer") === "customer") {
        setCheckpoint(null);
        setSuggestion((prev) => ({ ...prev, reply: "" }));
      }
    }
    if (event.type === "metrics.voice") {
      setMetrics(event);
    }
    if (event.type === "copilot.suggestion") {
      setSuggestion({ reply: event.reply, confidence: event.confidence, sources: event.sources });
    }
    if (event.type === "retrieval.update") {
      setRetrievalQuery(event.query ?? "");
      setRetrievalLatencyMs(event.latency_ms);
      setSuggestion((prev) => ({
        ...prev,
        sources: event.items ?? [],
        confidence: (event.items?.[0]?.confidence ?? prev.confidence) as typeof prev.confidence,
      }));
    }
    if (event.type === "assistant.tokens") {
      setSuggestion((prev) => ({ ...prev, reply: `${prev.reply}${event.text ?? ""}` }));
    }
    if (event.type === "assistant.checkpoint") {
      setCheckpoint(event.payload ?? null);
      setSuggestion((prev) => ({
        ...prev,
        reply: event.payload?.agent_say?.trim() ? event.payload.agent_say : prev.reply,
      }));
    }
    if (event.type === "acw.report") {
      setReport(event);
    }
  };

  const startCall = async () => {
    setStarted(true);
    copilot.current = new CopilotClient(callId, onCopilotEvent);
    copilot.current.connect();
    copilot.current.send({
      type: "call.start",
      call_id: callId,
      mock_mode: mockMode,
      strict_transcript: strictTranscript,
    });

    signaling.current = new SignalingClient(callId);
    await signaling.current.start({
      agentDeviceId: agentDeviceId || undefined,
      customerDeviceId: customerDeviceId || undefined,
    });
  };

  const stopCall = async () => {
    signaling.current?.stop();
    copilot.current?.send({ type: "call.stop", call_id: callId });
    await fetch(`${apiBase}/api/call/end`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ call_id: callId }),
    });
    setStarted(false);
  };

  const sendChat = (message: ChatMessage) => {
    setChat((prev) => [...prev, message]);
    copilot.current?.send({ type: "chat.message", call_id: callId, ...message });
  };

  const runSttProbe = async () => {
    if (sttProbeBusy) return;
    setSttProbeBusy(true);
    setSttProbeError("");
    setSttProbeText("");
    let stream: MediaStream | null = null;
    try {
      const constraints: MediaTrackConstraints = {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      };
      if (agentDeviceId) {
        constraints.deviceId = { exact: agentDeviceId };
      }
      stream = await navigator.mediaDevices.getUserMedia({ audio: constraints });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) chunks.push(event.data);
      };
      recorder.start();
      await new Promise((resolve) => window.setTimeout(resolve, 5000));
      await new Promise<void>((resolve) => {
        recorder.onstop = () => resolve();
        recorder.stop();
      });

      const blob = new Blob(chunks, { type: "audio/webm" });
      const form = new FormData();
      form.append("file", blob, "stt-probe.webm");
      const response = await fetch(`${apiBase}/api/stt/transcribe`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        const body = await response.text();
        throw new Error(`STT request failed (${response.status}): ${body}`);
      }
      const data = await response.json();
      setSttProbeText((data?.text as string) || "");
    } catch (error) {
      setSttProbeError(error instanceof Error ? error.message : "STT probe failed");
    } finally {
      stream?.getTracks().forEach((track) => track.stop());
      setSttProbeBusy(false);
    }
  };

  useEffect(() => {
    const loadDevices = async () => {
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const mics = devices.filter((d) => d.kind === "audioinput");
        setAudioDevices(mics);
        if (!agentDeviceId && mics[0]) setAgentDeviceId(mics[0].deviceId);
        if (!customerDeviceId && mics[1]) setCustomerDeviceId(mics[1].deviceId);
      } catch {
        setAudioDevices([]);
      }
    };
    void loadDevices();
    return () => {
      signaling.current?.stop();
      copilot.current?.close();
    };
  }, []);

  useEffect(() => {
    const stop = startAudioLevelMonitor(agentDeviceId, setAgentLevel);
    return stop;
  }, [agentDeviceId]);

  useEffect(() => {
    if (!customerDeviceId) {
      setCustomerLevel(0);
      return;
    }
    const stop = startAudioLevelMonitor(customerDeviceId, setCustomerLevel);
    return stop;
  }, [customerDeviceId]);

  useEffect(() => {
    liveSttStopRef.current?.();
    liveSttStopRef.current = null;
    if (!started || mockMode) return;

    setLiveSttError("");
    const stop = startLiveSttTranscriptionLoop({
      apiBase,
      deviceId: agentDeviceId || undefined,
      onText: (text) => {
        const clean = sanitizeLiveSttText(text);
        if (!clean) return;
        const now = Date.now();
        if (isDuplicateOrNearDuplicate(clean, now, liveSttRecentRef.current)) {
          return;
        }
        const pending = liveSttPendingRef.current;
        if (pending && now - pending.ts <= 4500) {
          const merged = `${pending.text} ${clean}`.replace(/\s+/g, " ").trim();
          if (merged.length <= 220 && isLikelyContinuation(pending.text, clean)) {
            liveSttPendingRef.current = null;
            const finalText = normalizeForDisplay(merged);
            liveSttRecentRef.current.push({ text: normalizeForCompare(finalText), ts: now });
            liveSttRecentRef.current = liveSttRecentRef.current.filter((item) => now - item.ts <= 30000);
            copilot.current?.send({
              type: "transcript.final",
              call_id: callId,
              text: finalText,
              speaker: "customer",
            });
            return;
          }
        }
        if (isLikelyIncomplete(clean)) {
          liveSttPendingRef.current = { text: clean, ts: now };
          return;
        }
        liveSttPendingRef.current = null;
        const finalText = normalizeForDisplay(clean);
        liveSttRecentRef.current.push({ text: normalizeForCompare(finalText), ts: now });
        liveSttRecentRef.current = liveSttRecentRef.current.filter((item) => now - item.ts <= 30000);
        copilot.current?.send({
          type: "transcript.final",
          call_id: callId,
          text: finalText,
          speaker: "customer",
        });
      },
      onError: (message) => setLiveSttError(message),
    });
    liveSttStopRef.current = stop;
    return () => {
      stop();
      liveSttPendingRef.current = null;
      liveSttStopRef.current = null;
    };
  }, [started, mockMode, agentDeviceId, callId]);

  return (
    <>
      <div className="controls glass fade-in">
        <label className="toggle">
          <input type="checkbox" checked={mockMode} onChange={(e) => setMockMode(e.target.checked)} />
          MOCK_MODE
        </label>
        <label className="toggle">
          <input
            type="checkbox"
            checked={strictTranscript}
            onChange={(e) => setStrictTranscript(e.target.checked)}
          />
          Strict Transcript
        </label>
        <label className="toggle">
          Agent Mic
          <select value={agentDeviceId} onChange={(e) => setAgentDeviceId(e.target.value)}>
            {audioDevices.map((device, idx) => (
              <option key={device.deviceId} value={device.deviceId}>
                {device.label || `Microphone ${idx + 1}`}
              </option>
            ))}
          </select>
          <AudioLevelMeter label="Agent In" level={agentLevel} />
        </label>
        <label className="toggle">
          Customer Mic
          <select value={customerDeviceId} onChange={(e) => setCustomerDeviceId(e.target.value)}>
            <option value="">None (single track)</option>
            {audioDevices.map((device, idx) => (
              <option key={device.deviceId} value={device.deviceId}>
                {device.label || `Microphone ${idx + 1}`}
              </option>
            ))}
          </select>
          <AudioLevelMeter label="Customer In" level={customerLevel} />
        </label>
        {!started ? (
          <button className="btn-primary" onClick={startCall}><Mic size={16} /> Start Call Assist</button>
        ) : (
          <button className="btn-danger" onClick={stopCall}><PhoneOff size={16} /> Stop Call</button>
        )}
        <button className="btn-soft" onClick={runSttProbe} disabled={sttProbeBusy}>
          {sttProbeBusy ? "Recording 5s..." : "Test STT (5s)"}
        </button>
        <button className="btn-soft" onClick={() => setChatOpen((v) => !v)}><MessageSquareMore size={16} /> Toggle Chat</button>
      </div>
      {(sttProbeText || sttProbeError) && (
        <div className="glass fade-in" style={{ padding: "10px 14px", marginBottom: 14 }}>
          <div className="meta">STT Probe Result</div>
          {sttProbeText ? <div>{sttProbeText}</div> : null}
          {sttProbeError ? <div style={{ color: "#ff8b9b" }}>{sttProbeError}</div> : null}
        </div>
      )}
      {liveSttError ? (
        <div className="glass fade-in" style={{ padding: "10px 14px", marginBottom: 14, color: "#ff8b9b" }}>
          Live STT fallback error: {liveSttError}
        </div>
      ) : null}

      <main className="dashboard-grid">
        <TranscriptPanel transcript={transcript} />
        <EvidencePanel query={retrievalQuery} items={suggestion.sources} latencyMs={retrievalLatencyMs} />
        <SuggestionPanel
          reply={suggestion.reply}
          confidence={suggestion.confidence}
          checkpoint={checkpoint}
        />
      </main>
      <div style={{ marginTop: 14 }}>
        <MetricsPanel metrics={metrics} />
      </div>

      <ChatPanel open={chatOpen} messages={chat} onSend={sendChat} />
      <ReportModal report={report} onClose={() => setReport(null)} />
    </>
  );
}

function AudioLevelMeter({ label, level }: { label: string; level: number }) {
  const pct = Math.max(0, Math.min(100, Math.round(level * 100)));
  return (
    <div className="level-meter-wrap">
      <span className="meta">{label}</span>
      <div className="level-meter">
        <div className="level-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function startLiveSttTranscriptionLoop({
  apiBase,
  deviceId,
  onText,
  onError,
}: {
  apiBase: string;
  deviceId?: string;
  onText: (text: string) => void;
  onError: (message: string) => void;
}): () => void {
  let stopped = false;
  let stream: MediaStream | null = null;
  let context: AudioContext | null = null;
  let analyser: AnalyserNode | null = null;
  let levelData: Uint8Array<ArrayBuffer> | null = null;

  const sleep = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));

  const recordChunk = async (
    targetStream: MediaStream,
  ): Promise<{ blob: Blob; speechRatio: number; peak: number }> => {
    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
    const recorder = new MediaRecorder(targetStream, { mimeType });
    const chunks: BlobPart[] = [];
    let speechTicks = 0;
    let totalTicks = 0;
    let peak = 0;
    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) chunks.push(event.data);
    };
    const interval = window.setInterval(() => {
      if (!analyser || !levelData) return;
      analyser.getByteTimeDomainData(levelData);
      let sum = 0;
      for (let i = 0; i < levelData.length; i += 1) {
        const centered = (levelData[i] - 128) / 128;
        sum += centered * centered;
      }
      const rms = Math.sqrt(sum / levelData.length);
      peak = Math.max(peak, rms);
      totalTicks += 1;
      if (rms >= 0.025) {
        speechTicks += 1;
      }
    }, 50);
    recorder.start();
    await sleep(3600);
    await new Promise<void>((resolve) => {
      recorder.onstop = () => resolve();
      recorder.stop();
    });
    window.clearInterval(interval);
    return {
      blob: new Blob(chunks, { type: "audio/webm" }),
      speechRatio: totalTicks > 0 ? speechTicks / totalTicks : 0,
      peak,
    };
  };

  const run = async () => {
    try {
      const constraints: MediaTrackConstraints = {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      };
      if (deviceId) constraints.deviceId = { exact: deviceId };
      stream = await navigator.mediaDevices.getUserMedia({ audio: constraints });
      context = new AudioContext();
      const source = context.createMediaStreamSource(stream);
      analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      levelData = new Uint8Array(new ArrayBuffer(analyser.fftSize));
    } catch (error) {
      onError(error instanceof Error ? error.message : "Could not access microphone for live STT.");
      return;
    }

    while (!stopped) {
      try {
        const { blob, speechRatio, peak } = await recordChunk(stream);
        if (!blob.size || blob.size < 1200) {
          await sleep(140);
          continue;
        }
        // Skip low-speech chunks to reduce hallucinated text on background noise.
        if (speechRatio < 0.12 && peak < 0.05) {
          await sleep(100);
          continue;
        }
        const form = new FormData();
        form.append("file", blob, "live-stt.webm");
        form.append("language", "en");
        const response = await fetch(`${apiBase}/api/stt/transcribe`, { method: "POST", body: form });
        if (!response.ok) {
          const body = await response.text();
          throw new Error(`HTTP ${response.status}: ${body}`);
        }
        const payload = await response.json();
        const text = String(payload?.text ?? "").trim();
        if (text) onText(text);
        onError("");
      } catch (error) {
        onError(error instanceof Error ? error.message : "Live STT request failed.");
      }
      await sleep(30);
    }
  };

  void run();

  return () => {
    stopped = true;
    stream?.getTracks().forEach((track) => track.stop());
    if (context) {
      void context.close();
    }
  };
}

function sanitizeLiveSttText(text: string): string {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return "";
  const lowered = cleaned.toLowerCase();
  if (lowered === "###" || lowered === "##" || lowered === "#") return "";
  if (lowered.includes("transcribe only clear human speech")) return "";
  if (lowered.includes("ignore fan noise")) return "";
  if (lowered.includes("keyboard sounds")) return "";
  if (lowered.includes("background ambience")) return "";
  return cleaned;
}

function normalizeForCompare(text: string): string {
  return text.toLowerCase().replace(/[^\w\s]/g, "").replace(/\s+/g, " ").trim();
}

function normalizeForDisplay(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

function wordOverlapRatio(a: string, b: string): number {
  const left = new Set(a.split(" ").filter(Boolean));
  const right = new Set(b.split(" ").filter(Boolean));
  if (!left.size || !right.size) return 0;
  let overlap = 0;
  for (const token of left) {
    if (right.has(token)) overlap += 1;
  }
  return overlap / Math.max(left.size, right.size);
}

function isDuplicateOrNearDuplicate(
  candidate: string,
  now: number,
  recent: Array<{ text: string; ts: number }>,
): boolean {
  const norm = normalizeForCompare(candidate);
  for (const item of recent) {
    if (now - item.ts > 30000) continue;
    if (item.text === norm) return true;
    if (wordOverlapRatio(item.text, norm) >= 0.86) return true;
  }
  return false;
}

function isLikelyIncomplete(text: string): boolean {
  const words = text.split(" ").filter(Boolean);
  if (!words.length) return true;
  const endsWithPunctuation = /[.!?]$/.test(text);
  if (endsWithPunctuation) return false;
  if (words.length <= 3) return true;
  const tail = words[words.length - 1].toLowerCase();
  if (["a", "an", "the", "to", "for", "with", "and", "or", "in", "on", "of"].includes(tail)) {
    return true;
  }
  return false;
}

function isLikelyContinuation(previous: string, current: string): boolean {
  const prevNorm = normalizeForCompare(previous);
  const currNorm = normalizeForCompare(current);
  if (!prevNorm || !currNorm) return false;
  if (prevNorm === currNorm) return false;
  if (currNorm.startsWith(prevNorm) || prevNorm.startsWith(currNorm)) return true;
  return wordOverlapRatio(prevNorm, currNorm) < 0.45;
}

function startAudioLevelMonitor(deviceId: string, onLevel: (level: number) => void): () => void {
  if (!deviceId) {
    onLevel(0);
    return () => {};
  }

  let stream: MediaStream | null = null;
  let raf = 0;
  let context: AudioContext | null = null;

  const run = async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          deviceId: { exact: deviceId },
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      context = new AudioContext();
      const source = context.createMediaStreamSource(stream);
      const analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      const data = new Uint8Array(analyser.fftSize);

      const tick = () => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i += 1) {
          const centered = (data[i] - 128) / 128;
          sum += centered * centered;
        }
        const rms = Math.sqrt(sum / data.length);
        onLevel(Math.min(1, rms * 6.0));
        raf = window.requestAnimationFrame(tick);
      };
      tick();
    } catch {
      onLevel(0);
    }
  };

  void run();

  return () => {
    if (raf) window.cancelAnimationFrame(raf);
    onLevel(0);
    stream?.getTracks().forEach((track) => track.stop());
    if (context) {
      void context.close();
    }
  };
}
