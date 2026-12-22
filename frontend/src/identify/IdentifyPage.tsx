import { useEffect, useState, type FormEvent } from "react";
import { identifyImage, type IdentificationResult } from "./api";
import "./IdentifyPage.css";

function IdentifyPage() {
  const [image, setImage] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [observer, setObserver] = useState("");
  const [notes, setNotes] = useState("");
  const [save, setSave] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<IdentificationResult | null>(null);

  useEffect(() => {
    if (!image) {
      setPreviewUrl(null);
      return;
    }

    const objectUrl = URL.createObjectURL(image);
    setPreviewUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [image]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!image) {
      setError("Choose an image first.");
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await identifyImage(image, {
        observer,
        notes,
        save,
      });

      setResult(response);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Identification failed.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="identify-page">
      <section className="identify-card">
        <div className="identify-intro">
          <p className="eyebrow">SPECIES IDENTIFICATION</p>
          <h2>What did you spot?</h2>
          <p>Choose a wildlife photo and add optional sighting details.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <label className={`upload-box ${previewUrl ? "has-preview" : ""}`}>
            {previewUrl ? (
              <img className="upload-preview" src={previewUrl} alt={`Preview of ${image?.name ?? "selected wildlife photo"}`} />
            ) : (
              <span className="upload-symbol" aria-hidden="true">＋</span>
            )}
            <strong>{image ? "Click to choose a different photo" : "Choose a photo"}</strong>
            <small>{image ? image.name : "JPG, PNG, or WebP · up to 15 MB"}</small>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(event) => {
                setImage(event.target.files?.[0] ?? null);
                setResult(null);
                setError(null);
              }}
            />
          </label>

          {image && (
            <p className="selected-file">
              Selected: <strong>{image.name}</strong>
            </p>
          )}

          <div className="identify-fields">
            <label>
              Observer
              <input
                value={observer}
                onChange={(event) => setObserver(event.target.value)}
                placeholder="Your name (optional)"
              />
            </label>

            <label>
              Field notes
              <textarea
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                placeholder="Behaviour, habitat, or other details"
                rows={3}
              />
            </label>

            <label className="save-option">
              <input
                type="checkbox"
                checked={save}
                onChange={(event) => setSave(event.target.checked)}
              />
              Save this result as a sighting
            </label>
          </div>

          {error && <p className="identify-error" role="alert">{error}</p>}

          <button
            className="primary-button identify-submit"
            type="submit"
            disabled={!image || loading}
          >
            {loading ? "Identifying…" : "Identify species"}
          </button>
        </form>
      </section>

      {result && (
        <section className="identify-result" aria-live="polite">
          {result.identification.is_animal ? (
            <>
              <p className="eyebrow">IDENTIFICATION RESULT</p>
              <div className="result-heading">
                <div>
                  <h2>{result.identification.common_name}</h2>
                  <p className="scientific-name">
                    {result.identification.scientific_name}
                  </p>
                </div>
                <span className="status-badge">
                  {result.conservation.status_code} · {result.conservation.status}
                </span>
              </div>

              <div className="result-facts">
                <div>
                  <small>Confidence</small>
                  <strong>
                    {Math.round(result.identification.confidence * 100)}%
                  </strong>
                </div>
                <div>
                  <small>Class</small>
                  <strong>{result.identification.taxonomic_class}</strong>
                </div>
              </div>

              {result.identification.description && (
                <p className="result-description">
                  {result.identification.description}
                </p>
              )}

              {result.sighting && (
                <p className="result-saved">
                  Saved as sighting #{result.sighting.id}.
                </p>
              )}

              {result.warnings.map((warning) => (
                <p className="result-warnings" key={warning}>{warning}</p>
              ))}
            </>
          ) : (
            <>
              <h2>No animal identified</h2>
              <p>Try a clearer photo where the animal is easier to see.</p>
            </>
          )}
        </section>
      )}
    </div>
  );
}

export default IdentifyPage;
