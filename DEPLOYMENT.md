# Retention Intelligence — Production Deployment Guide

This document specifies the deployment architecture, configuration, database initialization, security considerations, and operational procedures for deploying the **Retention Intelligence** AI Student Success & Retention platform to a production environment.

---

## 1. System Requirements

| Component | Minimum Specification | Recommended Specification |
| :--- | :--- | :--- |
| **Operating System** | Linux (Ubuntu 22.04 LTS / Debian 12 / RHEL 9) or macOS | Ubuntu 22.04 LTS |
| **Python Runtime** | Python 3.11.x | Python 3.11.16 |
| **Node.js Runtime** | Node.js 18.x or 20.x LTS | Node.js 20.x LTS with npm 10+ |
| **Memory (RAM)** | 2 GB available RAM | 4 GB+ RAM |
| **CPU** | 2 vCPU cores | 4 vCPU cores |
| **Database** | SQLite 3.35+ (Dev/Staging) or PostgreSQL 14+ (Prod) | PostgreSQL 16+ |
| **Disk Storage** | 2 GB free disk space | 10 GB+ SSD |

---

## 2. Environment Variables & Configuration

Configuration is managed via environment variables. Copy `.env.example` to `.env` in the root directory:

```bash
cp .env.example .env
```

### Complete Environment Variable Reference

| Variable Name | Default Value | Description | Production Guidance |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | Runtime environment (`development` or `production`) | Set to `production` in live deployments. |
| `HOST` | `127.0.0.1` | Network interface for FastAPI to bind | `0.0.0.0` in containerized environments. |
| `PORT` | `8000` | Port for FastAPI backend service | `8000` or port assigned by orchestrator. |
| `LOG_LEVEL` | `INFO` | Logger verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) | `INFO` or `WARNING`. |
| `DATABASE_URL` | `sqlite:///data/retention.db` | SQLAlchemy database connection string | `postgresql://user:pass@host:5432/retention_db`. |
| `DB_POOL_SIZE` | `10` | SQLAlchemy connection pool size (PostgreSQL) | `10` to `20` depending on concurrency. |
| `DB_MAX_OVERFLOW`| `20` | Max overflow connections above pool size | `20`. |
| `COOKIE_SECURE` | `false` | Restricts session cookie transmission to HTTPS | Set to `true` when terminating TLS/HTTPS. |
| `SESSION_MAX_AGE_SECONDS` | `604800` | Session lifetime in seconds (default: 7 days) | Set according to institutional session policies. |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated list of allowed frontend origins | Set to the exact deployed SaaS frontend URL(s). |
| `BACKEND_INTERNAL_URL` | `http://127.0.0.1:8000` | Internal backend URL used by Next.js rewrite proxy | `http://backend:8000` (Docker) or internal DNS. |
| `FRONTEND_URL` | `http://localhost:3000` | Public URL of the Next.js SaaS portal | E.g. `https://retention.institution.edu`. |
| `MPLCONFIGDIR` | `/tmp/matplotlib` | Cache directory for Matplotlib / SHAP | Writable temp directory. |

---

## 3. Database Architecture & Migrations

### 3.1 Relational Schema
The relational database contains **30 tables** organized into core domain partitions:
- **Identity & RBAC**: `users`, `user_sessions`, `audit_log`, `student_advisor_assignments`, `student_counselor_referrals`.
- **Student Data**: `students`, `term_records`, `financial_status`, `student_background` (quarantined demographics), `cohort_context`.
- **Machine Learning & Risk**: `model_versions`, `risk_predictions`, `explanations` (SHAP).
- **Intervention Lifecycle**: `intervention_types`, `recommendations`, `reviews`, `interventions`, `outcomes`, `case_notes`.
- **Institutional Knowledge (RAG)**: `documents`, `document_versions`, `document_chunks`, `recommendation_citations`.
- **Agentic Decision Support**: `llm_runs`, `agent_runs`, `agent_steps`, `action_plans`.
- **Administration & Governance**: `import_batches`, `fairness_reports`, `alembic_version`.

### 3.2 Initializing the Database (Development / SQLite)
```bash
# 1. Activate Python virtual environment
source venv/bin/activate

# 2. Run Alembic migrations to current head
alembic upgrade head

# 3. Seed demo users, holdout students, and institutional decrees
python backend/db/seed.py
```

