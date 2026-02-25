import type { RagSource } from "../../types/events";

type Props = {
  query: string;
  items: RagSource[];
  latencyMs?: number;
};

function matchLabel(distance?: number) {
  if (typeof distance !== "number") return { text: "unknown", tone: "neutral" };
  if (distance <= 0.75) return { text: "strong match", tone: "high" };
  if (distance <= 1.05) return { text: "moderate match", tone: "med" };
  return { text: "weak match", tone: "low" };
}

export function EvidencePanel({ query, items, latencyMs }: Props) {
  return (
    <section className="panel glass fade-in">
      <div className="panel-head">
        <h3>Live Evidence</h3>
      </div>
      <div className="meta">Query: {query || "Waiting for live transcript..."}</div>
      <div className="meta">Distance d lower is better{latencyMs ? ` | ${latencyMs} ms` : ""}</div>

      <div className="source-list">
        {items.length === 0 ? <p className="meta">No evidence yet.</p> : null}
        {items.map((item, idx) => {
          const match = matchLabel(item.distance);
          return (
            <article key={`${item.source}-${idx}`} className="source-item evidence-item">
              <div className="source-title-row">
                <div className="source-title">{item.title}</div>
                <span className="score-pill">d={typeof item.distance === "number" ? item.distance.toFixed(3) : "n/a"}</span>
              </div>
              <div className="evidence-badges">
                {idx === 0 ? <span className="rank-pill">Top match</span> : null}
                <span className={`rank-pill rank-${match.tone}`}>{match.text}</span>
              </div>
              <p>{item.snippet}</p>
              <div className="tags">
                <span>{item.region ?? "US"}</span>
                <span>{item.product ?? "retail"}</span>
                <span>{item.risk_level ?? "med"}</span>
                <span>{item.doc_type ?? "faq"}</span>
              </div>
              <div className="source-meta">{item.source ?? "kb:unknown"} | Score {item.score.toFixed(2)} | {item.confidence}</div>
            </article>
          );
        })}
      </div>
    </section>
  );
}