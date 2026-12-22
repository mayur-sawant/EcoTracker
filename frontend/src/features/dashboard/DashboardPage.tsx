import type { PageName } from "../../types/navigation";

type DashboardPageProps = {
  onNavigate: (page: PageName) => void;
};

const metrics = [
  { label: "Total sightings", note: "Recorded observations" },
  { label: "Species recorded", note: "Unique species" },
  { label: "Threatened", note: "VU, EN, or CR" },
  { label: "Open alerts", note: "Awaiting review" },
];

function DashboardPage({ onNavigate }: DashboardPageProps) {
  return (
    <>
      <section className="welcome-card" aria-labelledby="welcome-title">
        <div>
          <p className="eyebrow light">YOUR FIELD JOURNAL</p>
          <h2 id="welcome-title">Every observation can make a difference.</h2>
          <p>
            Identify wildlife, record sightings, and keep conservation activity
            in one place.
          </p>
          <button
            className="light-button"
            onClick={() => onNavigate("Identify")}
          >
            Identify a species <span aria-hidden="true">→</span>
          </button>
        </div>

        <div className="welcome-symbol" aria-hidden="true">
          ✳
        </div>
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
            onClick={() => onNavigate("Sightings")}
          >
            View sightings <span aria-hidden="true">→</span>
          </button>
        </div>

        <div className="empty-state">
          <span className="empty-icon" aria-hidden="true">
            ◎
          </span>
          <h3>Your sightings will appear here</h3>
          <p>Start by identifying a wildlife photo.</p>
        </div>
      </section>
    </>
  );
}

export default DashboardPage;