### 3.3 Migrating to Production PostgreSQL
1. Create a dedicated PostgreSQL database and service user:
   ```sql
   CREATE DATABASE retention_db;
   CREATE USER retention_user WITH ENCRYPTED PASSWORD 'StrongPasswordHere';
   GRANT ALL PRIVILEGES ON DATABASE retention_db TO retention_user;
   ```
2. Update `.env` with the connection string:
   ```env
   DATABASE_URL=postgresql://retention_user:StrongPasswordHere@localhost:5432/retention_db
   ```
3. Execute migrations:
   ```bash
   alembic upgrade head
   ```
4. Seed institutional policy decrees and initial administrative accounts:
   ```bash
   python backend/db/seed.py
   ```

---

## 4. Backend Installation & Service Setup

### 4.1 Dependency Installation
```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 4.2 Verifying Model Weight Integrity
The frozen ML model core must pass SHA-256 cryptographic verification before starting:
```bash
sha256sum -c models/checksums.sha256
```
*(FastAPI automatically enforces this check during startup lifespan and will refuse to boot if any artifact fails).*

### 4.3 Running with Systemd (Production Linux)
Create `/etc/systemd/system/retention-backend.service`:
```ini
[Unit]
Description=Retention Intelligence FastAPI Backend Service
After=network.target postgresql.service

[Service]
Type=simple
User=retention
Group=retention
WorkingDirectory=/opt/retention-intelligence
EnvironmentFile=/opt/retention-intelligence/.env
ExecStart=/opt/retention-intelligence/venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now retention-backend
```

---

## 5. Frontend Installation & Production Build

### 5.1 Installation
```bash
cd frontend
npm ci
```

### 5.2 Building Optimized Static & Server Bundle
```bash
# Set backend internal URL for server-side proxy rewrites
export BACKEND_INTERNAL_URL="http://127.0.0.1:8000"
npm run build
```

### 5.3 Running Frontend Service with Systemd
Create `/etc/systemd/system/retention-frontend.service`:
```ini
[Unit]
Description=Retention Intelligence Next.js SaaS UI
After=network.target retention-backend.service

[Service]
Type=simple
User=retention
Group=retention
WorkingDirectory=/opt/retention-intelligence/frontend
EnvironmentFile=/opt/retention-intelligence/.env
ExecStart=/usr/bin/npm start -- -p 3000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now retention-frontend
```

---

## 6. Local Development Launcher

For local development or evaluation demonstrations, a single executable launcher boots both services concurrently:
```bash
./scripts/run_dev.sh
```
- **Next.js SaaS UI**: `http://localhost:3000`
- **FastAPI Backend**: `http://127.0.0.1:8000` (API docs at `/docs`)
- **Streamlit Playground**: `http://localhost:8501` (`./venv/bin/streamlit run app/app.py`)

Demo credentials:
- **Advisor**: `advisor1` / `advisor123`
- **Admin**: `admin` / `admin123`
- **Counselor**: `counselor1` / `counselor123`

---

## 7. Recommended Production Architecture

```
                                  [ INTERNET ]
                                       │
                                       ▼ (HTTPS :443)
                         ┌───────────────────────────┐
                         │   NGINX / CLOUDFLARE WAF  │
                         │   (TLS Termination, Rate  │
                         │    Limiting, Compression) │
                         └─────────────┬─────────────┘
                                       │
                    ┌──────────────────┴──────────────────┐
                    ▼ (Internal Proxy)                    ▼ (Internal Proxy /api/*)
      ┌───────────────────────────┐         ┌───────────────────────────┐
      │     NEXT.JS 14 SAAS UI    │         │     FASTAPI BACKEND       │
      │   (Node.js Cluster :3000) │────────▶│    (Uvicorn Workers :8000)│
      └───────────────────────────┘         └─────────────┬─────────────┘
                                                          │
                                         ┌────────────────┴────────────────┐
                                         ▼                                 ▼
                          ┌─────────────────────────────┐   ┌─────────────────────────────┐
                          │   POSTGRESQL 16 (DATABASE)  │   │     FROZEN ML CORE & RAG    │
                          │   • 30 Relational Tables    │   │     • Calibrated XGBoost    │
                          │   • Connection Pool: 10-30  │   │     • SHA-256 Checksums OK  │
                          │   • Row-Level Caseload RBAC │   │     • 128-dim Vector Chunks │
                          └─────────────────────────────┘   └─────────────────────────────┘
```

