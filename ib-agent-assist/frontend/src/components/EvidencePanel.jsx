import React from "react";

function matchLabel(distance) {
  if (typeof distance !== "number") return { text: "unknown", tone: "neutral" };
  if (distance <= 0.85) return { text: "strong match", tone: "high" };
  if (distance <= 1.05) return { text: "moderate match", tone: "med" };
  return { text: "weak match", tone: "low" };
}

export default function EvidencePanel({ query, items }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Live Evidence</h2>
      </div>
      <p className="muted small">Query: {query || "Waiting for transcript..."}</p>
      <p className="muted tiny">Distance `d` is semantic distance (lower is better).</p>
      <div className="evidence-list">
        {items.length === 0 && <p className="muted">No evidence yet. Start typing to retrieve.</p>}
        {items.map((item, index) => {
          const match = matchLabel(item.distance);
          return (
            <article key={item.id} className="card fade-in lift">
              <div className="card-top">
                <h3>{item.title}</h3>
                <span className="score-pill">d={typeof item.distance === "number" ? item.distance.toFixed(3) : "n/a"}</span>
              </div>
              <div className="meta-row">
                {index === 0 && <span className="rank-pill">Top match</span>}
                <span className={`rank-pill rank-${match.tone}`}>{match.text}</span>
              </div>
              <p>{item.snippet}</p>
              <div className="tags">
                <span>{item.region}</span>
                <span>{item.product}</span>
                <span>{item.risk_level}</span>
                <span>{item.doc_type}</span>
              </div>
              <div className="source">{item.source}</div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
