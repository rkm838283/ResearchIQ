import { Link } from "react-router-dom";
import PaperLibrary from "../components/PaperLibrary";
import Upload from "../components/Upload";

export default function Library({
  papers,
  selectedIds,
  onUploaded,
  onToggle,
  onDelete,
  loading,
  error,
  showLegacyHint,
}) {
  return (
    <div className="library-page">
      <div className="page-intro">
        <div>
          <span className="eyebrow">YOUR COLLECTION</span>
          <h2>Manage your research papers</h2>
          <p>Upload PDFs and choose which papers you want to use in your workspace.</p>
        </div>
        <Link className="primary-btn" to="/workspace">Go to workspace</Link>
      </div>
      <div className="library-layout">
        <div className="library-upload">
          <Upload onUploaded={onUploaded} disabled={loading} />
          <div className="library-tip">
            <strong>{selectedIds.length} selected for research</strong>
            <span>Select papers from the list to include them in workspace questions and comparisons.</span>
          </div>
        </div>
        <PaperLibrary
          papers={papers}
          selectedIds={selectedIds}
          onToggle={onToggle}
          onDelete={onDelete}
          searchable
          loading={loading}
          error={error}
          showLegacyHint={showLegacyHint}
        />
      </div>
    </div>
  );
}
