import { useEffect, useState, type FormEvent } from "react";
import { getSpecies, type Species } from "../../sightings/api";

function SpeciesPage() {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Species[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(search: string) {
    setLoading(true);
    setError(null);
    try { setItems(await getSpecies(search)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not load species."); }
    finally { setLoading(false); }
  }

  useEffect(() => { void load(""); }, []);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void load(query.trim());
  }

  return <section className="activity-card data-page">
    <div className="section-heading"><div><p className="eyebrow">REFERENCE</p><h2>Species registry</h2></div><span>{items.length} results</span></div>
    <form className="species-search" onSubmit={search}><input aria-label="Search species" placeholder="Name, class, or conservation status" value={query} onChange={(event) => setQuery(event.target.value)} /><button className="primary-button">Search</button></form>
    {loading && <p className="data-message">Loading species…</p>}
    {error && <p className="sightings-error" role="alert">{error}</p>}
    {!loading && !error && items.length === 0 && <p className="data-message">No species match that search.</p>}
    <div className="species-grid">{items.map((species) => <article className="species-card" key={species.scientific_name}>
      <span className="sighting-status">{species.status_code} · {species.status}</span><h3>{species.common_name}</h3><p className="sighting-scientific">{species.scientific_name}</p><dl><div><dt>Class</dt><dd>{species.taxonomic_class || "Unknown"}</dd></div><div><dt>Population</dt><dd>{species.population ?? "Not available"}</dd></div></dl>
    </article>)}</div>
  </section>;
}

export default SpeciesPage;
