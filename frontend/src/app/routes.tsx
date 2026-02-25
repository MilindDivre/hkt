export type AppRoute = "console" | "supervisor" | "report";

export const routes: { id: AppRoute; label: string }[] = [
  { id: "console", label: "Agent Console" },
  { id: "supervisor", label: "Supervisor" },
];
