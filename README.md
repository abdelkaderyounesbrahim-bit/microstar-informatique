# MICROSTAR INFORMATIQUE

A multilingual e-commerce storefront and administration system for MICROSTAR INFORMATIQUE. The application is organized into four maintainable areas: **frontend**, **backend**, **database**, and **infrastructure**.

## 1. System overview

- **Frontend:** Next.js App Router, React, TypeScript, and Tailwind CSS. It contains the public storefront, product and category pages, blog, campaigns, bundles, cart, checkout, and admin interface.
- **Backend:** FastAPI REST API. It owns authentication, authorization, validation, catalogue logic, cart and checkout operations, order management, media uploads, PDF generation, and cache integration.
- **Database:** PostgreSQL with SQLAlchemy models and Alembic migrations. Migrations are the source of truth for schema changes.
- **Infrastructure:** Docker Compose, multi-stage Dockerfiles, optional Caddy HTTPS reverse proxy, and operational scripts.

The browser communicates with Next.js on one origin. Next.js forwards `/api/*` and `/media/*` requests to FastAPI over the private Docker network. PostgreSQL and Redis are not published to the internet. Keep the host `.env` file readable only by the deployment account and prefer a managed secrets service when your hosting provider offers one.

```text
Browser
   |
   v
Caddy (optional HTTPS :80/:443)
   |
   v
Next.js frontend (:3000)
   |  /api/* and /media/* rewrites
   v
FastAPI backend (:8000)
   |                    \
   v                     v
PostgreSQL (:5432)      Redis (:6379)
   |
   +-- relational data and migration history

FastAPI backend
   |
   +-- persistent media volume for uploaded images
```

## 2. Repository layout

```text
microstar/
├── frontend/
│   ├── public/                  # Logo, favicon, and local fallback assets
│   ├── src/app/                 # Storefront routes, admin routes, metadata
│   ├── src/components/          # Reusable admin, layout, store, and UI components
│   ├── src/lib/                 # API client, formatting, and image helpers
│   ├── src/i18n/locales/        # English, French, and Arabic message catalogs
│   ├── src/providers/           # Locale and direction provider
│   ├── src/types/               # Shared TypeScript types
│   ├── package.json             # Frontend scripts and dependencies
│   └── next.config.ts           # API and media rewrites
├── backend/
│   ├── app/api/v1/              # Versioned public and admin API routers
│   ├── app/core/                # Settings, security, and cache
│   ├── app/schemas/             # Request validation schemas
│   ├── app/services/            # Catalogue and order business logic
│   ├── app/templates/pdf/       # Order PDF template
│   ├── app/cli.py               # Admin account management commands
│   ├── app/seed_demo.py         # Optional non-production sample data loader
│   ├── tests/test_security.py   # Security regression tests
│   ├── requirements.txt         # Backend dependencies
│   └── requirements-dev.txt     # Test dependencies
├── database/
│   ├── migrations/versions/     # Ordered Alembic schema migrations
│   ├── base.py                  # SQLAlchemy declarative base
│   ├── models.py                # Database entities and relationships
│   └── session.py               # Engine and session factory
├── infrastructure/
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   ├── docker-compose.yml
│   ├── Caddyfile                # Optional public HTTPS reverse proxy
│   ├── postgres/                # Restricted role initialization and safe SQL helpers
│   └── scripts/
│       ├── Start-Microstar.ps1
│       ├── Backup-Postgres.ps1
│       └── windows/             # Windows convenience launchers
├── .env.example
├── .gitignore
├── .dockerignore
└── README.md
```

Keep business logic in backend services rather than duplicating it in route handlers. Keep schema changes in new Alembic revision files; do not edit old migrations after they have been applied to a shared database. Keep reusable UI in `frontend/src/components` and route-specific composition in `frontend/src/app`.

## Localization and content language policy

