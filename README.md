# ResearchIQ

ResearchIQ is a local-first research-paper workspace for uploading PDFs, asking grounded questions, comparing papers, and inspecting extracted figures and citations.

Workspace conversations are saved in the configured database under the shared `local` profile. Use **New chat** to start a separate conversation, the trash button next to a chat to delete it, or **Clear history** to remove all saved chats after confirmation. Deletion cannot be undone. Older browser-saved conversations are migrated to the database history the first time it is loaded.

## Structure

The repository follows the supplied `ResearchIQ` layout:

- `backend/`: FastAPI API, extraction, retrieval, and evaluation
- `frontend/`: React and Vite single-page application
- `docs/`: catalogue and architecture documentation

## Backend setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

API documentation is available at `http://127.0.0.1:8000/docs`.

### Citations and references

Choose **Cite & references** on a paper in the library or on a chat citation. Copy an APA or IEEE draft, download BibTeX, or expand the bibliography extracted from the paper. **Open PDF** opens the stored upload in a new tab. Citation links request the cited PDF page in browsers that support page fragments.

New uploads use PDF document properties, XMP and first-page text. Older records use their saved metadata and extracted text. DOI links, arXiv identifiers and explicit paper URLs are taken from the document without external verification. Check generated citations before submitting them. Unusual bylines, multi-column layouts, OCR errors and unnumbered bibliographies can produce incomplete or incorrectly grouped references. Bibliography entries identify works mentioned by the authors and are separate from the pages retrieved to answer a question.

### Visual search

Open **Research workspace → Visual search**. Select papers in the library to limit results, or leave the selection empty to search the whole library.

- **Find figures by description** ranks extracted images using a short English phrase such as "a microscope image of cells".
- **Find figures and text by image** accepts a JPEG, PNG or WebP up to 8 MB and 16 megapixels. It returns similar figures and related passages with source pages. The query image is processed locally and is not saved to the library.

FastEmbed loads the paired Qdrant CLIP ViT-B/32 ONNX models into `DATA_DIR/clip` on first use (roughly 600 MB from Hugging Face). After both downloads, set `HF_HUB_OFFLINE=1` in the server process environment to force offline model loading. No Gemini key is required for visual search.

First search indexes existing and new papers on demand. The first image query also indexes short text spans. Normalized 512-dimensional vectors are cached in the configured database with the paper. These are separate from the embeddings used by chat. Initial indexing can take time on CPU. Each search returns up to six nearest neighbors per category. Similarity scores are rankings, not probabilities. Check the source page, especially for technical diagrams and small labels. CLIP truncates long descriptions at 77 tokens.

Send multipart form data to `POST /api/visual-search` with either `text` or `image`, plus optional repeated `paper_ids` fields. The response contains `figures`, `passages` and a count of `skipped` figures.

### Scanned PDFs (OCR)

OCR uses the Tesseract executable in addition to the Python packages above. On Windows, install Tesseract OCR and either add its install directory to `PATH` or set `TESSERACT_CMD` in `backend\.env` to the full executable path, for example:

