import Publication from "./Publication";

export default function CitationViewer({ citations = [], papers = [] }) {
  return (
    <section className="panel citation-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">SOURCE MAP</span>
          <h2>Citations</h2>
        </div>
        <span className="count-badge">{citations.length}</span>
      </div>
      {citations.length === 0 ? (
        <p className="muted-copy">Citations from your latest answer will appear here.</p>
      ) : citations.map((citation, index) => (
        <div className="source-card" key={index}>
          <span>[{citation.source_id || index + 1}]</span>
          <div>
            <strong>{papers.find(p => p.id === citation.paper_id)?.title || citation.title}</strong>
            <small>{[citation.authors?.join("; "), citation.year, citation.journal].filter(Boolean).join(" · ")}</small>
            <Publication id={citation.paper_id} page={citation.page} />
            <small>Page {citation.page}</small>
            {citation.excerpt && <p>{citation.excerpt}</p>}
          </div>
        </div>
      ))}
    </section>
  );
}
