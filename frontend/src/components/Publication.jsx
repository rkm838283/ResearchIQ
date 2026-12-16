import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api, API_URL } from "../services/api";

function Source({ id, page }) {
  return <a target="_blank" rel="noopener noreferrer"
    href={`${API_URL}/api/papers/${encodeURIComponent(id)}/pdf#page=${Number(page) || 1}`}>
    {page ? `Open PDF · p. ${page}` : "Open PDF"}
  </a>;
}

export default function Publication({ id, page }) {
  const dialog = useRef(null);
  const [info, setInfo] = useState(null);
  const [status, setStatus] = useState("");
  const [style, setStyle] = useState("apa");

  async function show() {
    dialog.current.showModal();
    setStatus("");
    if (info) return;
    try {
      setInfo(await api.bibliography(id));
    } catch (error) {
      setStatus(error.message);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(info[style]);
      setStatus("Copied");
    } catch {
      setStatus("Select the citation above and copy it manually.");
    }
  }

  if (!id) return null;
  return (
    <footer className="publication-actions">
      <Source id={id} page={page} />
      <button type="button" onClick={show}>Cite &amp; references</button>
      {createPortal(
        <dialog ref={dialog} className="publication-dialog" aria-label="Citation and references">
          <button className="close-publication" onClick={() => dialog.current.close()}>Close</button>
          <span className="eyebrow">PUBLICATION DETAILS</span>
          {!info && !status && <p>Reading paper…</p>}
          {info && <>
            <h2>{info.title}</h2>
            <p>{info.authors.join("; ") || "Authors unknown"} · {info.year || "Year unknown"}</p>
            <p>Journal · {info.journal || "Unknown"}<br />Publisher · {info.publisher || "Unknown"}</p>
            <Source id={id} page={page} />
            {/^https?:\/\//i.test(info.url) && <p><a href={info.url} target="_blank" rel="noopener noreferrer">
              {info.doi ? `DOI · ${info.doi}` : info.url} ↗
            </a></p>}
            <p>Check these drafts against the PDF. Extraction can miss or misread publication details.</p>
            <select aria-label="Citation format" value={style} onChange={e => {setStyle(e.target.value); setStatus("");}}>
              <option value="apa">APA</option><option value="ieee">IEEE</option><option value="bibtex">BibTeX</option>
            </select>
            <pre>{info[style]}</pre>
            <button onClick={copy}>Copy citation</button>{" "}
            <a download={`reference-${id}.bib`} href={`data:application/x-bibtex;charset=utf-8,${encodeURIComponent(info.bibtex)}`}>Download .bib</a>
          </>}
          <p role="status">{status}</p>
          {info && <details>
            <summary>References cited in the PDF ({info.references.length})</summary>
            <p>Extracted from the paper’s bibliography. These works have not been independently verified.</p>
            {!info.references.length && <p>No reference section detected in the extracted text.</p>}
            {info.references.map((r, i) => <article key={i}>
              <p>{r.text}</p>
              <Source id={id} page={r.page} />{" "}
              {r.doi && <a href={`https://doi.org/${r.doi}`} target="_blank" rel="noopener noreferrer">Open DOI ↗</a>}
            </article>)}
          </details>}
        </dialog>, document.body)}
    </footer>
  );
}
