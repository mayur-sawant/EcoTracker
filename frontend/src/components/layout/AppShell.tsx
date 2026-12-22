import type { ReactNode } from "react";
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
          <span className="connection-status">
            <span className="status-dot" />
            API connection comes next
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