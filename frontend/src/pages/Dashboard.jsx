import { Link } from "react-router-dom";
import Icon from "../components/Icon";

export default function Dashboard({ papers, selectedIds }) {
  const totalPages = papers.reduce((total, paper) => total + (paper.page_count || 0), 0);
  const recentPapers = papers.slice(0, 5);

  return (
    <div className="dashboard-overview">
      <section className="overview-hero">
        <div>
          <span className="eyebrow">YOUR RESEARCH HUB</span>
          <h2>Make progress on your research.</h2>
          <p>Organize your papers in the library, then ask questions and compare findings in your workspace.</p>
        </div>
        <Link className="primary-btn overview-cta" to={papers.length ? "/workspace" : "/library"}>
          <Icon name={papers.length ? "chat" : "upload"} size={17} />
          {papers.length ? "Open workspace" : "Add your first paper"}
        </Link>
      </section>

      <section className="overview-stats" aria-label="Library summary">
        <article className="overview-stat">
          <span className="overview-stat-icon"><Icon name="library" /></span>
          <div><strong>{papers.length}</strong><span>papers in library</span></div>
        </article>
        <article className="overview-stat">
          <span className="overview-stat-icon"><Icon name="file" /></span>
          <div><strong>{totalPages.toLocaleString()}</strong><span>pages indexed</span></div>
        </article>
        <article className="overview-stat">
          <span className="overview-stat-icon"><Icon name="chat" /></span>
          <div><strong>{selectedIds.length}</strong><span>papers selected</span></div>
        </article>
      </section>

      <div className="overview-content">
        <section className="panel recent-panel">
          <div className="panel-heading">
            <div><span className="eyebrow">COLLECTION</span><h2>Recent papers</h2></div>
            <Link className="text-link" to="/library">View library</Link>
          </div>
          {recentPapers.length ? (
            <div className="recent-list">
              {recentPapers.map((paper) => (
                <article className="recent-paper" key={paper.id}>
                  <span className="paper-file"><Icon name="file" size={18} /></span>
                  <div className="recent-paper-info">
                    <strong>{paper.title}</strong>
                    <span>{paper.page_count} pages · {paper.filename}</span>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <div className="overview-empty">
              <p>Your library is empty. Add a research PDF to get started.</p>
              <Link className="secondary-btn" to="/library">Go to library</Link>
            </div>
          )}
        </section>

        <section className="panel overview-actions">
          <span className="eyebrow">GET STARTED</span>
          <h2>Choose what to do next</h2>
          <Link to="/library">
            <span className="overview-action-icon"><Icon name="upload" /></span>
            <span><strong>Manage your papers</strong><small>Upload, search, select, or remove papers.</small></span>
            <span className="overview-arrow">→</span>
          </Link>
          <Link to="/workspace">
            <span className="overview-action-icon"><Icon name="chat" /></span>
            <span><strong>Ask and compare</strong><small>Get answers grounded in your selected papers.</small></span>
            <span className="overview-arrow">→</span>
          </Link>
        </section>
      </div>
    </div>
  );
}
