# Phase 2 integration plan

1. Inventory and SHA-256 compare both projects and the existing backup before edits. Backup matches all existing project files. Keep original .env untouched.
2. Prepare reviewed changes in an isolated workspace. Preserve original routes, styles, plain-text records, port 8080 and Compose pgdata identity.
3. Adopt Alembic with a strict schema-checked legacy baseline; test fresh databases, populated legacy databases and schema drift before existing database migration.
4. Harden authentication, owner/moderator/admin authorization, input validation, sanitized rich HTML and persistent per-user AI budgets. Add editor formatting and explicit suggestion acceptance/rejection.
5. Add isolated API/migration tests, reproducible dependency locks, Docker health checks and CI lint/test/build/audit gates.
6. Validate locally and on disposable PostgreSQL, then copy only reviewed changes to the original project after checking it has not changed. Back up PostgreSQL before startup. Preserve volumes; no public deployment or destructive database operations.

Initial read-only database inspection: users/posts/comments exist with expected foreign keys, unique email index and zero rows in each. Initial Phase 2 issues: invalid duplicate Compose mapping, migration files omitted from backend image, formatting discarded by getText(), no underline/link controls, no edit/delete/RBAC or AI budgets. Existing vite-env.d.ts already declares vite/client; verify with a real build.
