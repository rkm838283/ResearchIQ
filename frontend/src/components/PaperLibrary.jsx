import { useState } from "react";
import Icon from "./Icon";

export default function PaperLibrary({
  papers,
  selectedIds,
  onToggle,
  onDelete,
  searchable = false,
  loading = false,
  error = "",
  showLegacyHint = false,
}) {
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const visiblePapers = papers.filter((paper) =>
    !normalizedQuery
    || [paper.title, paper.filename, ...(paper.authors || [])]
      .filter(Boolean)
      .some((value) => value.toLowerCase().includes(normalizedQuery))
  );

  return (
    <section className="panel library-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">COLLECTION</span>
          <h2>{searchable ? "All papers" : "Paper Library"}</h2>
        </div>
        <span className="count-badge">{papers.length}</span>
      </div>
      {searchable && papers.length > 0 && (
        <label className="library-search">
          <Icon name="search" size={17} />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search title, filename, or author"
            aria-label="Search papers"
          />
        </label>
      )}
      {loading ? (
        <div className="empty-state" role="status"><p>Loading your papers...</p></div>
      ) : error ? (
        <div className="empty-state" role="alert">
          <p>Could not load your paper library: {error}</p>
        </div>
      ) : papers.length === 0 ? (
        <div className="empty-state">
          <Icon name="library" size={28} />
          <p>Your uploaded papers will appear here.</p>
          {showLegacyHint && (
            <p>
              Papers uploaded before sign-in may still belong to the local profile.
              They must be transferred to this account before they appear here.
            </p>
          )}
        </div>
      ) : visiblePapers.length === 0 ? (
        <div className="empty-state"><p>No papers match “{query}”.</p></div>
      ) : (
        <div className="paper-list">
          {visiblePapers.map((paper) => (
            <article className={`paper-card ${selectedIds.includes(paper.id) ? "selected" : ""}`} key={paper.id}>
              <button className="paper-select" onClick={() => onToggle(paper.id)}>
                <div className="paper-file"><Icon name="file" size={18} /></div>
                <div className="paper-info">
                  <strong>{paper.title}</strong>
                  <span>{paper.page_count} pages · {paper.filename}{paper.ocr_pages ? ` · OCR ${paper.ocr_pages}` : ""}</span>
                </div>
                <span className="checkbox">{selectedIds.includes(paper.id) ? "✓" : ""}</span>
              </button>
              <button className="icon-button delete-button" title="Remove paper"
                onClick={() => onDelete(paper.id)}>×</button>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
