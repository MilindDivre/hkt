import type { ACWReport } from "../../types/events";

export function ReportModal({ report, onClose }: { report: ACWReport | null; onClose: () => void }) {
  if (!report) return null;
  return (
    <div className="modal-wrap" onClick={onClose}>
      <div className="modal glass" onClick={(e) => e.stopPropagation()}>
        <h2>After Call Work Report</h2>
        <p>{report.summary}</p>
        <div className="report-grid">
          <div><h4>Disposition</h4><p>{report.disposition}</p></div>
          <div><h4>QA Overall</h4><p>{report.qa.overall}</p></div>
          <div><h4>Sentiment</h4><p>{report.sentiment_outcome}</p></div>
          <div><h4>Risk</h4><p>{report.voice_metrics.risk_level}</p></div>
        </div>
        <h4>Action Items</h4>
        <ul>{report.action_items.map((item) => <li key={item}>{item}</li>)}</ul>
        <h4>Coaching</h4>
        <ul>{report.coaching.better_phrases.map((item) => <li key={item}>{item}</li>)}</ul>
      </div>
    </div>
  );
}