- **English (`en`) is the default storefront and administration interface language.** A first-time visitor sees English. When a visitor selects Arabic or French, the choice is saved in browser storage and restored on later visits.
- Translation resources live in `frontend/src/i18n/locales/en.json`, `fr.json`, and `ar.json`. The shared translation helper is in `frontend/src/i18n/index.ts`; `LocaleProvider` exposes it through `useLocale()`.
- New and migrated interface messages use stable, namespaced semantic IDs (for example `campaigns.list.microstar_campaigns` and `admin.navigation.campaigns_bundles`) through `tKey()` in `frontend/src/providers/locale-provider.tsx`. The older phrase-based `t()` helper is retained only as a compatibility layer for a small number of dynamic/interpolated messages while they are migrated. When adding or editing an interface label, add its translation to all three locale catalogs. Do not use French text as an English fallback; missing English entries must be fixed in `en.json`.
- Campaign and bundle `title` and `description` fields are **merchant-authored Arabic content**, not interface labels. They intentionally stay Arabic when the visitor switches the interface to English or French. Backend serializers preserve these values unchanged, and the storefront marks them as Arabic/RTL. A database migration normalizes the known legacy French/English sample titles without overwriting unrelated custom campaigns or bundles. Campaign type badges, buttons, headings, navigation, and other interface text are translated normally. Product names inside campaign and bundle cards follow the selected locale.
- The API defaults to `lang=en` when no language is supplied. The HTML document starts as English/LTR and the locale provider updates its `lang` and `dir` attributes when the saved or selected language is applied.

### Alembic migration naming

Migration filenames use readable descriptions such as `home_page_curation.py` and `brand_registry.py`. Their `revision` and `down_revision` values are stored in `alembic_version.version_num`, which uses Alembic’s default `VARCHAR(32)`; every revision ID must therefore be unique and no longer than 32 characters. Never rewrite an ID that has already been applied to a shared or deployed database, and never remove an applied migration. New migrations should use a descriptive filename and a short, unique revision ID. CI runs `infrastructure/scripts/check-migration-revisions.py` to enforce the length limit, valid parent links, and a single migration head.

## 3. Requirements

For Docker deployment:

- Docker Engine with the Docker Compose plugin.
- A Linux VPS or another host that can run Docker containers.
- A DNS A/AAAA record pointing your domain to the host when enabling the public Caddy profile.

For local development without Docker, install Python 3.13, Node.js 22, PostgreSQL 17, and Redis 7. Docker Compose is the recommended path because it provides the same service topology used for deployment.

## Python dependency security

The runtime dependency pins are kept in `backend/requirements.txt`. They are exact versions so Docker builds and deployments use the same direct package versions. The image and CI use Python 3.13.

Security-reviewed pins for the PDF, image, multipart, and cryptography components are currently:

| Package | Pinned version | Reason |
|---|---:|---|
| WeasyPrint | `70.0` | Includes the 2026 security fixes for PDF URL fetching and EPS handling. |
| Pillow | `13.0.0` | Includes the 2026 image decoder and PDF parser security fixes. |
| python-multipart | `0.0.34` | Includes the query-string parser and form-parameter handling fixes introduced in `0.0.30`/`0.0.31`. |
| cryptography | `51.0.1` | Includes fixes for the reported certificate validation and PKCS#7 issues. |

Run the same dependency audit used by CI from the repository root:

```bash
python -m pip install -r backend/requirements-dev.txt pip-audit
pip-audit -r backend/requirements.txt
```

CI audits `backend/requirements-dev.txt`, which includes both runtime and development requirements. Re-run the audit after every dependency change. Do not silence advisories with ignore rules unless a documented, reviewed exception is necessary.

## 4. Configure the environment

Create the local environment file from the template:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

On Linux, restrict the file to the deployment account:

```bash
chmod 600 .env
```

For production, use the hosting provider's secret manager or a protected host environment file with equivalent access controls. Never place credentials in GitHub repository files, Docker image layers, or logs.

At minimum, configure these values in `.env`:

