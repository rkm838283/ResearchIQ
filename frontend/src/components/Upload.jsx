import { useRef, useState } from "react";
import { api } from "../services/api";
import Icon from "./Icon";

export default function Upload({ onUploaded, disabled = false }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [errors, setErrors] = useState([]);

  async function upload(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length || busy || disabled) return;

    setBusy(true);
    setErrors([]);
    setProgress("");
    const pdfFiles = files.filter((file) => file.name.toLowerCase().endsWith(".pdf"));
    const failures = files
      .filter((file) => !file.name.toLowerCase().endsWith(".pdf"))
      .map((file) => `${file.name}: only PDF files are accepted.`);

    try {
      for (const [index, file] of pdfFiles.entries()) {
        setProgress(`Uploading ${index + 1} of ${pdfFiles.length}: ${file.name}`);
        try {
          const result = await api.upload(file);
          onUploaded(result.paper);
        } catch (err) {
          failures.push(`${file.name}: ${err.message}`);
        }
      }
      setErrors(failures);
    } finally {
      setBusy(false);
      setProgress("");
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <section
      className={`upload-zone ${dragging ? "dragging" : ""}`}
      onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        upload(event.dataTransfer.files);
      }}
    >
      <div className="upload-icon"><Icon name="upload" size={25} /></div>
      <h3>{busy ? "Processing..." : "Upload research papers"}</h3>
      <p>Drag and drop one or more PDF files here, or browse</p>
      <button type="button" className="secondary-btn" onClick={() => inputRef.current?.click()} disabled={busy || disabled}>
        Choose PDFs
      </button>
      <input ref={inputRef} type="file" accept=".pdf" hidden
        multiple
        disabled={busy || disabled}
        onChange={(event) => upload(event.target.files)} />
      {progress && <p role="status">{progress}</p>}
      {errors.map((error, index) => (
        <p className="form-error" role="alert" key={`${index}-${error}`}>{error}</p>
      ))}
    </section>
  );
}
