import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import ResearchWorkspace from "./pages/ResearchWorkspace";
import Library from "./pages/Library";
import Icon from "./components/Icon";
import { api } from "./services/api";

const STORAGE_DISPLAY_TARGET_BYTES = 100 * 1024 * 1024;

function formatStorage(bytes) {
  if (bytes >= 1024 * 1024 * 1024) {
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
  }
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }
  if (bytes > 0) return `${(bytes / 1024).toFixed(0)} KB`;
  return "0 MB";
}

export default function App() {
  const { pathname } = useLocation();
  const [papers, setPapers] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [citations, setCitations] = useState([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState("");
  const storageBytes = papers.reduce(
    (total, paper) => total + (Number(paper.size_bytes) || 0),
    0,
  );
  const storagePercent = Math.min(
    (storageBytes / STORAGE_DISPLAY_TARGET_BYTES) * 100,
    100,
  );
  const pageTitle = pathname === "/library"
    ? "Paper Library"
    : pathname === "/workspace"
      ? "Research Workspace"
      : "Dashboard";

  useEffect(() => {
    let active = true;
    setPapers([]);
    setSelectedIds([]);
    setLibraryError("");

    setLibraryLoading(true);
    api.papers()
      .then((response) => {
        if (!Array.isArray(response.papers)) {
          throw new Error("The server returned an invalid paper list.");
        }
        if (active) setPapers(response.papers);
      })
      .catch((error) => {
        if (active) setLibraryError(error.message);
        console.error("Could not load paper library:", error.message);
      })
      .finally(() => {
        if (active) setLibraryLoading(false);
      });

    return () => { active = false; };
  }, []);

  function togglePaper(id) {
    setSelectedIds((ids) => ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
  }

  async function deletePaper(id) {
    try {
      await api.deletePaper(id);
      setPapers((items) => items.filter((paper) => paper.id !== id));
      setSelectedIds((ids) => ids.filter((item) => item !== id));
    } catch (err) {
      console.error(err);
    }
  }

  function uploaded(paper) {
    setPapers((items) => [paper, ...items.filter((item) => item.id !== paper.id)]);
    setSelectedIds((ids) => ids.includes(paper.id) ? ids : [...ids, paper.id]);
    setLibraryError("");
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink to="/" className="brand" aria-label="ResearchIQ home">
          <span className="brand-mark">R</span>
          <span>Research<span>IQ</span></span>
        </NavLink>
        <nav className="main-nav">
          <NavLink to="/" end><Icon name="grid" /><span>Dashboard</span></NavLink>
          <NavLink to="/workspace"><Icon name="chat" /><span>Workspace</span></NavLink>
          <NavLink to="/library"><Icon name="library" /><span>Library</span><b>{papers.length}</b></NavLink>
        </nav>
        <div className="sidebar-footer">
          <div className="usage-row"><span>Storage</span><strong>{formatStorage(storageBytes)}</strong></div>
          <div
            className="usage-bar"
            role="progressbar"
            aria-label="Uploaded PDF storage used"
            aria-valuemin={0}
            aria-valuemax={STORAGE_DISPLAY_TARGET_BYTES}
            aria-valuenow={Math.min(storageBytes, STORAGE_DISPLAY_TARGET_BYTES)}
            title={`${papers.length} papers · ${formatStorage(storageBytes)} used; bar is scaled to 100 MB`}
          >
            <i style={{ width: `${storagePercent}%` }} />
          </div>
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="topbar-kicker">RESEARCH WORKSPACE</span>
            <h1>{pageTitle}</h1>
          </div>
          <div className="topbar-actions">
            <button className="icon-button" aria-label="Search"><Icon name="search" /></button>
          </div>
        </header>
        <Routes>
          <Route path="/" element={
            <Dashboard papers={papers} selectedIds={selectedIds} />
          } />
          <Route path="/workspace" element={
            <ResearchWorkspace papers={papers} selectedIds={selectedIds}
              citations={citations} onCitations={setCitations}
              chatStorageKey="local" />
          } />
          <Route path="/library" element={
            <Library papers={papers} selectedIds={selectedIds}
              onUploaded={uploaded} onToggle={togglePaper} onDelete={deletePaper}
              loading={libraryLoading} error={libraryError} />
          } />
        </Routes>
      </main>
    </div>
  );
}