| Variable | Purpose |
|---|---|
| `APP_ENV` | Use `development` locally and `production` on the public host. |
| `SESSION_SECRET` | A unique, random secret used to sign admin and session cookies. |
| `MFA_ENCRYPTION_KEY` | Fernet key used to encrypt TOTP secrets at rest. Keep it separate from the database backups. |
| `LOCK_ADMIN_MFA` | Set `true` to make MFA mandatory and prevent dashboard administrators from disabling it. Defaults to `false`. |
| `REDIS_URL` / `REDIS_PASSWORD` | Authenticated private Redis endpoint for shared rate limits and cache. |
| `POSTGRES_DB` | PostgreSQL database name. |
| `POSTGRES_USER` | Bootstrap PostgreSQL administrator used only by the database-role initializer and backup process. Never use it in the API. |
| `POSTGRES_PASSWORD` | Strong bootstrap database password. |
| `POSTGRES_APP_USER` / `POSTGRES_APP_PASSWORD` | Restricted runtime role used by FastAPI. It receives DML privileges, not schema ownership or DDL privileges. |
| `POSTGRES_MIGRATION_USER` / `POSTGRES_MIGRATION_PASSWORD` | Separate non-superuser migration role that owns application schema objects. Only the one-shot migration and admin CLI services receive it. |
| `DATABASE_URL` | SQLAlchemy URL for the restricted runtime role. |
| `MIGRATION_DATABASE_URL` | SQLAlchemy URL for the migration role. |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_POOL_TIMEOUT` | SQLAlchemy connection-pool sizing and acquisition timeout. |
| `DB_STATEMENT_TIMEOUT_MS` | PostgreSQL statement timeout; defaults to 15 seconds. |
| `FRONTEND_ORIGIN` | Public frontend origin, including scheme, for example `https://shop.example.com`. |
| `NEXT_PUBLIC_SITE_URL` | Canonical public storefront URL used for metadata and sitemap generation. |
| `SITE_DOMAIN` | Hostname used by the optional Caddy profile, without `https://`. |

Generate secrets on the host rather than storing them in Git:

```bash
openssl rand -hex 48   # SESSION_SECRET
openssl rand -hex 24   # POSTGRES_PASSWORD
openssl rand -hex 24   # POSTGRES_APP_PASSWORD
openssl rand -hex 24   # POSTGRES_MIGRATION_PASSWORD
openssl rand -hex 32   # REDIS_PASSWORD
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # MFA_ENCRYPTION_KEY
```

Use different passwords for the bootstrap administrator, runtime role, migration role, and Redis. Put the runtime credentials only in `DATABASE_URL` and the migration credentials only in `MIGRATION_DATABASE_URL`. The Windows `RUN-MICROSTAR.bat` launcher generates and persists `MFA_ENCRYPTION_KEY` automatically when the value is missing or still a placeholder. For Linux or cloud hosting, provide one stable key through the host secret manager or protected `.env` before the first deployment; do not generate a different key on each restart. Production requires this key because the administrator may opt in to authenticator enrollment from the dashboard. Never commit `.env`, database dumps, MFA encryption keys, credentials, or uploaded customer media. Back up `MFA_ENCRYPTION_KEY` securely: losing it makes stored TOTP secrets unreadable. MFA is not enrolled automatically at startup or first login.

Store contact details can be changed in `.env`: `STORE_NAME`, `STORE_PHONE`, `STORE_EMAIL`, `STORE_ADDRESS`, `STORE_MAP_URL`, `STORE_FACEBOOK_URL`, and `STORE_WHATSAPP_URL`.

## 5. Run locally with Docker Compose

From the repository root, create the two persistent external volumes once, then build and start the application. The Windows launcher creates these volumes automatically; these commands are for manual/Linux deployment:

```bash
docker volume create microstar-store_postgres_data
docker volume create microstar-store_microstar_media
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store up -d --build
```

The first startup creates separate PostgreSQL runtime and migration roles, applies Alembic migrations through the migration-only service, then starts FastAPI and Next.js after PostgreSQL and Redis pass their health checks. The API process receives only the restricted runtime database credentials and does not own the schema. The bootstrap step transfers only application objects in the `public` schema to the migration role; it intentionally does not use `REASSIGN OWNED`, because PostgreSQL applies that command to shared objects such as databases and tablespaces as well as objects in the current database.

**Existing local installation recovery:** if startup previously stopped at `db-init` with `cannot reassign ownership ... required by the database system`, replace the project files with this fixed version and run `RUN-MICROSTAR.bat` again. The failed step may already have synchronized the role passwords, but it does not delete or reset application rows. The corrected bootstrap is safe to rerun and preserves the database owner, application tables, media volume, and existing credentials. Do not remove Docker volumes and do not run `docker compose down -v` as a recovery step.

Open:

- Storefront: `http://127.0.0.1:3000/`
- Admin login: `http://127.0.0.1:3000/admin/login`
- Health check: FastAPI exposes `/healthz` internally. Docker Compose uses it to verify backend readiness; it is not published as a public route.
- API documentation: available only when `APP_ENV=development`, at `/api/docs` through the frontend proxy.

