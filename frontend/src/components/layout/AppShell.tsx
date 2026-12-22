import { useEffect, useState, type ReactNode } from "react";
import { checkApiHealth } from "../../lib/api/client";
import type { PageName } from "../../types/navigation";

type AppShellProps = {
  activePage: PageName;
  description: string;
  onNavigate: (page: PageName) => void;
  children: ReactNode;
};

const navigation: { label: PageName; icon: string }[] = [
  { label: "Overview", icon: "◫" },
  { label: "Identify", icon: "⌕" },
  { label: "Sightings", icon: "◎" },
  { label: "Alerts", icon: "△" },
  { label: "Species", icon: "✳" },
];

function AppShell({
  activePage,
  description,
  onNavigate,
  children,
}: AppShellProps) {
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    const refresh = () => { void checkApiHealth().then((online) => { if (active) setApiOnline(online); }); };
    refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="EcoTracker home">
          <span className="brand-mark" aria-hidden="true">
            E
          </span>
          <span>
            <strong>EcoTracker</strong>
            <small>Wildlife field journal</small>
          </span>
        </a>

        <div className="nav-heading">WORKSPACE</div>

        <nav className="primary-nav" aria-label="Main navigation">
          {navigation.map((item) => (
            <button
              className={`nav-item ${activePage === item.label ? "active" : ""}`}
              key={item.label}
              onClick={() => onNavigate(item.label)}
              aria-current={activePage === item.label ? "page" : undefined}
            >
              <span className="nav-icon" aria-hidden="true">
                {item.icon}
              </span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-note">
          <span className="status-dot" />
          <span>
            <strong>Field data, together</strong>
            <small>Your conservation workspace</small>
          </span>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <span className="breadcrumb">Workspace / {activePage}</span>
          <span className={`connection-status ${apiOnline === true ? "is-online" : apiOnline === false ? "is-offline" : ""}`}>
            <span className="status-dot" />
            {apiOnline === true ? "API connected" : apiOnline === false ? "API unavailable" : "Connecting to API…"}
          </span>
        </header>

        <section className="page-content">
          <div className="page-heading">
            <div>
              <p className="eyebrow">FIELD JOURNAL</p>
              <h1>{activePage}</h1>
              <p className="page-description">{description}</p>
            </div>

            <button
              className="primary-button"
              onClick={() => onNavigate("Identify")}
            >
              <span aria-hidden="true">＋</span>
              New sighting
            </button>
          </div>

          {children}
        </section>
      </main>
    </div>
  );
}

export default AppShell;
