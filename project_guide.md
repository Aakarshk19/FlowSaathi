# FlowSaathi Project Setup and Run Guide

FlowSaathi is a FastAPI application for menstrual health education and cycle tracking. The API also serves the static web app from `frontend/`, so the normal local setup uses one server at `http://localhost:8000`.

## 1. Prerequisites

Choose one database setup:

- **Docker Compose (recommended):** Docker Desktop with Docker Compose. This starts PostgreSQL and the application together.
- **Run the API directly:** Python 3.11 or newer and PostgreSQL 14 or newer. Make sure PostgreSQL is running and create a database/user, or use an existing hosted PostgreSQL database.

For either option, an LLM API key is optional. The app can run with `LLM_PROVIDER=disabled`; registration, cycle tracking, calendar, and other non-AI features remain available. Chat answers require a configured OpenAI or Gemini provider. The first retrieval/chat initialization may download the sentence-transformer model (about 90 MB).

## 2. Get the project and configure environment

Open a terminal in the repository root (the directory containing `compose.yaml` and `.env.example`). Use one virtual environment at the repository root for all Python commands. Create it and install the backend runtime and development dependencies with:

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
.\.venv\Scripts\python.exe backend\scripts\generate_env.py
```

**macOS/Linux:**

```bash
.venv/bin/python -m pip install -e "backend[dev]"
.venv/bin/python backend/scripts/generate_env.py
```

The script creates `.env` in the repository root and refuses to overwrite an existing file. If it already exists, preserve it and edit it directly. Do not commit `.env` or share its secrets.

Open `.env` and check these settings:

- `DATABASE_URL`: leave the example value for the provided Docker Compose database. For a locally installed PostgreSQL, set the username, password, host, port, and database to match your setup.
- `LLM_PROVIDER`: use `disabled`, `openai`, or `gemini`.
- For `openai`, set `OPENAI_API_KEY`; for `gemini`, set `GEMINI_API_KEY`. Keep the matching model variable set to a model available to your account.
- `POSTGRES_PASSWORD`: for local development, change this if desired. If you change it, ensure the matching credentials in `DATABASE_URL` are consistent when running outside Docker. Compose constructs its container URL from `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`.

The example config uses `LLM_PROVIDER=disabled`, so no provider key is needed for the initial startup.

## 3. Start with Docker Compose (recommended)

From the repository root, run:

```powershell
docker compose up --build
```

The same command works in a macOS/Linux shell. Compose waits for PostgreSQL to become healthy before starting the app. The app runs database migrations at startup and serves both the API and web interface on port `8000`.

Open [http://localhost:8000](http://localhost:8000). API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs). To stop the containers, press `Ctrl+C`; then run `docker compose down`. Database and retrieval data are kept in Compose volumes.

## 4. Run the API directly (without Docker)

### 4.1 Start PostgreSQL

Install/start PostgreSQL and create a database and user. The `.env.example` URL expects a database named `flowsaathi` and user `flowsaathi` with password `flowsaathi` on `localhost:5432`. Change `DATABASE_URL` to your actual credentials.

For hosted databases such as Neon or Supabase, use a direct/session connection URL in SQLAlchemy async format, for example:

```text
postgresql+asyncpg://USER:PASSWORD@HOST/DBNAME?ssl=require
```

Set `AUTO_CREATE_DATABASE=false` for hosted databases, which generally do not permit creating databases. Startup migrations remain enabled by default (`AUTO_MIGRATE=true`).

### 4.2 Create a Python environment and install the backend

Run these commands from the repository root. The root `.venv` installs the backend runtime and development/test dependencies from `backend/pyproject.toml`, including `cryptography` required by the environment generator.

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
```

If PowerShell blocks activation, use the root `.venv` Python executable directly for all commands instead of changing the machine execution policy.

**macOS/Linux:**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e "backend[dev]"
```

Installing the backend dependencies also installs PyTorch and Sentence Transformers, which can take time and disk space.

### 4.3 Start the server

From the repository root, run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```

**macOS/Linux:**

```bash
.venv/bin/python -m uvicorn app.main:app --reload --app-dir backend
```

The root `.env` is discovered by the backend configuration. On startup, the application attempts to create the configured PostgreSQL database if needed and applies Alembic migrations when the corresponding `AUTO_CREATE_DATABASE` and `AUTO_MIGRATE` settings are enabled.

Open [http://localhost:8000](http://localhost:8000). Interactive API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs); basic health check is at [http://localhost:8000/healthz](http://localhost:8000/healthz). Stop the development server with `Ctrl+C`.

## 5. Optional: build the local knowledge index

The application can build/load its semantic retrieval index on the first chat use. To initialize it explicitly, from the repository root, run:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m scripts.ingest_knowledge
Pop-Location
```

```bash
(cd backend && ../.venv/bin/python -m scripts.ingest_knowledge)
```

The vector index is stored under `backend/data/chroma` by default, and the embedding model is cached locally. If you add or edit knowledge files, run the ingestion command again.

## 6. Optional: run checks

These commands are available from the repository root after dependencies are installed. Use the same root `.venv` for Python checks.

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests
node frontend/tests/units.test.mjs
```

The macOS/Linux Python equivalent is `.venv/bin/python -m pytest backend/tests`.

## 7. Troubleshooting

- **Database connection refused:** confirm PostgreSQL or the Compose `postgres` service is running, and verify `DATABASE_URL` credentials and port.
- **Database creation permission warning:** the app may be unable to create the database automatically. Create it yourself or set `AUTO_CREATE_DATABASE=false` if it already exists.
- **Port 8000 is occupied:** stop the other service or start Uvicorn on another port, for example `uvicorn app.main:app --reload --port 8001`. Update `FRONTEND_URL`/`CORS_ORIGINS` if your setup needs those origins.
- **Chat says the assistant is not configured:** select `openai` or `gemini` in `.env`, provide the matching API key, and restart the app. Tracking features do not require an LLM key.
- **First chat is slow or fails while downloading a model:** check internet access and available disk space; the local embedding model must be fetched before semantic retrieval can run.
- **Compose cannot read `.env`:** create the root `.env` first using Step 2; Compose requires it for the app service.

## Project components

- `backend/app/`: FastAPI routes, business logic, database integration, and AI/retrieval code.
- `backend/alembic/`: database schema migrations.
- `backend/knowledge/`: Markdown knowledge base used for retrieval.
- `backend/scripts/`: environment generation and knowledge ingestion utilities.
- `frontend/index.html`, `frontend/css/`, `frontend/js/`: static web app served by FastAPI.
- `compose.yaml`: local PostgreSQL and application containers.

`frontend/package.json` also contains Vite/React scripts, but the standard app entrypoint serves the static frontend files above; use the FastAPI setup for the complete application.

