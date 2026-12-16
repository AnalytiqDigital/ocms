# Deploying OCMS to Vercel for initial testing

Two Vercel projects, one managed Postgres database:

```
Browser
  │
  ├── https://ocms-web.vercel.app      → frontend/   (Vite + React, static)
  │        fetch → VITE_API_BASE_URL
  │
  └── https://ocms-api.vercel.app      → backend/    (FastAPI as one Vercel Function)
           asyncpg → DATABASE_URL
                        │
                        └── Neon / Supabase Postgres (cloud)
```

Migrations and seeding run **from your PC**, not from Vercel. The deployed API only
reads and writes data; it never creates tables.

Every command below is PowerShell and assumes you start in the repository folder
(`C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a`).

---

## 0. What you need

| Item | Why |
| --- | --- |
| A Vercel account (Hobby is enough) | Hosts both projects |
| Node.js 20+ | Runs the `vercel` CLI through `npx` |
| Python 3.12 venv at `backend\.venv` | Runs migrations and the seed script |
| A free Neon or Supabase project | Postgres with an external connection string |

The code lives at <https://github.com/AnalytiqDigital/ocms> (private). Section 4
covers both routes: importing the GitHub repo from the Vercel dashboard, or
uploading the folder with the CLI. The dashboard route is the one that keeps
redeploying itself whenever `main` is pushed.

---

## 1. Create the cloud database (Neon)

1. Sign in at <https://neon.com> → **New Project**.
2. Pick the region closest to your testers (for Nigeria: `eu-central-1` / Frankfurt).
3. Name the database `ocms`.
4. Copy the **connection string** from the dashboard. It looks like:

```text
postgresql://ocms_owner:AbC123@ep-cool-db-123456.eu-central-1.aws.neon.tech/ocms?sslmode=require
```

Neon free tier suspends an inactive project after a few minutes; the first request
after a nap wakes it up (one slow request, then normal).

**Supabase alternative.** Project → Settings → Database → Connection string →
URI. Use the session pooler on port `5432`:

```text
postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
```

Free Supabase projects pause after 7 days of inactivity and must be resumed from the
dashboard.

> `?sslmode=require` is fine to paste as-is. `app/core/config.py` rewrites it to
> asyncpg's `?ssl=require`; asyncpg does not accept the libpq spelling.

---

## 2. Create the tables (Alembic, from your PC)

Open a **new** PowerShell window, because the next command sets an environment
variable for this window only:

```powershell
$env:DATABASE_URL = "postgresql://ocms_owner:AbC123@ep-cool-db-123456.eu-central-1.aws.neon.tech/ocms?sslmode=require"
cd C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a\backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m alembic current
```

What each line does:

- `$env:DATABASE_URL = "..."` — sets the target database for this window. It
  overrides `backend\.env`, so local development is untouched.
- `-m alembic upgrade head` — applies every migration, `0001`→`0015`, in order.
- `-m alembic current` — prints the revision now installed; expect `0015_system_settings (head)`.

If this fails, nothing else will work: check that the host is reachable and the
password has no unescaped `@` or `?` (URL-encode those as `%40` / `%3F`).

---

## 3. Seed reference data and the first Super Admin (from your PC)

Still in the same window:

```powershell
cd C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a\backend
.venv\Scripts\python.exe -m scripts.seed_deployment `
  --email "ocms.admin@example.org" `
  --password "Choose-A-Unique-Passphrase-2026" `
  --first-name "Amaka" --last-name "Obi" --rank "Colonel"