View service status and logs:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store ps
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store logs -f --tail 100
```

Stop the application without deleting data:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store stop
```

Start it again:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store up -d
```

The PostgreSQL and media volumes are declared external so Compose never removes or recreates them. The Windows launcher creates them automatically; manual deployments must create them once with the commands above. Normal `stop`, `restart`, and `down` operations preserve their contents. **Do not manually delete these volumes or run `docker compose down -v` unless you intentionally want to delete the database and uploaded images.**

### Windows convenience launchers

The optional Windows launchers are in `infrastructure/scripts/windows/`:

- `RUN-MICROSTAR.bat` starts the local Docker stack. Add `--rebuild` to force a rebuild.
- `CREATE-ADMIN.bat` creates the first admin account after the backend is running.
- `RUN-DEMO-DATA.bat` loads the optional sample catalogue. Use it only in a non-production environment.

## 6. Publish the source to GitHub

Create an empty GitHub repository. From the extracted project root, initialize the repository and push the source:

```bash
git init
git add .
git commit -m "Prepare MICROSTAR production deployment"
git branch -M main
git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
git push -u origin main
```

Do not run `git add .env`, and do not upload database files, backups, customer media, secret keys, or credentials. `.gitignore` excludes these local/runtime files. The `.env.example` contains placeholders only. After pushing, open the GitHub **Actions** tab and wait for the CI workflow to pass. Fix any dependency-audit, migration, test, TypeScript, build, or container-build failure before deploying.

## 7. Deploy to a public host with HTTPS

The repository includes an optional Caddy reverse proxy. It obtains and renews TLS certificates automatically when the domain resolves to the host and ports 80 and 443 are reachable.

1. Point your domain (for example `shop.example.com`) to the VPS public IP address.
2. Create `.env` as described above and set:

```dotenv
APP_ENV=production
SITE_DOMAIN=shop.example.com
FRONTEND_ORIGIN=https://shop.example.com
NEXT_PUBLIC_SITE_URL=https://shop.example.com
```

3. Make sure `SESSION_SECRET` and the PostgreSQL password are unique strong values. Keep `DATABASE_URL` synchronized with the PostgreSQL database name, user, and password.
4. Allow inbound TCP ports 80 and 443 (and UDP 443 for HTTP/3) in the VPS firewall. Ensure no other service is already bound to these ports.
5. From the repository root, build and start the public profile:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store --profile public up -d --build
```

Caddy listens on ports 80/443 and proxies traffic to the frontend container. The frontend proxies API and media paths to the backend. PostgreSQL and Redis remain private. The frontend container's port 3000 is bound to loopback only, so it is not directly exposed to the public internet.

When changing the public domain or `NEXT_PUBLIC_SITE_URL`, rebuild the frontend image:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store --profile public build frontend
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store --profile public up -d
```

For providers that supply their own HTTPS ingress, do not enable the Caddy profile. Configure the provider's reverse proxy to forward HTTPS requests to the frontend service on port 3000. Keep the backend, PostgreSQL, and Redis private.

## 8. Create the first administrator

After the backend is healthy, create an admin interactively. The password is not echoed and must be at least 12 characters:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store --profile tools run --rm admin-cli create-admin --username owner
```

To change an existing admin password:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store --profile tools run --rm admin-cli set-password --username owner
```

The `optional_mfa_recovery_20261211` migration makes MFA optional and resets the automatically enabled first-login policy from earlier builds to OFF. The administrator signs in with the password only until choosing to enable MFA in the dashboard. No CLI command or manual server provisioning is required.

There is no hard-coded admin password. Do not create admin credentials in source code or publish them in GitHub issues, screenshots, or deployment logs.

### Manage MFA from the dashboard

MICROSTAR uses one administrator account. Open **Admin → Settings & security** to enable or disable MFA for that account. The dashboard can start authenticator enrollment itself: confirm the current password, scan its QR code, and verify a six-digit code. No CLI provisioning is needed. Enabling or disabling the policy requires the current administrator password and, once enrolled, a fresh authenticator code. Previous sessions for this account are revoked after a policy change; the browser session that made the change stays active. The provisioning CLI rejects creation of a second administrator account; use `set-password` to maintain the existing account.

The login page requests `/admin/login-options` and displays the authenticator/recovery-code field only while the persisted MFA policy is enabled. The login endpoint independently enforces the same policy. MFA remains OFF until enabled from the dashboard. `LOCK_ADMIN_MFA=true` prevents the owner from disabling an enrolled MFA configuration; it does not block password-only login before initial enrollment. The persisted dashboard policy controls login.

## 9. Database operations and backups

Alembic is the only supported schema migration mechanism. The one-shot `db-migrate` service applies migrations using the dedicated migration database role before the API starts. The runtime API role has no schema ownership or DDL permissions. To inspect the current migration head:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store run --rm --no-deps --entrypoint alembic db-migrate -c database/alembic.ini current
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store run --rm --no-deps --entrypoint alembic db-migrate -c database/alembic.ini heads
```

