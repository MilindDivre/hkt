import type { RagSource } from "./events";

export type SuggestRequest = {
  channel: "voice" | "chat";
  messages: { role: "customer" | "agent" | "system"; text: string }[];
  call_context: Record<string, unknown>;
};

export type SuggestResponse = {
  reply: string;
  confidence: "low" | "medium" | "high";
  sources: RagSource[];
};

export type SupervisorCall = {
  call_id: string;
  qa_overall: number;
  sentiment_outcome: string;
  risk_level: string;
  disposition: string;
  ts_ms: number;
};
