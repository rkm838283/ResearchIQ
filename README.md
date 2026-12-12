# ResearchIQ

ResearchIQ is a local-first research-paper workspace for uploading PDFs, asking grounded questions, comparing papers, and inspecting extracted figures and citations.

Workspace conversations are saved in the configured database and scoped to the signed-in account. With a shared PostgreSQL database, each account's history is available after signing in on another device. Use **New chat** to start a separate conversation, the trash button next to a chat to delete it, or **Clear history** to remove all saved chats after confirmation. Deletion cannot be undone. Older browser-saved conversations are migrated to the account's database history the first time it is loaded.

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

Paper metadata, retrieval chunks, embeddings, PDFs, extracted text, figure images, and chats are stored in the configured database. Supabase Auth manages accounts and sessions; application data is kept in PostgreSQL internal `researchiq_internal` tables and accessed only by the backend using `DATABASE_URL`. Without `DATABASE_URL`, development falls back to a local SQLite database at `backend\data\vector_db\researchiq.sqlite3`; files are BLOBs in that database, not persistent files under `DATA_DIR`. Upload processing uses a temporary directory that is removed when the request completes. `DATA_DIR` is only a filesystem path for the SQLite fallback and migration tools, never a database URL.

Uploads are deduplicated per signed-in user using a SHA-256 hash of the PDF bytes. Re-uploading the same file returns HTTP 409 and leaves the existing paper unchanged. A paper re-exported or modified into different PDF bytes is treated as a different upload.

## Accounts and multi-user mode

### Supabase account setup

1. Create a Supabase project and open **Authentication → Providers → Email**. Enable email/password sign-in and email OTP if you want both login options. Configure the email templates to include the one-time token for code login.
2. In **Authentication → URL Configuration**, set the site URL to your frontend origin and add the local and deployed frontend origins to the redirect URL allowlist (for local Vite development, `http://localhost:5173/**`).
3. Copy the project URL and the public anon/publishable key from the Supabase project API settings. Never put a `service_role` or secret key in the frontend.
4. For local development, create `backend\.env` from `backend\.env.example` and set `SUPABASE_URL`; create `frontend\.env.local` from `frontend\.env.example` and set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`. These values can be the project URL and public anon/publishable key respectively.
5. Restart both servers. The app shows password sign-in, account creation, and email-code sign-in when the frontend Supabase variables are configured. Supabase access tokens are verified by the backend using the project's JWKS endpoint; each authenticated user's papers and chats are scoped by the verified Supabase user ID.

Existing records owned by `local` remain in the database and are not automatically assigned to a Supabase account. To transfer papers and database files, obtain the account UUID from the Supabase Auth users page, then run `python -m app.transfer_local_papers <user-uuid>` from `backend`. Keep `DATABASE_URL` and local `.env` files private. Only the public anon/publishable key belongs in frontend configuration.

To migrate an existing SQLite library, back up both the SQLite database and the contents of `DATA_DIR` first. Set `DATABASE_URL`, then run these commands from `backend` in order:

```powershell
python -m app.migrate_sqlite_to_postgres
python -m app.migrate_files_to_database
```

The first command copies paper records and chunks; the second copies local PDFs, extracted text, and figures into PostgreSQL, verifies each copy, and updates the paper metadata. Neither command deletes the SQLite source or local files by default. After checking the migrated library and making a separate backup, optionally remove only verified source files with `python -m app.migrate_files_to_database --delete-local`. If you need to assign migrated local-only papers to a signed-in user, run `python -m app.transfer_local_papers <user-uuid>` after the file migration; this also re-namespaces their database files for that user.

Uploaded files are stored in the configured database.

## Docker deployment

The Compose setup uses Supabase Auth, PostgreSQL, and Tesseract. Production paper files, chat history, and metadata live in PostgreSQL; the backend has no persistent local data volume:

1. Copy the root `.env.example` to `.env` and set `DATABASE_URL`, `SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, and the public `APP_ORIGIN`.
2. Copy `backend\.env.example` to `backend\.env`; set `GEMINI_API_KEY` if Gemini answers/semantic embeddings are desired.
3. Run `docker compose up --build -d`, then open `http://localhost:8080` (or the configured host).

Authentication is always required for application APIs in production. Production mode disables the interactive API docs. Put the deployment behind HTTPS using the hosting platform's TLS/reverse proxy, set `APP_ORIGIN` to the public frontend origin, and keep both `.env` files out of source control. PostgreSQL revision checks refresh each backend's in-memory index when another instance updates the library. Each instance still loads the full metadata/chunk index into memory, so very large libraries may need a dedicated search/index service.

If upgrading a library created before semantic embeddings were enabled, run `python -m app.reindex_embeddings` from `backend` after configuring Gemini (or without a key to create local hash embeddings). Startup does not make embedding API calls; until reindexed, affected chunks use lexical retrieval and the question response reports that degradation. New uploads are embedded at upload time.

Create a complete database-and-files backup with `python -m app.backup create --output ..\backups\researchiq.zip` from `backend`; the archive contains paper text/chunks and can include private research data, so store it securely and keep it out of source control. Restore with `python -m app.backup restore ..\backups\researchiq.zip`; use `--replace` only when intentionally overwriting existing paper IDs. Schedule backups and test restores for production rather than relying on a one-time archive.

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The frontend is served at `http://127.0.0.1:5173`.

Set `VITE_API_URL` in `frontend/.env.local` if the backend runs elsewhere.
Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in `frontend/.env.local` to enable Supabase sign-in during local development. If they are absent, the frontend runs in local mode and does not provide account-isolated history.
