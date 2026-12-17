# Phase 4.4 — MySQL accounts and authentication

React uses relative API requests to Spring Boot. Spring Boot is the only public
application API and owns account data, authorization and SQL migrations. Python
FastAPI, Groq, the knowledge corpus and ChromaDB are unchanged. MySQL stores
relational application data, not embeddings.

## One-time MySQL setup

Install and start MySQL Server 8.4 LTS. MySQL Workbench is optional; use its SQL
editor or the MySQL command-line client as a database administrator. Execute:

```sql
CREATE DATABASE IF NOT EXISTS heritagegpt
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'heritage_app'@'localhost'
  IDENTIFIED BY 'REPLACE_WITH_YOUR_OWN_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON heritagegpt.* TO 'heritage_app'@'localhost';
```

Use a real private password, not the placeholder. The application account has
schema-level privileges for local development and Flyway migrations, not global
administrator privileges. If the account already exists, use ALTER USER instead
of CREATE USER as appropriate. For deployment, separate a migration account
from the least-privilege runtime account.

## Windows PowerShell: launch three services

Update the existing checkout to the Phase 4.4 branch before following these
steps. Retain the existing Python .env, API key, and Chroma index. From the
repository root:

Terminal 1:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn rag_api.main:app --host 127.0.0.1 --port 8001
```

Terminal 2 (the server automatically applies Flyway's V1 migration):

```powershell
$env:HERITAGE_DB_USER = "heritage_app"
$secret = Read-Host "MySQL application password" -AsSecureString
$env:HERITAGE_DB_PASSWORD = [System.Net.NetworkCredential]::new("", $secret).Password
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$env:HERITAGE_JWT_SECRET = [Convert]::ToBase64String($bytes)
cd backend
mvn spring-boot:run
```

The default JDBC URL is
`jdbc:mysql://127.0.0.1:3306/heritagegpt?connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true`.
Change HERITAGE_DB_URL if your local MySQL instance uses another port/database.
Variables are process-local; supply them in the terminal running Java. Python's
.env is not loaded automatically by Spring Boot. Preserve a strong JWT key
securely across restarts if sessions should remain signed in; generating a new
key invalidates old sessions. Never commit DB passwords or JWT keys or send
them to the frontend.

Terminal 3:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173, choose Create an account, register with a private
password of at least 12 characters and at most 72 UTF-8 bytes, ask a question,
sign out, and log back in. Keep the hostname consistent. Vite proxies /api to
Spring Boot. For the packaged build, set the same Java variables before running
the jar and use http://127.0.0.1:8080.

## SQL schema

Flyway creates and versions the following tables; do not manually recreate them.

- heritage_users: UUID identifier, unique normalized email, display name, BCrypt
  password hash, creation timestamp.
- auth_sessions: JWT identifier, user foreign key, issue/expiration timestamps
  and revocation timestamp.

Check the tables via MySQL Workbench safely:

```sql
USE heritagegpt;
SHOW TABLES;
SELECT id, display_name, email, created_at FROM heritage_users;
SELECT user_id, created_at, expires_at, revoked_at FROM auth_sessions;
```

Avoid sharing real account emails, hashes or session identifiers.

## REST behavior

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /api/auth/csrf | Initialize the CSRF cookie; 204 |
| POST | /api/auth/register | Create and sign into an account; 201 |
| POST | /api/auth/login | Sign in; 200 |
| GET | /api/auth/me | Return authenticated profile; 200 or 401 |
| POST | /api/auth/logout | Revoke current session and clear cookie; 204 |
| POST | /api/chat | Existing chat endpoint, now authenticated |

Send the current XSRF-TOKEN cookie value as X-XSRF-TOKEN on mutation
requests. Fetch /api/auth/csrf again after login/register/logout rotates the
cookie. The signed JWT is stored in the HttpOnly HERITAGE_SESSION cookie rather
than localStorage, defaults to a 30-minute expiry, and must correspond to an
unexpired and unrevoked MySQL session. Login errors do not distinguish unknown
emails from invalid passwords. Existing health/readiness and API documentation
remain public and readiness still refers to the RAG service.

## Verification and limits

- Run `mvn -f backend/pom.xml verify` (H2 in MySQL compatibility mode).
- Run `npm test` and `npm run build` inside frontend.
- CI uses MySQL 8.4 for actual Java → FastAPI HTTP and browser tests with
  deterministic RAG fixtures. A live Groq test and manual source review are
  separate local merge gates.
- Verify register/login, incorrect password, duplicate email, unauthenticated
  chat, sign-out, session revocation, and English/Telugu queries.
- Browser conversation history is scoped by account but is still stored in the
  local browser. The browser's storage can be inspected by someone with access
  to the device. Phase 4.5 will move chat history and feedback to MySQL with
  authenticated ownership checks; it is not implemented yet.
- This is a loopback development configuration. Public deployment needs HTTPS,
  HERITAGE_COOKIE_SECURE=true, rate limiting, account verification/recovery,
  secure secret management, database backups and monitoring. Authentication
  does not secure the legacy standalone Streamlit UI or internal FastAPI if
  those services are exposed separately. Keep both backend services private.
