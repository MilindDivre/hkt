export type TranscriptEvent = {
  type: "transcript.partial" | "transcript.final";
  call_id: string;
  text: string;
  ts_ms: number;
  speaker?: string;
};

export type VoiceMetricsEvent = {
  type: "metrics.voice";
  call_id: string;
  silence_ms_last_30s: number;
  longest_silence_ms: number;
  talk_ratio_agent: number;
  talk_ratio_customer: number;
  interruptions_count: number;
  sentiment_score: number;
  sentiment_label: string;
  risk_level: "low" | "medium" | "high";
  ts_ms: number;
};

export type RagSource = {
  id?: string;
  title: string;
  score: number;
  distance?: number;
  snippet: string;
  confidence: "low" | "medium" | "high";
  doc_type?: string;
  product?: string;
  region?: string;
  risk_level?: string;
  source?: string;
  last_updated?: string;
};

export type RetrievalUpdateEvent = {
  type: "retrieval.update";
  call_id: string;
  query: string;
  items: RagSource[];
  latency_ms?: number;
  ts_ms: number;
};

export type AssistantTokensEvent = {
  type: "assistant.tokens";
  call_id: string;
  text: string;
  ts_ms: number;
};

export type AssistantCheckpointPayload = {
  agent_say: string;
  next_question: string;
  actions: string[];
  compliance_note: string;
  citations: string[];
  alternative_suggestions?: string[];
};

export type AssistantCheckpointEvent = {
  type: "assistant.checkpoint";
  call_id: string;
  payload: AssistantCheckpointPayload;
  ts_ms: number;
};

export type SuggestionEvent = {
  type: "copilot.suggestion";
  call_id: string;
  reply: string;
  confidence: "low" | "medium" | "high";
  sources: RagSource[];
  ts_ms: number;
};

export type ACWReport = {
  type: "acw.report";
  call_id: string;
  summary: string;
  action_items: string[];
  tags: string[];
  disposition: string;
  category: string;
  subcategory: string;
  escalation_flag: boolean;
  sentiment_outcome: string;
  qa: {
    overall: number;
    sections: { name: string; score: number }[];
    strengths: string[];
    improvements: string[];
  };
  coaching: {
    better_phrases: string[];
    missed_actions: string[];
  };
  voice_metrics: {
    silence_ms_last_30s: number;
    longest_silence_ms: number;
    talk_ratio_agent: number;
    talk_ratio_customer: number;
    interruptions_count: number;
    risk_level?: string;
  };
  ts_ms: number;
};

export type CopilotEvent =
  | TranscriptEvent
  | VoiceMetricsEvent
  | SuggestionEvent
  | RetrievalUpdateEvent
  | AssistantTokensEvent
  | AssistantCheckpointEvent
  | ACWReport;
