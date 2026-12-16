import Comparison from "../components/Comparison";
import CitationViewer from "../components/CitationViewer";
import Chat from "../components/Chat";
import VisualSearch from "../components/VisualSearch";

export default function ResearchWorkspace({
  papers,
  selectedIds,
  citations,
  onCitations,
  chatStorageKey = "local",
}) {
  return (
    <div className="workspace-page">
      <div className="page-intro workspace-intro">
        <div>
          <span className="eyebrow">ASK YOUR LIBRARY</span>
          <h2>Research workspace</h2>
          <p>Ask questions about your selected papers or compare them side by side.</p>
        </div>
        <span className="workspace-selection">
          {selectedIds.length ? `${selectedIds.length} papers selected` : `All ${papers.length} papers`}
        </span>
      </div>
      <div className="workspace-grid">
        <div className="workspace-chat">
          <Chat
            key={chatStorageKey}
            papers={papers}
            selectedIds={selectedIds}
            onCitations={onCitations}
            storageKey={chatStorageKey}
          />
        </div>
        <div className="workspace-tools">
          <VisualSearch key={JSON.stringify([selectedIds, papers.map(p => p.id)])} selectedIds={selectedIds} />
          <Comparison selectedIds={selectedIds} papers={papers} />
          <CitationViewer citations={citations} papers={papers} />
        </div>
      </div>
    </div>
  );
}