```env
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

Restart the backend after installing/configuring it. Pages without selectable text will be rendered and OCR'd; if Tesseract is unavailable, the paper is still saved and the API/UI reports the OCR warning.

### Extraction and persistence

Embedded raster images and vector-drawn figure regions are extracted on upload. Table extraction uses the PDF's table structure when available and OCR for scanned pages; OCR table recovery depends on scan quality and may not preserve complex merged cells or exact layout. OCR text participates in search like selectable PDF text.

Question retrieval uses hybrid semantic and BM25 ranking. With `GEMINI_API_KEY` configured and `EMBEDDING_PROVIDER=gemini`, the backend sends extracted text chunks and question text to Google's Gemini embedding API for semantic retrieval, and sends retrieved passages to Gemini to generate answers. This uses the Gemini API and may incur usage costs. Set `EMBEDDING_PROVIDER=local` to keep embedding requests local; if `GEMINI_API_KEY` remains configured, generated-answer requests still send retrieved passages to Gemini. With no Gemini key, the app uses local hash-based vectors alongside BM25 and returns matching paper sentences as evidence excerpts; it does not pretend those excerpts are a generated synthesis. Neither mode can guarantee correctness when the source PDF is incomplete or extraction quality is poor, so verify claims against the cited page.

Question responses show extracted figures, tables, or charts only when requested. Figure/table numbers, page references, captions, and retrieved pages are used to select assets, and their source pages are included in citations. Graph/chart requests search extracted tables across selected papers; supported numeric data produces a bar chart or a requested line chart. When multiple tables are equally plausible or data is not chartable, the app avoids guessing, shows a matching paper figure if available, and explains how to narrow the request. Evidence diagrams are generated only for explicit diagram/flowchart/draw requests. Arbitrary image generation, optical interpretation of every complex figure, and all chart types are not supported; extraction quality depends on PDF layout and scan quality.

Paper metadata, retrieval chunks, embeddings, PDFs, extracted text, figure images, and chats are stored in the configured database. With Supabase, the backend connects directly to PostgreSQL using `DATABASE_URL`; no Supabase Auth or frontend Supabase key is needed. Without `DATABASE_URL`, development falls back to local SQLite at `backend\data\vector_db\researchiq.sqlite3`. Files are stored as BLOBs in that database, not persistent files under `DATA_DIR`.

Uploads are deduplicated in the shared local profile using a SHA-256 hash of the PDF bytes. Re-uploading the same file returns HTTP 409 and leaves the existing paper unchanged. A paper re-exported or modified into different PDF bytes is treated as a different upload.

## Supabase database setup

In the Supabase dashboard, copy the PostgreSQL connection string and set it as `DATABASE_URL` in `backend\.env`. The backend creates its `researchiq_internal` schema automatically and stores paper metadata, chats, PDFs, extracted text, and figures in the database. Keep this database connection string private. The application uses one shared profile and does not provide account sign-in or per-user isolation.

To migrate an existing SQLite library, back up both the SQLite database and the contents of `DATA_DIR` first. Set `DATABASE_URL`, then run these commands from `backend` in order:

```powershell
python -m app.migrate_sqlite_to_postgres
python -m app.migrate_files_to_database
```

The first command copies paper records and chunks; the second copies local PDFs, extracted text, and figures into PostgreSQL, verifies each copy, and updates the paper metadata. Neither command deletes the SQLite source or local files by default. After checking the migrated library and making a separate backup, optionally remove only verified source files with `python -m app.migrate_files_to_database --delete-local`. If you need to assign migrated local-only papers to a signed-in user, run `python -m app.transfer_local_papers <user-uuid>` after the file migration; this also re-namespaces their database files for that user.

Uploaded files are stored in the configured database.

## Deployment

Deploy the backend as a Python web service and the frontend as a static site. Use a PostgreSQL database (for example, Supabase) so uploaded papers and chats persist across restarts.

**Backend service** (working directory `backend`):

- Install command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set `APP_ENV=production`, `DATABASE_URL`, and `CORS_ORIGINS` to the public frontend origin. Set `GEMINI_API_KEY` if you want Gemini-generated answers; it is optional.
- Install Tesseract on the service if you need OCR for scanned PDFs.

**Frontend static site** (working directory `frontend`):

- Build command: `npm ci && npm run build`
- Publish directory: `dist`
- Set `VITE_API_URL` to the public backend URL before building.

Enable HTTPS for both services. PostgreSQL revision checks refresh each backend's in-memory index when another instance updates the library. Each instance still loads the full metadata/chunk index into memory, so very large libraries may need a dedicated search/index service.

If upgrading a library created before semantic embeddings were enabled, run `python -m app.reindex_embeddings` from `backend` after configuring Gemini (or without a key to create local hash embeddings). Startup does not make embedding API calls; until reindexed, affected chunks use lexical retrieval and the question response reports that degradation. New uploads are embedded at upload time.

Create a complete database-and-files backup with `python -m app.backup create --output ..\backups\researchiq.zip` from `backend`; the archive contains paper text/chunks and can include private research data, so store it securely and keep it out of source control. Restore with `python -m app.backup restore ..\backups\researchiq.zip`; use `--replace` only when intentionally overwriting existing paper IDs. Schedule backups and test restores for production rather than relying on a one-time archive.

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The frontend is served at `http://127.0.0.1:5173`.

Set `VITE_API_URL` in `frontend/.env` if the backend runs elsewhere.
