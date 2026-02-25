import { useState } from "react";

import { TopBar } from "../components/layout/TopBar";
import { AgentConsole } from "../pages/AgentConsole";
import { Supervisor } from "../pages/Supervisor";
import type { ACWReport } from "../types/events";

export function App() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [route, setRoute] = useState<"console" | "supervisor">("console");
  const [supervisorReport, setSupervisorReport] = useState<ACWReport | null>(null);

  return (
    <div className="app-shell" data-theme={theme}>
      <TopBar theme={theme} setTheme={setTheme} active={route} onNavigate={setRoute} />
      {route === "console" ? <AgentConsole /> : <Supervisor onOpenReport={setSupervisorReport} />}
      {supervisorReport ? (
        <section className="panel glass fade-in" style={{ marginTop: 16 }}>
          <h3>Supervisor Report Preview</h3>
          <p>{supervisorReport.summary}</p>
          <p>QA overall: {supervisorReport.qa.overall}</p>
        </section>
      ) : null}
    </div>
  );
}
