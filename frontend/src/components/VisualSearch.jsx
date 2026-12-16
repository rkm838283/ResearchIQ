import { useState } from "react";
import { api } from "../services/api";
import ProtectedImage from "./ProtectedImage";

export default function VisualSearch({ selectedIds }) {
  const [mode, setMode] = useState("text");
  const [text, setText] = useState("");
  const [image, setImage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  function reset() {
    setResult(null);
    setError("");
  }

  async function search(event) {
    event.preventDefault();
    reset();
    setBusy(true);
    try {
      setResult(await api.visualSearch(text.trim(), image, selectedIds));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel visual-search">
      <span className="eyebrow">CLIP · LOCAL SEARCH</span>
      <h2>Visual search</h2>
      <form onSubmit={search}>
        <select aria-label="Search type" disabled={busy} value={mode} onChange={e => {
          reset();
          setMode(e.target.value);
          setImage(null);
        }}>
          <option value="text">Find figures by description</option>
          <option value="image">Find figures and text by image</option>
        </select>
        {mode === "text" ?
          <input aria-label="Figure description" placeholder="e.g. a brain MRI scan" maxLength={500}
            value={text} disabled={busy} onChange={e => { reset(); setText(e.target.value); }} /> :
          <label>JPEG, PNG or WebP · up to 8 MB
            <input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy}
              onChange={e => { reset(); setImage(e.target.files[0] || null); }} />
          </label>}
        <button className="primary-btn" disabled={busy || !(mode === "text" ? text.trim() : image)}>
          {busy ? "Searching…" : "Search papers"}
        </button>
      </form>
      <div role="status">
        {busy && "First search may take a few minutes to load CLIP and index papers."}
        {error}
        {result && <>
          {result.skipped > 0 && <p>Skipped {result.skipped} unreadable or oversized figures.</p>}
          {!result.figures.length && <p>No searchable figures in these papers.</p>}
          {mode === "image" && !result.passages.length && <p>No extracted passages available.</p>}
          {["figures", "passages"].map(group => result[group].length > 0 && (
            <div key={group}>
              <h3>{group === "figures" ? "Closest figures" : "Related passages"}</h3>
              {result[group].map((item, i) => (
                <article key={i}>
                  {item.url && <ProtectedImage src={item.url} alt={item.caption || item.title} />}
                  <strong>{item.title} · p. {item.page}</strong>
                  <div>{item.text || item.caption}</div>
                  <small>Cosine similarity {item.score.toFixed(3)}</small>
                </article>
              ))}
            </div>
          ))}
        </>}
      </div>
    </section>
  );
}
