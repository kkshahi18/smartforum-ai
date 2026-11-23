# Local development operations

## Safe inspection

```powershell
cd C:\Projects\smartforum-ai-devops
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 backend
docker compose logs --tail=50 frontend
```

Do not print expanded Compose environment or `.env`. Backend/API keys are not copied into the frontend image. Docker build contexts exclude `.env`. Nginx proxies `/auth`, `/posts`, `/ai`, `/health`; readiness checks migration revision and database connectivity. Frontend/backend logs are rotated at 10 MB, three files.

## Backup before schema changes

Preserve the existing source backup at `C:\Projects\smartforum-ai-backup`. Create a PostgreSQL custom-format backup without displaying rows or credentials:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$container = docker compose ps -q db
docker compose exec -T db pg_dump -U forumuser -d smartforum -Fc -f /tmp/smartforum-before-migration.dump
if ($LASTEXITCODE -ne 0) { throw 'Database backup failed' }
docker cp "${container}:/tmp/smartforum-before-migration.dump" "C:\Projects\smartforum-ai-backup\database-$stamp.dump"
if ($LASTEXITCODE -ne 0) { throw 'Database backup copy failed' }
docker compose exec -T db pg_restore --list /tmp/smartforum-before-migration.dump
```

Protect backup files as sensitive data. A successful archive listing verifies readability, not a complete restore. Test restores only into a separate empty database.

## Migration and recovery

`docker compose up --build -d` starts PostgreSQL, waits for health, runs the strict migration entry point, then starts backend and frontend. Expected head: `0002_phase2`. A migration failure intentionally blocks backend startup. Inspect connectivity and schema; do not bypass the check with a blind stamp. The current migration only adds a column and a table. Existing data is preserved.

If application startup fails, inspect service logs and health. A source rollback can use the protected source backup while leaving additive schema intact. Database restore/downgrade requires a separately reviewed plan and explicit approval; do not restore over live records automatically. Do not delete any PostgreSQL/Docker volumes. Use `docker compose stop` to stop services without removing resources.

## Verification boundaries

Run API tests only against their isolated fixtures. Run migration tests with `TEST_POSTGRES_URL` only on a disposable PostgreSQL instance. Test UI account creation, publishing, editing and deleting only on the isolated QA stack. Existing application checks should remain read-only unless changes to its data are explicitly wanted.

The source and CI changes are local. A configured GitHub Actions workflow is not evidence of a successful hosted CI run. No public deployment is part of this task.
