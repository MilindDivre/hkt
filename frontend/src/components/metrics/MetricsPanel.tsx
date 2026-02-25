import type { VoiceMetricsEvent } from "../../types/events";

type Props = {
  metrics: VoiceMetricsEvent | null;
};

export function MetricsPanel({ metrics }: Props) {
  if (!metrics) {
    return <section className="panel glass fade-in"><h3>Voice Metrics</h3><p>Waiting for call metrics...</p></section>;
  }
  return (
    <section className="panel glass fade-in">
      <h3>Sentiment & Risk</h3>
      <div className={`risk ${metrics.risk_level}`}>{metrics.sentiment_label} | risk {metrics.risk_level}</div>
      <div className="metric-grid">
        <div className="metric-card"><span>Silence 30s</span><strong>{metrics.silence_ms_last_30s} ms</strong></div>
        <div className="metric-card"><span>Longest silence</span><strong>{metrics.longest_silence_ms} ms</strong></div>
        <div className="metric-card"><span>Talk ratio</span><strong>A {Math.round(metrics.talk_ratio_agent * 100)}% / C {Math.round(metrics.talk_ratio_customer * 100)}%</strong></div>
        <div className="metric-card"><span>Interruptions</span><strong>{metrics.interruptions_count}</strong></div>
      </div>
    </section>
  );
}
