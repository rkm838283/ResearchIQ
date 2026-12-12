import { useState } from "react";
import { api } from "../services/api";
import Icon from "./Icon";

export default function Comparison({ selectedIds, papers }) {
  const [aspect, setAspect] = useState("methodology");
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);

  async function compare() {
    setBusy(true);
    try {
      const response = await api.compare(selectedIds, aspect);
      setResult(response.comparison);
    } catch (err) {
      setResult(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel comparison-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">SIDE-BY-SIDE</span>
          <h2>Compare Papers</h2>
        </div>
        <Icon name="compare" size={22} />
      </div>
      <div className="comparison-controls">
        <label>
          Compare by
          <select value={aspect} onChange={(event) => setAspect(event.target.value)}>
            <option value="methodology">Methodology</option>
            <option value="results">Results</option>
            <option value="datasets">Datasets</option>
            <option value="limitations">Limitations</option>
          </select>
        </label>
        <button className="primary-btn" onClick={compare} disabled={busy || selectedIds.length < 2}>
          {busy ? "Comparing..." : "Compare"}
        </button>
      </div>
      {selectedIds.length > 0 && (
        <div className="selected-summary">
          {papers.filter((paper) => selectedIds.includes(paper.id)).map((paper) =>
            <span key={paper.id}>{paper.title}</span>
          )}
        </div>
      )}
      {result ? <div className="comparison-result">{result}</div> : (
        <div className="comparison-empty">
          Select at least two papers, then choose an aspect to compare.
        </div>
      )}
    </section>
  );
}