```

The script prints the host it is about to write to, then a summary. It seeds, in one
idempotent transaction:

- 7 system roles and the permission catalogue,
- Nigerian Army ranks, corps, departments, units, and officer types,
- course categories and the legacy course catalogue,
- the initial persisted Settings record, without overwriting existing Settings,
- one active Super Admin holding every permission.

Safety rules built into the script (PT-8.03):

- it refuses the shipped development password `Admin@OCMS2026` unless you pass
  `--allow-default-password`,
- it refuses passwords shorter than 12 characters,
- it stops before opening a connection if the e-mail is malformed.

Re-running it is safe: existing rows are updated, and the Super Admin is only
created once. Omit `--password` and set `SEED_SUPER_ADMIN_PASSWORD` instead if you
would rather keep it out of shell history.

After changing built-in role permissions in code, rerun this seed against the
deployed database so existing system roles receive the updated permissions.
Existing administrator accounts and passwords are not changed.

The Settings workspace stores organization details and feedback defaults in the
database. The business timezone and SMTP connection details remain deployment
environment variables. For SMTP, set `SMTP_HOST`, `SMTP_FROM_EMAIL`, and the
appropriate port/security mode; add `SMTP_USERNAME` and `SMTP_PASSWORD` when
your mail provider requires authentication. Never paste SMTP credentials into
the application UI. Redeploy after changing Vercel environment variables.

Close this PowerShell window when you are done, so a later `uvicorn` run cannot
accidentally point at the cloud database.

### Moving existing local records

The deployment seed is bootstrap data only: it creates reference data, the
course catalogue, roles, and the first administrator. It does not copy local
officers, nominations, assignments, attendance, or course history. Those records
are not included as export files in this repository, and GitHub is not a data
store. Do not commit database dumps or credentials.

For new activity, completing an attendance record now synchronizes the
officer's eligibility course history. A verified course grade takes precedence:
passing grades count as completed, while fail/incomplete grades do not. A
nomination by itself never satisfies a course prerequisite.

An exact migration needs an export from the database currently used by localhost
and a confirmed cloud database target. If the cloud database already contains
seeded rows, do not restore a full dump over it; first plan a mapping-aware
import and verify related IDs and row counts.

### Synthetic demo officers and course history

To showcase officer profiles, previous course history, and nomination and
attendance workflows without importing or editing real officer records, use the
demo loader from the `backend` folder while `DATABASE_URL` still points to Neon:

```powershell
.venv\Scripts\python.exe -m scripts.seed_demo_history --actor-email "admin@ocms.lan"
```

The default is a dry run. Review its plan before explicitly applying it:

```powershell
.venv\Scripts\python.exe -m scripts.seed_demo_history `
  --actor-email "admin@ocms.lan" --apply --confirm-production
```

The loader creates four clearly synthetic `DEMO-OCMS-*` officers, prior course
history, and submitted, approved, rejected, and completed nomination scenarios.
It requires an active Super Admin and refuses writes unless the database host is
Neon. It uses one transaction and will not alter existing officers. Re-running
after a complete load is a no-op; if it finds an incomplete or conflicting demo
set, it stops without writing. Find the examples by service number in Officers,
then open each profile's course history.

---

## 4. Deploy the API

### Single multi-service Vercel project

The repository root `vercel.json` configures the `web` and `api` services for
Vercel's multi-service project import. Import the repository from its root and
select the multi-service project option. The root rewrites route `/api/*` to
FastAPI and other paths to the Vite frontend; this preserves the frontend's
default `/api/v1` API URL. The web service rewrites client-side routes such as
`/login` to `index.html`, so refreshing a deep link loads the SPA. `/api/health`
maps to FastAPI's `/health` endpoint and checks cloud database connectivity.
Set the API environment variables listed below on the Vercel project before
deploying. Database migrations and initial seeding still run from your PC as
described above.

The Celery worker is not included: it is a persistent process and requires
Redis, so run it on a worker/container host. If multi-service projects are not
available for your Vercel account, use the separate-project setup below.

### Separate Vercel projects

Use this setup if you prefer separate API and frontend projects or multi-service
projects are unavailable on your account.

**Route A — import the GitHub repository (recommended).** Push-triggered
redeploys, no CLI login, no uploads from this PC.

1. Open <https://vercel.com/new> → **Import Git Repository** →
   `AnalytiqDigital/ocms`. It is private, so Vercel asks to install its GitHub app
   on that one repository; approve it.
2. Project name: `ocms-api`.
3. **Root Directory → Edit → `backend`.** This is the setting people miss: without
   it Vercel sees a monorepo root, finds no Python entrypoint, and the build fails.
4. Framework Preset: Vercel detects FastAPI from `pyproject.toml`. Leave the build
   and install commands empty — `requirements.txt` and
   `[tool.vercel].entrypoint` are read automatically.
5. **Deploy**, then add the environment variables from the table below, then
   redeploy so they take effect.
6. Later pushes to `main` that touch `backend/` redeploy this project on their own.

**Route B — upload the folder with the CLI** (no GitHub needed):

