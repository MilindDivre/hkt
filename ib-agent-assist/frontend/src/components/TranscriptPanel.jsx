import React from "react";

export default function TranscriptPanel({
  status,
  draft,
  finals,
  onDraftChange,
  onSendFinal,
  filters,
  onFilterChange,
}) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Transcript</h2>
        <span className={`status-pill status-${status}`}>{status}</span>
      </div>

      <div className="filters-row">
        <select value={filters.region} onChange={(e) => onFilterChange("region", e.target.value)}>
          <option value="">Region: All</option>
          <option value="IN">IN</option>
          <option value="US">US</option>
          <option value="EU">EU</option>
          <option value="UK">UK</option>
        </select>
        <select value={filters.product} onChange={(e) => onFilterChange("product", e.target.value)}>
          <option value="">Product: All</option>
          <option value="retail">retail</option>
          <option value="wealth">wealth</option>
          <option value="markets">markets</option>
        </select>
      </div>

      <textarea
        className="input-box"
        value={draft}
        onChange={(e) => onDraftChange(e.target.value)}
        placeholder="Type simulated live transcript partials..."
      />
      <button className="btn-primary" onClick={onSendFinal} disabled={!draft.trim()}>
        Send Final
      </button>

      <div className="final-list">
        {finals.length === 0 && <p className="muted">No final transcript lines yet.</p>}
        {finals.map((line, idx) => (
          <div key={`${line}-${idx}`} className="final-item fade-in">
            {line}
          </div>
        ))}
      </div>
    </section>
  );
}