Create encrypted PostgreSQL and media backups. Install `age`, create an identity (`age-keygen -o backup-identity.txt`), and put the public key printed by `age-keygen -y backup-identity.txt` into `BACKUP_AGE_RECIPIENT`. Keep the private identity off the application host.

Linux:

```bash
./infrastructure/scripts/backup-postgres.sh
```

Windows PowerShell:

```powershell
.\infrastructure\scripts\Backup-Postgres.ps1
```

Both scripts create encrypted database and uploaded-media archives. Plaintext is written only to temporary files, encrypted, then removed. Store encrypted files off-host. To restore, decrypt the database backup with your private age identity and feed it to `pg_restore`; decrypt the media archive and restore it to the persistent media volume. Practice restoration on a separate staging database before relying on a backup. Back up `MFA_ENCRYPTION_KEY` separately: losing it makes encrypted TOTP secrets unreadable.

## 10. Optional sample data

`backend/app/seed_demo.py` adds a realistic sample catalogue for local previews. It is designed to be repeatable and refuses to run when `APP_ENV=production`. It is not an initial production database migration and is not run automatically.

To load it into a local non-production Docker environment:

```bash
docker compose --project-directory . --env-file .env -f infrastructure/docker-compose.yml -p microstar-store exec backend python -m backend.app.seed_demo
```

Sample prices, stock availability, and sample customer orders are illustrative. Review every record before using any data in a real store. Do not contact sample customer phone numbers.

## 11. Local development

### Backend

From the repository root, create and activate a virtual environment, then install dependencies:

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

Set a local `DATABASE_URL` (SQLite can be used for isolated development; PostgreSQL is preferred for deployment), `SESSION_SECRET`, and `MEDIA_DIR`. Run migrations and start the API:

```bash
alembic -c database/alembic.ini upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
BACKEND_INTERNAL_URL=http://127.0.0.1:8000 NEXT_PUBLIC_SITE_URL=http://127.0.0.1:3000 npm run dev
```

In Windows PowerShell, set the variables before `npm run dev`:

```powershell
$env:BACKEND_INTERNAL_URL = 'http://127.0.0.1:8000'
$env:NEXT_PUBLIC_SITE_URL = 'http://127.0.0.1:3000'
npm run dev
```

Available frontend scripts:

- `npm run dev` — development server.
- `npm run typecheck` — TypeScript validation.
- `npm run build` — production build.
- `npm run start` — serve the production build.

## 12. Security controls and operational limits

Implemented baseline controls:

