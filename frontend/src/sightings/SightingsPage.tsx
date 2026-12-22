import { useEffect, useState, type FormEvent } from "react";
import { getSightingImage, getSightings, getStats, updateSighting, type Sighting, type Stats } from "./api";
import "./SightingsPage.css";


const PAGE_SIZE = 20;

function formatDate(value: string): string {
  return new Date(value).toLocaleString();
}

function SightingCard({ sighting,
  onReview, }: {  sighting: Sighting;
  onReview: (sighting: Sighting) => void; }) {
  return (
    <article className="sighting-card">
      <div className="sighting-card-heading">
        <div>
          <h3>{sighting.common_name}</h3>
          <p className="sighting-scientific">{sighting.scientific_name}</p>
        </div>
        <span className="sighting-status">
          {sighting.status_code} · {sighting.status}
        </span>
      </div>

      <dl className="sighting-facts">
        <div>
          <dt>Observed</dt>
          <dd>{formatDate(sighting.observed_at)}</dd>
        </div>
        <div>
          <dt>Class</dt>
          <dd>{sighting.taxonomic_class}</dd>
        </div>
        <div>
          <dt>Confidence</dt>
          <dd>{Math.round(sighting.confidence * 100)}%</dd>
        </div>
        <div>
          <dt>Individuals</dt>
          <dd>{sighting.individual_count}</dd>
        </div>
        <div>
          <dt>Observer</dt>
          <dd>{sighting.observer || "Not provided"}</dd>
        </div>
        <div>
          <dt>Review</dt>
          <dd>{sighting.verified ? "Verified" : "Unverified"}</dd>
        </div>
      </dl>
      <button
  className="text-button sighting-review-button"
  type="button"
  onClick={() => onReview(sighting)}
>
  Review record →
</button>
    </article>
  );
}

function SightingEditor({
  sighting,
  onClose,
  onSaved,
}: {
  sighting: Sighting;
  onClose: () => void;
  onSaved: (updated: Sighting) => void;
}) {
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [imageUnavailable, setImageUnavailable] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    getSightingImage(sighting.id)
      .then((image) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(image);
        setImageUrl(objectUrl);
      })
      .catch(() => { if (active) setImageUnavailable(true); });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [sighting.id]);

  const [commonName, setCommonName] = useState(sighting.common_name);
  const [scientificName, setScientificName] = useState(
    sighting.scientific_name,
  );
  const [observer, setObserver] = useState(sighting.observer ?? "");
  const [notes, setNotes] = useState(sighting.notes ?? "");
  const [individualCount, setIndividualCount] = useState(
    sighting.individual_count,
  );
  const [verified, setVerified] = useState(sighting.verified);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);

    try {
      const updated = await updateSighting(sighting.id, {
        common_name: commonName,
        scientific_name: scientificName,
        observer,
        notes,
        individual_count: individualCount,
        verified,
      });

      onSaved(updated);
    } catch (saveError) {
      setError(
        saveError instanceof Error
          ? saveError.message
          : "Could not save this sighting.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="sighting-editor">
      <div className="section-heading">
        <div>
          <p className="eyebrow">REVIEW RECORD</p>
          <h2>Sighting #{sighting.id}</h2>
        </div>
        <button className="text-button" type="button" onClick={onClose}>
          Close
        </button>
      </div>

      {imageUrl ? (
        <img className="sighting-record-image" src={imageUrl} alt={`Uploaded photo for ${sighting.common_name}`} />
      ) : imageUnavailable ? (
        <p className="sighting-image-unavailable">Saved image is unavailable for this record.</p>
      ) : (
        <p className="sighting-image-loading">Loading saved image…</p>
      )}

      <form className="sighting-edit-form" onSubmit={handleSave}>
        <label>
          Common name
          <input
            value={commonName}
            onChange={(event) => setCommonName(event.target.value)}
            required
          />
        </label>

        <label>
          Scientific name
          <input
            value={scientificName}
            onChange={(event) => setScientificName(event.target.value)}
            required
          />
        </label>

        <label>
          Observer
          <input
            value={observer}
            onChange={(event) => setObserver(event.target.value)}
          />
        </label>

        <label>
          Individuals
          <input
            type="number"
            min="0"
            value={individualCount}
            onChange={(event) =>
              setIndividualCount(Number(event.target.value))
            }
          />
        </label>

        <label className="sighting-notes-field">
          Field notes
          <textarea
            rows={3}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </label>

        <label className="save-option">
          <input
            type="checkbox"
            checked={verified}
            onChange={(event) => setVerified(event.target.checked)}
          />
          Verified by a human reviewer
        </label>

        {error && <p className="sightings-error" role="alert">{error}</p>}

        <button className="primary-button" type="submit" disabled={saving}>
          {saving ? "Saving…" : "Save changes"}
        </button>
      </form>
    </section>
  );
}

