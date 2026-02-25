import { Moon, Sun } from "lucide-react";

type Props = {
  theme: "dark" | "light";
  setTheme: (theme: "dark" | "light") => void;
  active: string;
  onNavigate: (route: "console" | "supervisor") => void;
};

export function TopBar({ theme, setTheme, active, onNavigate }: Props) {
  return (
    <header className="topbar glass">
      <div className="brand">Contact Center AI Copilot</div>
      <nav className="topbar-nav">
        <button className={active === "console" ? "tab active" : "tab"} onClick={() => onNavigate("console")}>
          Agent Console
        </button>
        <button className={active === "supervisor" ? "tab active" : "tab"} onClick={() => onNavigate("supervisor")}>
          Supervisor
        </button>
      </nav>
      <button className="icon-btn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
        {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
      </button>
    </header>
  );
}
