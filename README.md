# PredictAI — Intelligent Customer Churn Prediction Platform

PredictAI is a production-oriented **Customer Churn Prediction Platform** built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, **Alembic**, **Scikit-learn**, **XGBoost**, **SHAP**, and **Docker**.

---

## Architecture Overview

PredictAI follows a **modular monolith** architecture with strict layer separation:

- **API Layer (`app/api/`):** Versioned REST endpoints (`/api/v1`), Pydantic v2 validation, and JWT + RBAC dependencies (`admin` / `analyst`).
- **Service Layer (`app/services/`):** Business rules, transaction boundaries (`commit`/`rollback`), CSV ingestion orchestration, inference, and analytics.
- **Repository Layer (`app/repositories/`):** Pure SQLAlchemy 2.0 `select()` queries and flush-only persistence.
- **Database Layer (`app/db/`, `app/models/`, `alembic/`):** PostgreSQL connectivity, ORM models (`customers`, `customer_churn_labels`, `prediction_history`, `users`), and Alembic migrations.
- **ML Layer (`app/ml/`, `ml_training/`):**
  - Offline training (`ml_training/src/`) is decoupled from the FastAPI runtime: stratified 80/20 split, `StratifiedKFold` CV selection across Logistic Regression, Random Forest, and XGBoost, single hold-out evaluation, and versioned `joblib` + JSON artifacts.
  - Production inference (`app/ml/`) caches the fitted `Pipeline` in memory (`ModelLoader`) and computes SHAP feature contributions (`ShapExplainer`).

---

## Tech Stack

- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2
- **Database:** PostgreSQL 17/19, SQLAlchemy 2.0, psycopg 3, Alembic
- **Auth & Security:** PyJWT (HS256), `pwdlib` (Argon2id), role-based access control (`admin`, `analyst`)
- **Machine Learning:** Pandas, NumPy, Scikit-learn, XGBoost, SHAP
- **Testing & Infra:** Pytest, HTTPX, Docker, Docker Compose

---

## Quickstart with Docker Compose (Recommended)

1. **Create `.env` from the template:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` and set strong values for `POSTGRES_PASSWORD` and `JWT_SECRET_KEY` (at least 32 characters).

2. **Build and start PostgreSQL + FastAPI:**
   ```powershell
   docker compose up -d --build
   ```
   The API entrypoint automatically runs `alembic upgrade head` once PostgreSQL is healthy, then starts Uvicorn on port `8000`.

3. **Verify health and open Swagger UI:**
   - Liveness: `http://localhost:8000/api/v1/health`
   - Readiness (DB): `http://localhost:8000/api/v1/health/ready`
   - Interactive Docs: `http://localhost:8000/docs`

4. **Seed an initial Admin user (optional, for CSV upload & customer deletion):**
   ```powershell
   docker compose exec -e ADMIN_EMAIL=admin@predictai.com -e ADMIN_PASSWORD=StrongAdminPassword123! api python -m scripts.seed_admin
   ```

---

## Local Development Setup (Windows PowerShell)

1. **Create and activate virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Configure `.env`:**
   Copy `.env.example` to `.env` and set `DATABASE_URL` and `JWT_SECRET_KEY` (`>= 32` characters).

3. **Apply Alembic migrations:**
   ```powershell
   alembic upgrade head
   ```

4. **Start the API server:**
   ```powershell
   uvicorn app.main:app --reload
   ```

---

## Offline ML Training Workflow

After ingesting labeled customer data (e.g. IBM Telco CSV via `POST /api/v1/datasets/upload`):

```powershell
# Local
python -m ml_training.src.train

# Inside Docker
docker compose exec api python -m ml_training.src.train
```

Artifacts are saved to `ml_training/artifacts/` (persisted across container restarts via the `predictai_artifacts` volume).

---

## Running Tests

### Local Pytest Suite
```powershell
.\venv\Scripts\python.exe -m pytest -v
```

### Isolated Docker Pytest Suite
Run tests inside Docker against a dedicated `predictai_test` database (never touching the persistent `predictai` database):

```powershell
docker compose exec -T db psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS predictai_test;"
docker compose exec -T db psql -U postgres -d postgres -c "CREATE DATABASE predictai_test;"
docker compose run --rm -e POSTGRES_DB=predictai_test api python -m pytest -v
```

---

## API Overview

| Group | Endpoints | Access |
|---|---|---|
| Health | `GET /`, `GET /api/v1/health`, `GET /api/v1/health/ready` | Public |
| Auth | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | Register/Login public; `/me` authenticated |
| Customers | `GET`, `POST`, `PUT` `/api/v1/customers*`; `DELETE /api/v1/customers/{id}` | `admin` + `analyst` (`DELETE` is `admin` only) |
| Datasets | `POST /api/v1/datasets/upload` | `admin` only |
| Predictions | `POST /api/v1/predictions/single`, `/batch`, `GET /history`, `GET /explain/global` | `admin` + `analyst` |
| Analytics | `GET /api/v1/analytics/overview`, `/churn-by-contract`, `/churn-by-tenure` | `admin` + `analyst` |

See [docs/API_EXAMPLES.md](docs/API_EXAMPLES.md) for complete request/response examples.