```powershell
cd C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a\backend
npx vercel@latest login
npx vercel@latest --prod
```

Prompts and answers:

| Prompt | Answer |
| --- | --- |
| Set up and deploy? | `Y` |
| Which scope? | your personal account |
| Link to existing project? | `N` |
| Project name | `ocms-api` |
| In which directory is your code located? | `./` (the backend folder) |
| Want to modify these settings? | `N` |

The project name decides the URL: `ocms-api` → `https://ocms-api.vercel.app`.

Then add the runtime environment variables. Dashboard route:
**Project → Settings → Environment Variables → Add** (tick Production, Preview,
Development):

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | the Neon/Supabase URI from step 1 |
| `JWT_SECRET_KEY` | 48+ random characters — generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ENVIRONMENT` | `production` |
| `CORS_ORIGINS` | `https://ocms-web.vercel.app` (your frontend URL from step 5) |
| `PUBLIC_BASE_URL` | `https://ocms-web.vercel.app` (used in public feedback links) |
| `SESSION_COOKIE_SAMESITE` | `none` — required only when the two projects are separate sites |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` (raise to `480` if testers keep getting signed out) |

CLI equivalent for one variable:

```powershell
npx vercel@latest env add DATABASE_URL production
```

Environment variables are baked into a deployment, so redeploy after any change:

```powershell
npx vercel@latest --prod
```

Do **not** put `SEED_SUPER_ADMIN_*` here. Seeding happens in step 3 from your PC;
the deployed function never needs those values.

### Why `api/index.py` is not part of this deployment

The brief asked for the classic `api/index.py` + `rewrites` layout. That pattern is
only used when Vercel does **not** detect a Python framework: the docs state that a
framework preset takes precedence, and files under `/api` then stop becoming
separate functions. Because `backend/pyproject.toml` declares FastAPI and
`app/main.py` exposes `app`, Vercel's FastAPI preset takes over and routes **every**
path (`/`, `/health`, `/docs`, `/api/v1/...`) to the ASGI app with the original path
intact.

The entrypoint is pinned explicitly instead, which is what the preset reads:

```toml
[tool.vercel.entrypoint]        # in backend/pyproject.toml
entrypoint = "app.main:app"
```

No rewrites are needed, and adding `api/index.py` alongside `app/main.py` would
create a second, ignored entrypoint that only confuses the next maintainer.

---

## 5. Deploy the web app

**Route A — dashboard.** Same repository, a second project: <https://vercel.com/new>
→ `AnalytiqDigital/ocms` → project name `ocms-web` → **Root Directory `frontend`** →
Framework Preset `Vite` (detected) → add `VITE_API_BASE_URL` **before** the first
deploy → **Deploy**. Pushes that touch `frontend/` redeploy it automatically.

**Route B — CLI:**

```powershell
cd C:\Users\emman\Documents\Qoder\2026-11-11\11a6467a\frontend
npx vercel@latest --prod
```

| Prompt | Answer |
| --- | --- |
| Project name | `ocms-web` |
| In which directory is your code located? | `./` |
| Want to modify these settings? | `N` |

`frontend/vercel.json` already sets the framework (`vite`), the build
(`npm run build`), the output directory (`dist`), the SPA fallback rewrite, and
long-lived caching for hashed assets.

Add one build-time variable **before** the first successful deploy:

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://ocms-api.vercel.app/api/v1` |

Vite inlines this value at build time, so change it → redeploy. Without it the
bundle calls `/api/v1` on its own origin and every request 404s.

---

## 6. Connect the two

The order matters, because CORS needs the frontend URL and the frontend needs the
API URL:

1. Deploy the API (step 4) → note `https://ocms-api.vercel.app`.
2. Deploy the web app with `VITE_API_BASE_URL` (step 5) → note `https://ocms-web.vercel.app`.
3. Set `CORS_ORIGINS` and `PUBLIC_BASE_URL` on the API project to the web URL.
4. Redeploy the API (`npx vercel@latest --prod`).

Rules for `CORS_ORIGINS`:

- scheme + host only, no trailing slash: `https://ocms-web.vercel.app`
- comma-separate several origins, e.g. `https://ocms-web.vercel.app,https://ocms-web-git-main-you.vercel.app`
- never `*`: the API sends credentials, and browsers reject wildcard credentials

