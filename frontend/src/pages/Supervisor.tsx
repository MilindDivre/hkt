import { useEffect, useState } from "react";

import { SupervisorTable } from "../components/supervisor/SupervisorTable";
import type { ACWReport } from "../types/events";
import type { SupervisorCall } from "../types/api";

const apiBase = (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000";

export function Supervisor({ onOpenReport }: { onOpenReport: (report: ACWReport) => void }) {
  const [calls, setCalls] = useState<SupervisorCall[]>([]);

  useEffect(() => {
    const run = async () => {
      const response = await fetch(`${apiBase}/api/supervisor/calls`);
      const data = await response.json();
      setCalls(data.calls ?? []);
    };
    void run();
  }, []);

  const openReport = async (callId: string) => {
    const response = await fetch(`${apiBase}/api/supervisor/report/${callId}`);
    const report = await response.json();
    if (!report.error) onOpenReport(report);
  };

  return <SupervisorTable calls={calls} onOpen={openReport} />;
}
