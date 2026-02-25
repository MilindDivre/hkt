import type { ACWReport } from "../types/events";

export function ReportPage({ report }: { report: ACWReport | null }) {
  if (!report) {
    return <section className="panel glass"><h3>No report selected</h3></section>;
  }

  return (
    <section className="panel glass">
      <h2>Report - {report.call_id}</h2>
      <p>{report.summary}</p>
      <p>QA: {report.qa.overall}</p>
    </section>
  );
}