### Production Platform Recommendations
1. **Containerized Multi-Service Deployment (Recommended)**:
   - Deploy using **Docker Compose** or **AWS ECS / Google Cloud Run / DigitalOcean Kubernetes**.
   - Fronted by an Nginx or Cloudflare ingress proxy handling TLS 1.3 certificates and DDoS mitigation.
2. **Database Hosting**:
   - Managed **AWS RDS for PostgreSQL** or **GCP Cloud SQL for PostgreSQL** with automated daily snapshots and point-in-time recovery.
3. **Session & Security Compliance**:
   - `COOKIE_SECURE=true` ensures session tokens are marked `Secure`, `HttpOnly`, and `SameSite=Lax`.
   - All internal student PII stays within the institutional VPC boundary; RAG vector embeddings and XGBoost scoring execute 100% locally in-process with zero data egress.

---

## 8. Health Checks & Verification Procedures

### 8.1 API Health Probes
```bash
# Infrastructure probe (load balancer health check)
curl -s http://127.0.0.1:8000/health
# Response: {"status":"ok","version":"2.1.0","integrity_verified":true}

# Model inspection probe
curl -s http://127.0.0.1:8000/api/health
# Response: {"status":"ok","version":"2.1.0","models":["early","full"],"integrity_verified":true}
```

### 8.2 Automated Test Suite
Run the full 71-test regression suite to certify the deployment:
```bash
./venv/bin/pytest tests/
```
Expected output:
```text
============================= 71 passed in 54.97s ==============================
```

---

## 9. Security Audit & Invariants Checklist

- [x] **Zero Autonomous AI Actions**: All action plans and GenAI outputs are drafted strictly in `pending_review` state, requiring authorized human advisor review with a mandatory $\ge 5$-character justification note.
- [x] **Protected Demographic Firewall**: Gender, Age at Enrollment, Nationality, Special Educational Needs, and Parental Background are strictly stripped before reaching any LLM prompt.
- [x] **Frozen Model Weights Invariant**: Model weights in `models/` are cryptographically verified via SHA-256; automated retraining and autonomous threshold shifts are strictly prohibited.
- [x] **Small-Group Privacy Suppression**: All cohort analytics and efficacy metrics with sample size $N < 5$ are masked to prevent student re-identification.
- [x] **Input Validation & SQL Injection Prevention**: Parameterized queries via SQLAlchemy ORM; Pydantic validation across all incoming request payloads.
- [x] **Stack Trace Sanitization**: Global exception handler logs full errors internally and serves sanitized `500` messages to prevent architecture leakage.

---

## 10. Troubleshooting & Common Issues

| Symptom | Probable Cause | Corrective Action |
| :--- | :--- | :--- |
| **Backend refuses to boot with `RuntimeError: CRITICAL SECURITY ERROR`** | One or more model artifacts failed SHA-256 checksum verification. | Run `sha256sum -c models/checksums.sha256` to identify modified file. Restore exact model weights from git history (`git checkout models/`). |
| **Login fails with HTTP 401** | Incorrect credentials or expired session. | Verify username/password. Default demo users: `advisor1` / `advisor123`, `admin` / `admin123`. |
| **Next.js `/api/*` requests return HTTP 502 / Connection Refused** | Next.js rewrite cannot connect to FastAPI backend. | Ensure backend is running on `127.0.0.1:8000` or verify `BACKEND_INTERNAL_URL` in `.env`. |
| **Session cookie not stored in browser** | `COOKIE_SECURE=true` while accessing site over unencrypted HTTP. | Set `COOKIE_SECURE=false` for non-TLS development or access via HTTPS (`https://`). |
| **Alembic migration fails on SQLite** | Schema already up to date or locking conflict. | Verify revision with `alembic current`. Clean state is tracked at revision `fa78282734d0`. |