---

## 7. Verify the deployment

```powershell
Invoke-RestMethod https://ocms-api.vercel.app/health
Invoke-RestMethod https://ocms-api.vercel.app/ | Format-List
```

Expected health payload:

```json
{ "status": "ok", "database": "connected", "environment": "production", "version": "0.1.0" }
```

`"database": "connected"` is the one field that matters — it proves the cloud
database, TLS, and credentials all line up. `503 Database is unavailable` means the
function cannot reach Postgres; re-check `DATABASE_URL` and step 2.

Then, in a browser:

1. Open `https://ocms-web.vercel.app` → the login screen renders.
2. Sign in with the Super Admin from step 3.
3. Dashboard loads with the 30-day course window; Officers, Courses, Nominations,
   Attendance, Reports, and System Activity all open without console errors.
4. Open a feedback link from an assignment; it uses `PUBLIC_BASE_URL`.

API docs are public at `https://ocms-api.vercel.app/docs`. That is convenient for
testing and worth switching off (`docs_url=None`) before the system holds anything
sensitive.

---

## Cookies: the one deployment gotcha

Login sets an HttpOnly session cookie. Two things can silently discard it:

**1. `*.vercel.app` projects are different sites.** `ocms-web.vercel.app` and
`ocms-api.vercel.app` do not share a registrable domain, so a `SameSite=Lax`
cookie is never sent on the cross-site `fetch`. That is why step 4 sets
`SESSION_COOKIE_SAMESITE=none`, which browsers honour only together with `Secure`
— true automatically once `ENVIRONMENT=production` (Vercel is HTTPS-only).

Symptom if either half is missing: login returns `200`, then `/auth/me` immediately
returns `401` and the app bounces back to the login screen.

**2. Safari and iOS block third-party cookies by default.** `SameSite=None` is not
enough there. Two ways out, both worth doing for a real trial:

- **Same registrable domain** (cleanest): point a custom domain pair at the
  projects, e.g. `ocms.example.org` (web) and `api.ocms.example.org` (API). The
  cookie becomes same-site again and `SESSION_COOKIE_SAMESITE` can go back to
  `lax`.
- **Same-origin proxy**: let the web project forward `/api` to the API project, so
  the browser only ever talks to one origin. In `frontend/vercel.json`, before the
  SPA rewrite, add:

```json
{
  "source": "/api/(.*)",
  "destination": "https://ocms-api.vercel.app/api/$1"
}
```

  Then remove `VITE_API_BASE_URL` (or set it to `/api/v1`), and keep
  `SESSION_COOKIE_SAMESITE=lax`. The cookie is issued on the web origin.

---

## Environment variable reference

Set on the **API** project (`backend/`):

| Variable | Needed | Notes |
| --- | --- | --- |
| `DATABASE_URL` | yes | `postgresql://…` is accepted; converted to the async driver |
| `JWT_SECRET_KEY` | yes | ≥32 chars; different per environment; rotating it signs everyone out |
| `ENVIRONMENT` | yes | `production` → Secure cookies, no debug |
| `CORS_ORIGINS` | yes | comma-separated browser origins allowed to call the API |
| `PUBLIC_BASE_URL` | yes | origin used to build public feedback links |
| `SESSION_COOKIE_SAMESITE` | cross-site only | `none` for two separate `*.vercel.app` projects |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | optional | default `30`, max `480` |
| `DEBUG` | optional | keep `false` |
| `API_V1_PREFIX` | optional | keep `/api/v1`; the frontend expects it |
| `SEED_SUPER_ADMIN_*` | no | used by the seed script on your PC only |

Set on the **web** project (`frontend/`):

