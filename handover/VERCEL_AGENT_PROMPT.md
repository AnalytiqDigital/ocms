# Agent prompt: deploy OCMS to Vercel

Paste everything below the line into your coding agent, run from the repo root
(`C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a`).

---

You are deploying the OCMS monorepo (`https://github.com/AnalytiqDigital/ocms`, branch `main`)
to Vercel as **two projects from one repo**. The Vercel dashboard currently rejects the import
with "This repository needs a vercel.json to configure its services" because it looks for
`vercel.json` at the repo root, while the real ones live in `backend/vercel.json` and
`frontend/vercel.json`. Do not add a root `vercel.json`; fix it with Root Directory settings.

## Target layout

| Vercel project | Root Directory | Framework | URL |
| --- | --- | --- | --- |
| `ocms-api` | `backend` | FastAPI (auto-detected from `pyproject.toml`) | `https://ocms-api.vercel.app` |
| `ocms-web` | `frontend` | Vite (from `frontend/vercel.json`) | `https://ocms-web.vercel.app` |

The API is one Vercel Function (`app.main:app`, pinned in `backend/pyproject.toml` under
`[tool.vercel.entrypoint]`). The web app is a static SPA. Migrations and seeding run from the
developer's PC, never from Vercel.

## Tasks, in order

1. **Read** `DEPLOYMENT_VERCEL.md` end to end. It is the source of truth; follow it rather than
   improvising. Also read `backend/vercel.json`, `frontend/vercel.json`, `backend/pyproject.toml`,
   `backend/app/core/config.py` (env var names and the `sslmode` → `ssl` rewrite), and
   `backend/tests/test_deployment.py`.

2. **Verify the repo is deploy-ready.** Confirm on `origin/main`:
   - `backend/vercel.json` exists and sets `functions.app/main.py.maxDuration` and `excludeFiles`;
   - `frontend/vercel.json` sets `framework: vite`, `installCommand: npm ci`,
     `buildCommand: npm run build`, `outputDirectory: dist`, the SPA rewrite, and headers;
   - `backend/pyproject.toml` has `[tool.vercel.entrypoint] entrypoint = "app.main:app"`;
   - `backend/requirements.txt` is complete for a clean install (no local-only deps);
   - `frontend/package-lock.json` is committed (needed by `npm ci`).
   Run `cd backend && .venv\Scripts\python.exe -m pytest tests/test_deployment.py -q` and report
   the result. Fix only real breakage; do not restructure the deployment.

3. **Database.** Ask the user for their Neon (or Supabase) connection string. Do not invent one.
   With it, run from `backend/`:
   - `$env:DATABASE_URL = "<uri>"` (PowerShell, this window only)
   - `.venv\Scripts\python.exe -m alembic upgrade head`
   - `.venv\Scripts\python.exe -m alembic current` → expect `0013_ocr_gap_analysis (head)`
   - `.venv\Scripts\python.exe -m scripts.seed_deployment --email <admin email> --password <12+ char password> --first-name <..> --last-name <..> --rank Colonel`
   Never use the shipped dev password `Admin@OCMS2026`. Never print the connection string or
   password back in full.

4. **Create the API project.** Either:
   - **Dashboard (preferred):** tell the user to open <https://vercel.com/new>, import
     `AnalytiqDigital/ocms`, name it `ocms-api`, and set **Root Directory → `backend`**; or
   - **CLI:** `cd backend; npx vercel@latest --prod` with project name `ocms-api`, directory `./`.
   Then set these environment variables for Production, Preview and Development:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | the Neon/Supabase URI |
   | `JWT_SECRET_KEY` | 48+ random chars (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
   | `ENVIRONMENT` | `production` |
   | `CORS_ORIGINS` | `https://ocms-web.vercel.app` (plus any preview origins, comma-separated) |
   | `SESSION_COOKIE_SAMESITE` | `none` |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` |

   Do **not** set `SEED_SUPER_ADMIN_*`. Redeploy after adding variables, then verify
   `https://ocms-api.vercel.app/health` returns `{"status":"ok","database":"connected",...}`.

5. **Create the web project.** Same repo, name `ocms-web`, **Root Directory → `frontend`**,
   framework Vite. Add `VITE_API_BASE_URL = https://ocms-api.vercel.app/api/v1` **before** the
   first deploy (Vite inlines it at build time). Deploy.

6. **Verify end to end.** Open `https://ocms-web.vercel.app`, confirm the login screen renders,
   sign in with the seeded admin, and confirm an authenticated API call succeeds (no CORS or
   cookie errors in the browser console). If login fails, check `CORS_ORIGINS` matches the web
   origin exactly (scheme + host, no trailing slash) and that the API was redeployed.

7. **Report** a table of: project names, root directories, URLs, env vars set, migration revision,
   seed result, and the outcome of each verification step. List anything you could not do
   (e.g. dashboard-only steps the user must click) explicitly.

## Rules

- Do not commit secrets, `.env` files, or the connection string to git.
- Do not add a root `vercel.json`, `api/index.py`, or rewrites for the API — the FastAPI preset
  already routes every path to the ASGI app.
- Do not run migrations or seeds against the local Postgres by accident; always set
  `DATABASE_URL` explicitly for these commands.
- Ask before any destructive action (dropping tables, deleting a Vercel project).
