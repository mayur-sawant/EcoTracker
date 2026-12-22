import { useEffect, useState } from "react";
import type { PageName } from "../../types/navigation";
import { getSightings, getStats, type Sighting, type Stats } from "../../sightings/api";

type DashboardPageProps = { onNavigate: (page: PageName) => void };

function DashboardPage({ onNavigate }: DashboardPageProps) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [recent, setRecent] = useState<Sighting[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getStats(), getSightings("", 5, 0)])
      .then(([summary, sightings]) => { setStats(summary); setRecent(sightings.items); })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load dashboard data."));
  }, []);

  const metrics = [
    { label: "Total sightings", value: stats?.total_sightings, note: "Recorded observations" },
    { label: "Species recorded", value: stats?.species_richness, note: "Unique species" },
    { label: "Threatened", value: stats?.threatened_sightings, note: "VU, EN, or CR sightings" },
    { label: "Open alerts", value: stats?.open_alerts, note: "Awaiting review" },
  ];

  return <>
    <section className="welcome-card" aria-labelledby="welcome-title">
      <div><p className="eyebrow light">YOUR FIELD JOURNAL</p><h2 id="welcome-title">Every observation can make a difference.</h2><p>Identify wildlife, record sightings, and keep conservation activity in one place.</p><button className="light-button" onClick={() => onNavigate("Identify")}>Identify a species <span aria-hidden="true">→</span></button></div>
      <div className="welcome-symbol" aria-hidden="true">✳</div>
    </section>

    <section className="metrics-grid" aria-label="Sighting summary">{metrics.map((metric) => <article className="metric-card" key={metric.label}><p>{metric.label}</p><strong className="metric-value">{metric.value ?? "—"}</strong><small>{metric.note}</small></article>)}</section>
    {error && <p className="sightings-error" role="alert">{error}</p>}

    <section className="activity-card">
      <div className="section-heading"><div><p className="eyebrow">FIELD ACTIVITY</p><h2>Recent sightings</h2></div><button className="text-button" onClick={() => onNavigate("Sightings")}>View sightings →</button></div>
      {recent.length === 0 ? <div className="empty-state"><span className="empty-icon" aria-hidden="true">◎</span><h3>Your sightings will appear here</h3><p>Start by identifying a wildlife photo.</p></div> : <div className="dashboard-recent">{recent.map((item) => <button className="recent-row" key={item.id} onClick={() => onNavigate("Sightings")}><span><strong>{item.common_name}</strong><small><i>{item.scientific_name}</i> · {new Date(item.observed_at).toLocaleDateString()}</small></span><span className="sighting-status">{item.status_code} · {item.status}</span></button>)}</div>}
    </section>
  </>;
}

export default DashboardPage;
