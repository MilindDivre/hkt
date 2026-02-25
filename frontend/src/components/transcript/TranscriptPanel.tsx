import type { TranscriptEvent } from "../../types/events";

export function TranscriptPanel({ transcript }: { transcript: TranscriptEvent[] }) {
  const deduped = transcript
    .slice(-40)
    .filter((line, idx, arr) => {
      if (idx === 0) return true;
      const prev = arr[idx - 1];
      const sameSpeaker = (prev.speaker ?? "system") === (line.speaker ?? "system");
      const sameText = prev.text.trim().toLowerCase() === line.text.trim().toLowerCase();
      const closeInTime = Math.abs(line.ts_ms - prev.ts_ms) < 30000;
      return !(sameSpeaker && sameText && closeInTime);
    })
    .slice(-20);

  return (
    <section className="panel glass fade-in">
      <h3>Live Transcript</h3>
      <div className="transcript-list">
        {deduped.map((line, idx) => (
          <div key={`${line.ts_ms}-${idx}`} className={`bubble ${line.speaker ?? "system"}`}>
            <span className="meta">{new Date(line.ts_ms).toLocaleTimeString()}</span>
            <span className="meta">{(line.speaker ?? "system").toUpperCase()}</span>
            <p>{line.text}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
