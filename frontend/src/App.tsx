import { useState } from "react";
import "./App.css";

const navigation = [
  { label: "Overview", icon: "◫" },
  { label: "Identify", icon: "⌕" },
  { label: "Sightings", icon: "◎" },
  { label: "Alerts", icon: "△" },
  { label: "Species", icon: "✳" },
];

const pageDescriptions: Record<string, string> = {
  Overview: "A clear view of the wildlife activity you record.",
  Identify: "Turn a wildlife photo into a structured sighting.",
  Sightings: "Review and manage recorded observations.",
  Alerts: "Keep track of sightings that need attention.",
  Species: "Explore species and conservation status.",
};

const metrics = [
  { label: "Total sightings", note: "Recorded observations" },
  { label: "Species recorded", note: "Unique species" },
  { label: "Threatened", note: "VU, EN, or CR" },
  { label: "Open alerts", note: "Awaiting review" },
];

function App() {
  const [activePage, setActivePage] = useState("Overview");

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="EcoTracker home">
          <span className="brand-mark" aria-hidden="true">E</span>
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
              onClick={() => setActivePage(item.label)}
              aria-current={activePage === item.label ? "page" : undefined}
            >
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>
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
              <p className="page-description">{pageDescriptions[activePage]}</p>
            </div>

            <button
              className="primary-button"
              onClick={() => setActivePage("Identify")}
            >
              <span aria-hidden="true">＋</span>
              New sighting
            </button>
          </div>

          <section className="welcome-card" aria-labelledby="welcome-title">
            <div>
              <p className="eyebrow light">YOUR FIELD JOURNAL</p>
              <h2 id="welcome-title">Every observation can make a difference.</h2>
              <p>
                Identify wildlife, record sightings, and keep conservation
                activity in one place.
              </p>
              <button
                className="light-button"
                onClick={() => setActivePage("Identify")}
              >
                Identify a species <span aria-hidden="true">→</span>
              </button>
            </div>
            <div className="welcome-symbol" aria-hidden="true">✳</div>
          </section>

          <section className="metrics-grid" aria-label="Sighting summary">
            {metrics.map((metric) => (
              <article className="metric-card" key={metric.label}>
                <p>{metric.label}</p>
                <strong className="metric-value">—</strong>
                <small>{metric.note}</small>
              </article>
            ))}
          </section>

          <section className="activity-card">
            <div className="section-heading">
              <div>
                <p className="eyebrow">FIELD ACTIVITY</p>
                <h2>Recent sightings</h2>
              </div>
              <button
                className="text-button"
                onClick={() => setActivePage("Sightings")}
              >
                View sightings <span aria-hidden="true">→</span>
              </button>
            </div>

            <div className="empty-state">
              <span className="empty-icon" aria-hidden="true">◎</span>
              <h3>Your sightings will appear here</h3>
              <p>Start by identifying a wildlife photo.</p>
            </div>
          </section>
        </section>
      </main>
    </div>
  );
}

export default App;