| Variable | Needed | Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | yes | `https://<api>.vercel.app/api/v1`, inlined at build time |

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Build fails: `No entrypoint found` | `pyproject.toml` or `app/main.py` not in the uploaded folder | Deploy from inside `backend/`; confirm `[tool.vercel] entrypoint` |
| `503 Database is unavailable` | wrong password, DB paused, or migration missing | Re-run step 2, check `/health` JSON |
| `asyncpg` error mentioning `sslmode` | an older value bypassed the URL normaliser | use `?ssl=require` explicitly |
| `DuplicatePreparedStatementError` / `prepared statement "__asyncpg_stmt_*" already exists` | pooled endpoint (PgBouncer/Supavisor) in transaction mode | use the provider's **direct** host instead of the `-pooler` host |
| `too many connections` | bursts of cold functions each opening one | use the pooled endpoint, or raise the plan's connection limit |
| `Invalid value for Access-Control-Allow-Origin` / CORS errors in console | `CORS_ORIGINS` missing the exact origin, or trailing slash | paste the origin from the browser address bar, no slash |
| Login succeeds, then every page 401s | cookie rejected (SameSite/Secure) or third-party blocking | see the cookie section above |
| Frontend calls `http://localhost:8000` | `VITE_API_BASE_URL` not set at build time | set it, redeploy the web project |
| `Function exceeded maxDuration` | long export over a large table | already set to 60 s; reduce the date range |
| Deploy is old after changing a variable | env vars are baked per deployment | `npx vercel@latest --prod` again |

---

## Free-tier limits worth knowing

- Vercel Hobby: 100 GB-hours of function execution per month, 60 s max duration
  (set in `backend/vercel.json`), 500 MB function bundle.
- Neon free: 0.5 GB storage, scale-to-zero. Supabase free: 500 MB, pauses after
  7 idle days.
- Every cold start re-imports the app (~1–3 s). The dashboard's first request after
  a quiet period will feel slow; that is normal, not a defect.

---

## Office LAN feedback links

The public participant feedback form works without an OCMS login. When attendance
is marked complete, OCMS creates a personal, single-use, expiring link. Set
`PUBLIC_BASE_URL` to the **web app's address as opened by participants**, not
`localhost` and not the API address. For example:

```text
PUBLIC_BASE_URL=https://ocms.office.local
CORS_ORIGINS=https://ocms.office.local
```

For a separate API host, build the frontend with its LAN API address:

```text
VITE_API_BASE_URL=https://ocms-api.office.local/api/v1
```

Use stable office DNS names where possible, or reserve static LAN IP addresses.
The DNS name/IP, frontend build setting, API CORS origin, and `PUBLIC_BASE_URL`
must match the actual addresses that staff and course participants can reach.
Do not use `localhost` for shared links: it points to each participant's own
device. If the web app and API share an origin behind a reverse proxy, the
frontend can keep the default `/api/v1` API base and CORS should allow that web
origin. Configure the proxy to send `/api/v1/*` to FastAPI and serve the
frontend's `index.html` for the `/feedback/submit/<token>` route, so opening a
copied link directly still loads the React form.

The office firewall must allow client devices to reach the web app and API.
Links only work for people on the office LAN unless the server is also made
reachable through an approved VPN or secure external access path. Feedback links
are bearer tokens, so protect them with HTTPS, use private network access, and
avoid sending them through untrusted channels. For IP-based access, configure a
trusted TLS certificate whose subject alternative name includes that IP; an
internal DNS name with a certificate from the office's trusted certificate
authority is usually easier to maintain.

---

## PT-8 acceptance matrix

| ID | Requirement | Verified by |
| --- | --- | --- |
| PT-8.01 | Frontend and API build configs point at real entrypoints | `tests/test_deployment.py::test_vercel_entrypoint_resolves_to_the_fastapi_app`, `::test_backend_vercel_json_configures_the_entrypoint_function`, `::test_frontend_vercel_json_builds_and_serves_the_spa` |
| PT-8.02 | The manifest Vercel installs mirrors the declared runtime dependencies | `::test_requirements_txt_mirrors_pyproject_runtime_dependencies` |
| PT-8.03 | The seed script cannot publish the shipped password or a short one | `::test_seed_script_refuses_the_shipped_password`, `::test_seed_script_validates_password_length_and_email` |
| PT-8.04 | Session cookie honours `SESSION_COOKIE_SAMESITE` and stays HttpOnly | `::test_session_cookie_follows_the_configured_samesite_policy`, `::test_session_cookie_defaults_to_lax_for_local_development` |
| PT-8.05 | Cloud Postgres URLs and serverless pooling are handled | `::test_managed_postgres_urls_are_normalised_for_asyncpg`, `::test_serverless_engine_uses_a_null_pool` |
| PT-8.06 | The deployed pair actually serves the app | Manual, step 7 (health → login → dashboard → reports) |