function SightingsPage() {
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<Sighting[]>([]);
  const [statusDistribution, setStatusDistribution] = useState<Stats["status_distribution"]>([]);
  const [chartError, setChartError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Sighting | null>(null);
  

  useEffect(() => {
    let active = true;

    async function loadSightings() {
      setLoading(true);
      setError(null);

      try {
        const result = await getSightings(query, PAGE_SIZE, page * PAGE_SIZE);

        if (active) {
          setItems(result.items);
          setTotal(result.total);
        }
      } catch (requestError) {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not load sightings.",
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadSightings();

    return () => {
      active = false;
    };
  }, [query, page]);

  useEffect(() => {
    let active = true;
    getStats(query)
      .then((summary) => { if (active) { setStatusDistribution(summary.status_distribution); setChartError(null); } })
      .catch((requestError: unknown) => { if (active) setChartError(requestError instanceof Error ? requestError.message : "Could not load status chart."); });
    return () => { active = false; };
  }, [query]);

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(0);
    setQuery(searchInput.trim());
  }

  function handleSaved(updated: Sighting) {
    setItems((current) =>
      current.map((item) => (item.id === updated.id ? updated : item)),
    );
    setSelected(updated);
  }

  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <section className="sightings-page">
      <div className="sightings-toolbar">
        <form className="sightings-search" onSubmit={handleSearch}>
          <label htmlFor="sighting-search">Search sightings</label>
          <div>
            <input
              id="sighting-search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Species name or notes"
            />
            <button className="primary-button" type="submit">
              Search
            </button>
          </div>
        </form>

        <p className="sightings-count">
          {total} {total === 1 ? "sighting" : "sightings"}
        </p>
      </div>

      <section className="status-chart-card" aria-labelledby="status-chart-title">
        <div className="section-heading">
          <div><p className="eyebrow">CONSERVATION SNAPSHOT</p><h2 id="status-chart-title">Detected species by conservation status</h2></div>
          <span className="status-chart-total">{statusDistribution.reduce((sum, item) => sum + item.sightings, 0)} records</span>
        </div>
        {chartError && <p className="sightings-error" role="alert">{chartError}</p>}
        {!chartError && statusDistribution.length === 0 && <p className="status-chart-empty">No status data is available for these sightings yet.</p>}
        {statusDistribution.length > 0 && <div className="status-chart" role="img" aria-label={statusDistribution.map((item) => `${item.status}: ${item.sightings} sightings`).join("; ")}>
          {statusDistribution.map((item) => {
            const totalStatusSightings = statusDistribution.reduce((sum, entry) => sum + entry.sightings, 0);
            const percent = totalStatusSightings ? (item.sightings / totalStatusSightings) * 100 : 0;
            return <div className="status-chart-row" key={item.code}>
              <div className="status-chart-label"><strong>{item.code}</strong><span>{item.status}</span></div>
              <div className="status-chart-track"><span style={{ width: `${percent}%`, backgroundColor: item.color }} /></div>
              <strong className="status-chart-count">{item.sightings}</strong>
            </div>;
          })}
        </div>}
      </section>

      {loading && <p className="sightings-message">Loading sightings…</p>}

      {!loading && error && (
        <p className="sightings-error" role="alert">{error}</p>
      )}

      {!loading && !error && items.length === 0 && (
        <div className="sightings-empty">
          <h2>No sightings found</h2>
          <p>Identify a photo or try a different search.</p>
        </div>
      )}

      {!loading && !error && items.length > 0 && (
        <>
          <div className="sightings-list">
            {items.map((sighting) => (
              <SightingCard
                key={sighting.id}
                sighting={sighting}
                onReview={setSelected}
              />
            ))}
          </div>

          <nav className="pagination" aria-label="Sighting pages">
            <button
              className="pagination-button"
              onClick={() => setPage((current) => current - 1)}
              disabled={page === 0}
            >
              ← Previous
            </button>

            <span>
              Page {page + 1} of {pageCount}
            </span>

            <button
              className="pagination-button"
              onClick={() => setPage((current) => current + 1)}
              disabled={page + 1 >= pageCount}
            >
              Next →
            </button>
          </nav>
        </>
      )}

      {selected && (
        <SightingEditor
          key={selected.id}
          sighting={selected}
          onClose={() => setSelected(null)}
          onSaved={handleSaved}
        />
      )}
    </section>
  );
}

export default SightingsPage;
