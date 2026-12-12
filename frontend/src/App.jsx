import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import ResearchWorkspace from "./pages/ResearchWorkspace";
import Library from "./pages/Library";
import Icon from "./components/Icon";
import AuthScreen from "./components/AuthScreen";
import { api } from "./services/api";
import { supabase } from "./services/supabase";

export default function App() {
  const { pathname } = useLocation();
  const [papers, setPapers] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [citations, setCitations] = useState([]);
  const [session, setSession] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState("");
  const [signOutBusy, setSignOutBusy] = useState(false);
  const [authNotice, setAuthNotice] = useState("");
  const accountEmail = session?.user?.email || "Local mode";
  const pageTitle = pathname === "/library"
    ? "Paper Library"
    : pathname === "/workspace"
      ? "Research Workspace"
      : "Dashboard";

  useEffect(() => {
    if (!supabase) {
      setAuthReady(true);
      return undefined;
    }

    let active = true;
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (active) {
        setSession(nextSession);
        setAuthNotice("");
      }
    });
    supabase.auth.getSession()
      .then(({ data, error }) => {
        if (error) throw error;
        if (active) setSession(data.session);
      })
      .catch((error) => {
        if (!active) return;
        setAuthNotice(`Could not restore your Supabase session: ${error.message}`);
        console.error("Could not restore Supabase session:", error);
      })
      .finally(() => {
        if (active) setAuthReady(true);
      });
    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  useEffect(() => {
    let active = true;
    setPapers([]);
    setSelectedIds([]);
    setLibraryError("");

    if (supabase && !session) {
      setLibraryLoading(false);
      return () => { active = false; };
    }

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
  }, [session]);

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

  async function logOut() {
    if (!supabase) return;
    setSignOutBusy(true);
    try {
      const { error } = await supabase.auth.signOut({ scope: "local" });
      if (error) throw error;
    } catch (error) {
      setAuthNotice(`Could not log out: ${error.message}`);
      console.error("Could not sign out from Supabase:", error);
    } finally {
      setSignOutBusy(false);
    }
  }

  if (!authReady) return <main className="auth-page"><p>Checking sign-in...</p></main>;
  if (supabase && !session) return <AuthScreen notice={authNotice} />;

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
          <div className="usage-row"><span>Storage</span><strong>{papers.length} papers</strong></div>
          <div className="usage-bar"><i /></div>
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
            {supabase
              ? <div className="account-actions" aria-label={`Signed in as ${accountEmail}`}>
                <span className="account-email" title={accountEmail}>{accountEmail}</span>
                <button className="secondary-btn" onClick={logOut} disabled={signOutBusy}>
                  {signOutBusy ? "Logging out..." : "Log out"}
                </button>
              </div>
              : <p className="auth-config-notice" role="status">
                Local mode: configure Supabase in frontend and backend settings to enable account sign-in.
              </p>}
          </div>
        </header>
        {authNotice && <p className="auth-error auth-session-error" role="alert">{authNotice}</p>}
        <Routes>
          <Route path="/" element={
            <Dashboard papers={papers} selectedIds={selectedIds} />
          } />
          <Route path="/workspace" element={
            <ResearchWorkspace papers={papers} selectedIds={selectedIds}
              citations={citations} onCitations={setCitations}
              chatStorageKey={session?.user?.id || "local"} />
          } />
          <Route path="/library" element={
            <Library papers={papers} selectedIds={selectedIds}
              onUploaded={uploaded} onToggle={togglePaper} onDelete={deletePaper}
              loading={libraryLoading} error={libraryError}
              showLegacyHint={false} />
          } />
        </Routes>
      </main>
    </div>
  );
}