- The supported installation has one administrator account. The provisioning CLI refuses to create a second account; use `set-password` to maintain the existing account. Admin passwords use Argon2id. Admin login uses password only by default. The owner can opt in to TOTP from Admin → Settings & security unless `LOCK_ADMIN_MFA=true`. TOTP secrets are encrypted with Fernet, accepted counters prevent code replay, ten one-time recovery codes are stored only as hashes, and MFA-policy changes revoke prior sessions for that account through its session-version field.
- Admin and checkout state-changing routes enforce CSRF tokens. The session cookie is signed, HttpOnly, SameSite=Lax, eight-hour, and Secure in production. Every protected admin mutation requires an authenticated administrator and an explicit CSRF check. The unauthenticated login challenge is CSRF-protected and rate-limited; logout requires an authenticated administrator and CSRF.
- Shared Redis rate limiting protects admin login, product search, and checkout. Production fails closed when Redis is unavailable. Login has both a per-IP limit and a username-level limit across source IPs.
- PostgreSQL uses separate bootstrap, migration, and runtime roles. The API role is non-superuser, has no schema ownership/DDL permissions, and receives only DML and sequence privileges. Alembic runs through a one-shot migration service. A PostgreSQL trigger prevents the runtime role from updating or deleting administrator audit rows; the GitHub CI workflow verifies these role boundaries against a real PostgreSQL service.
- API inputs are validated with Pydantic schemas. Pagination offsets, query lengths, request-body size, URL target size, and header count/size are bounded. PostgreSQL statements have a configurable timeout and SQL parameter values are hidden from SQLAlchemy exception output. Catalog access uses SQLAlchemy ORM parameter binding; no interpolated user-supplied SQL was found in the reviewed application paths. Checkout nonce hashes have a database unique constraint to prevent concurrent duplicate orders.
- Uploaded files are size-limited, inspected by Pillow rather than trusted by filename/MIME alone, restricted to JPEG/PNG/WebP input, and converted to WebP. JSON-LD embedded in product/blog script elements is escaped with a shared serializer.
- The API enforces request-body, URL-target, and header-count/size limits; it caps PostgreSQL statement time, hides SQL parameters in database exceptions, applies security headers at both Next.js and the reverse proxy, disables docs/OpenAPI in production, and emits request IDs with structured logs. Admin write and authentication outcomes are stored in an append-only PostgreSQL audit table without storing credentials, request bodies, TOTP values, query strings, or raw IP addresses. A database trigger rejects runtime UPDATE and DELETE operations on audit rows.
- PostgreSQL and Redis are not published to the host. Containers drop Linux capabilities, use no-new-privileges, and run with read-only root filesystems where the service allows it. Caddy provides HTTPS termination and reverse proxying.
- Encrypted database and media backup scripts are included for Linux and Windows. Backups still need scheduling, off-host retention, access controls, and restore drills.

Important limits and deployment responsibilities:

- Application rate limiting is not volumetric DDoS protection. Put the public domain behind Cloudflare (or an equivalent edge WAF/CDN), enable DDoS/bot protections and edge rate rules, and restrict the VPS firewall so public traffic reaches only the reverse proxy. Never expose PostgreSQL, Redis, or the backend port.
- The admin model currently has one permission level; it is not multi-role RBAC or row-level security. TOTP and one-time recovery codes are implemented; passkeys, SSO, and self-service password-reset flows are not.
- CSP currently allows inline scripts for Next.js compatibility. User-controlled JSON-LD data is escaped and React-rendered text is escaped, but a nonce-based CSP is a future hardening step. Do not add `dangerouslySetInnerHTML` for untrusted HTML.
- There is no message queue, distributed tracing, APM/error-tracking provider, automated alerting, uptime monitor, read replica, or autoscaling controller in this repository. Health checks and request IDs are present; monitoring and alert delivery are operator responsibilities.
- There is no payment gateway. Do not store card numbers or CVV. The store is a catalog and order-request workflow.
- A live PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` review, k6 load test, external TLS scan, backup restore drill, and internet-facing DDoS exercise were not performed in this environment. Tune indexes from measured slow queries, not by adding indexes blindly.
- GitHub Actions runs Python and npm dependency audits, backend security regression tests, clean SQLite and PostgreSQL migrations, PostgreSQL least-privilege/audit-trigger checks, frontend type-check/build, Docker Compose validation, and container image builds. The backend pins include FastAPI 0.163.2 and Pydantic 2.14.2 to include fixes for recently disclosed request-processing/validation denial-of-service issues. The package registry was not reachable from this build environment, so the full online dependency audit and Next.js production build must pass in GitHub Actions before deployment.
- No source-code review proves the absence of vulnerabilities. Perform authenticated and unauthenticated penetration tests, a production configuration review, and an independent security assessment before storing payment credentials or sensitive customer data.

## 13. Main technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python 3.13, FastAPI 0.163.2, Pydantic 2.14.2, SQLAlchemy |
| Database | PostgreSQL 17, Alembic |
| Cache and shared rate limits | Redis 7 (required in production) |
| Security | Argon2id, TOTP MFA, signed sessions, CSRF, Redis rate limits, audit logging, validated uploads |
| PDF | WeasyPrint |
| Runtime | Docker Compose, Node.js 22, Caddy (optional HTTPS proxy) |

---

**Project:** MICROSTAR INFORMATIQUE — Tiaret, Algeria  
**Repository layout:** frontend / backend / database / infrastructure
