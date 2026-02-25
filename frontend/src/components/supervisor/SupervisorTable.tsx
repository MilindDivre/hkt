import type { SupervisorCall } from "../../types/api";

export function SupervisorTable({ calls, onOpen }: { calls: SupervisorCall[]; onOpen: (callId: string) => void }) {
  return (
    <section className="panel glass fade-in">
      <h3>Recent Calls</h3>
      <table className="sup-table">
        <thead>
          <tr><th>Call</th><th>QA</th><th>Sentiment</th><th>Risk</th><th>Disposition</th><th></th></tr>
        </thead>
        <tbody>
          {calls.map((call) => (
            <tr key={call.call_id}>
              <td>{call.call_id}</td>
              <td>{call.qa_overall}</td>
              <td>{call.sentiment_outcome}</td>
              <td>{call.risk_level}</td>
              <td>{call.disposition}</td>
              <td><button className="btn-soft" onClick={() => onOpen(call.call_id)}>Open Report</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
