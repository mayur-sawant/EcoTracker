import { useEffect, useState } from "react";
import { acknowledgeAlert, getAlerts, type Alert } from "../../sightings/api";

function AlertsPage() {
  const [items, setItems] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getAlerts().then(setItems).catch((reason: unknown) =>
      setError(reason instanceof Error ? reason.message : "Could not load alerts.")
    ).finally(() => setLoading(false));
  }, []);

  async function acknowledge(id: number) {
    try {
      const updated = await acknowledgeAlert(id);
      setItems((current) => current.map((item) => item.id === id ? updated : item));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update alert.");
    }
  }

  return <section className="activity-card data-page">
    <div className="section-heading"><div><p className="eyebrow">CONSERVATION</p><h2>Alerts</h2></div><span>{items.filter((item) => !item.acknowledged).length} open</span></div>
    {loading && <p className="data-message">Loading alerts…</p>}
    {error && <p className="sightings-error" role="alert">{error}</p>}
    {!loading && !error && items.length === 0 && <p className="data-message">No alerts have been recorded.</p>}
    <div className="data-list">{items.map((alert) => <article className="data-row" key={alert.id}>
      <div><span className={`level-badge level-${alert.level.toLowerCase()}`}>{alert.level}</span><p>{alert.message}</p><small>Sighting #{alert.sighting_id} · {new Date(alert.created_at).toLocaleString()}</small></div>
      {alert.acknowledged ? <span className="verified-label">Acknowledged</span> : <button className="secondary-button" onClick={() => void acknowledge(alert.id)}>Acknowledge</button>}
    </article>)}</div>
  </section>;
}

export default AlertsPage;
