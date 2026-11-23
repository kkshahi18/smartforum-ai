# SmartForum AI — Phase 2

FastAPI, React/TypeScript, PostgreSQL 17, Alembic, TipTap and backend-only Gemini assistance. This project targets local Docker development; no public deployment workflow is configured.

## Start the existing project

Keep the existing `.env` file. Do not copy `.env.example` over it.

```powershell
cd C:\Projects\smartforum-ai-devops
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 migrate backend frontend
```

Open [SmartForum](http://localhost:8082) and [readiness](http://localhost:8082/health/ready). Only the frontend port is published, bound to loopback. Port 8080 is occupied by an existing Apache service on this machine, so the default is 8082. Set `FRONTEND_PORT` in the root `.env` to choose another free local port; the original `.env` was preserved. For a completely new installation, create `.env` from `.env.example` and set a unique database password and long random JWT secret before starting. Never print expanded `docker compose config`: it includes secrets; use `--quiet`.

## Features

- Registration/login with Argon2id password hashes and expiring HS256 JWTs. Password whitespace is preserved. Tokens remain in browser memory; refresh signs out.
- Discussion creation, editing, deletion, comments and nested-comment API validation. Authors can change their discussions; existing `moderator` and `admin` roles can moderate all discussions. Registration always creates `member` accounts. There is no public role-escalation endpoint.
- TipTap bold, italic, underline, headings, ordered/bullet lists and safe links. Rich HTML is sanitized on the server with nh3 and again on rendering with DOMPurify. Original plain-text records retain their original text and rendering mode.
- Grammar correction, rewriting, summarization and professional tone. Preview and accept/reject suggestions. Accept replaces draft formatting with plain text; changed drafts cannot accept stale suggestions.
- Authenticated backend-only Gemini calls, bounded input/output, 20-second SDK timeout and no automatic retry. Provider error details and keys are not returned.
- Persistent per-user minute/day request quotas and daily character budgets, serialized with PostgreSQL row locks. Failed provider attempts count toward quotas. Defaults: 5 requests/minute, 50/day, 50,000 input characters/day; UTC windows. Optional `.env` settings: `AI_REQUESTS_PER_MINUTE`, `AI_REQUESTS_PER_DAY`, `AI_CHARACTERS_PER_DAY`, `AI_TIMEOUT_MS` (1,000–25,000).

## Database safety

Compose runs `python -m app.migrate` before backend startup. On an empty database it applies the migration chain. On an unversioned legacy database it compares table/column types, nullability, indexes, foreign keys and primary keys before stamping the initial revision. Missing/unexpected tables or schema drift stop startup for review. Never manually stamp an unknown schema.

`0002_phase2` adds `posts.content_format` with default `plain` and an `ai_usage` table. It does not rewrite or delete original content. PostgreSQL baseline and upgrade share a transaction and advisory lock. The second migration refuses destructive downgrades. Keep the original Compose project directory/name and `pgdata` volume identity; changing project names selects a different volume.

See [DEVOPS.md](DEVOPS.md) for backups, validation and recovery. The source backup is not a PostgreSQL backup.

## Tests and development

Python 3.13 and Node 22 are used by Docker and CI.

```powershell
cd C:\Projects\smartforum-ai-devops\backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
```

Tests force an isolated in-memory SQLite URL and blank Gemini key, override sessions and mock provider calls. Migration tests also accept `TEST_POSTGRES_URL` pointing only to a dedicated disposable PostgreSQL test database; they create unique test schemas there. Never point that variable at the existing development or production database. PostgreSQL quota concurrency tests are skipped unless that variable is supplied.

```powershell
cd C:\Projects\smartforum-ai-devops\frontend
npm.cmd ci
npm.cmd run build
npm.cmd audit --audit-level=high
```

For host-based development, configure `backend/.env` with your separate development database URL and secrets, run `python -m app.migrate`, then `python -m uvicorn app.main:app --reload`. `npm.cmd run dev` proxies API paths to `127.0.0.1:8000`. Docker development uses the root `.env` instead.

## CI and limits

GitHub Actions validates pushes and pull requests: Python lint/format/tests (including isolated PostgreSQL migrations), Python and npm vulnerability audits, TypeScript production build and Docker builds. It does not deploy. Dependency versions are pinned in Python requirements/constraints and npm's lockfile.

This remains a local development application. Email verification, password reset, session revocation, distributed authentication abuse controls, TLS, moderation tooling and automated backup scheduling are outside this integration. Mocked Gemini tests do not verify a live provider account or model availability. See `INTEGRATION_REPORT.md` for checks actually executed and remaining verification limits.
