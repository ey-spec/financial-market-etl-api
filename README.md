# Financial Market Data Pipeline (Phase 1)

Automated batch ETL pipeline for daily financial market OHLCV data (Twelve Data & EODHD) into a PostgreSQL star schema, orchestrated by Apache Airflow with data quality checks, materialized views, analytical SQL queries, and price charting.

---

## Architecture Overview

1. **Extract (`fetch_batch`)**: Fetches historical or incremental daily OHLCV bars within configured per-minute rate limits and daily credit budgets (`ops.api_usage`), landing raw HTTP responses in `staging.stg_api_responses`.
2. **Validate (`validate_batch`)**: Validates HTTP status, JSON structure, symbol match, and field types from the landing table without re-calling external APIs.
3. **Save Raw (`save_raw_batch`)**: Persists valid responses unchanged in the append-only `raw.raw_responses` (`JSONB`) table and invalid responses in `raw.quarantine`.
4. **Transform (`transform_batch`)**: Parses raw JSON, deduplicates by `(symbol, trade_date)`, rejects invalid bars, flags missing optional values, and computes daily return, moving averages, volume averages, rolling volatility, cumulative return, and rolling high/low into `staging.stg_daily_prices`.
5. **Load (`load_batch`)**: Upserts dimensions (`analytics.dim_symbol`, `analytics.dim_date`) and facts (`analytics.fact_daily_prices`) transactionally and advances `ops.symbol_watermark`.
6. **Quality Checks (`run_quality_checks`)**: Audits null counts, invalid values, duplicate keys, invalid rate, trading-day gaps, and row-count balance into `ops.quality_results`.
7. **Refresh Views (`analytics.refresh_materialized_views`)**: Concurrently refreshes the 4 materialized views when quality is `pass` or `warn`.

---

## Prerequisites

- **Python** `3.12` and [`uv`](https://docs.astral.sh/uv/)
- **Docker** and **Docker Compose** (for PostgreSQL 16 + Apache Airflow 2.11)

---

## Setup & Configuration

1. Copy the example environment file and fill in your credentials and API keys:
   ```bash
   cp .env.example .env
   ```
   Key settings in `.env`:
   - `PROVIDERS__TWELVEDATA__API_KEY` (and optional `PROVIDERS__EODHD__API_KEY`)
   - `SYMBOLS`, `START_DATE`, `SYMBOL_EXCHANGES`, `EXCHANGE_SCHEDULES`, `EXCHANGE_TRADING_DAYS`
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_HOST_PORT`
   - `ANALYTICS_READER_PASSWORD`, `ETL_WRITER_PASSWORD`
   - `AIRFLOW_DB_NAME`, `AIRFLOW_DB_USER`, `AIRFLOW_DB_PASSWORD`, `AIRFLOW_ADMIN_USER`, `AIRFLOW_ADMIN_PASSWORD`, `AIRFLOW_FERNET_KEY`

2. Install Python dependencies locally:
   ```bash
   uv sync
   ```

---

## Running with Docker & Airflow

Start PostgreSQL, run schema migrations automatically (`etl-migrate`), initialize Airflow (`airflow-init`), and start the webserver & scheduler:

```bash
docker compose up -d --build
```

- **Airflow UI**: `http://localhost:8080` (DAG ID: `market_data_pipeline`, scheduled `0 22 * * 1-5` UTC)
- **Trigger parameters**:
  - `mode`: `incremental` (default), `backfill` (requires `start_date` and `end_date`), or `reprocess` (requires `source_run_id` or `start_date` + `end_date`)
  - `symbols`: optional comma-separated subset (e.g. `AAPL,MSFT`)

Stop the stack (preserving PostgreSQL data in named volumes `etl_pgdata` and `airflow_pgdata`):

```bash
docker compose down
```

---

## Local CLI Usage

### 1. Apply Database Migrations Manually
```bash
uv run python -m etl.migrate
```

### 2. Run the Pipeline Once
```bash
# Incremental run (uses watermarks)
uv run python -m scripts.dev_run_once

# Historical backfill
uv run python -m scripts.dev_run_once --mode backfill --start 2024-01-01 --end 2024-12-31

# Reprocess from stored raw responses (no external API calls)
uv run python -m scripts.dev_run_once --mode reprocess --start 2024-01-01 --end 2024-12-31
```

### 3. Inspect Run History, Quality Reports, and Analytical SQL Queries
All read commands connect with the least-privilege `analytics_reader` role:

```bash
# List recent runs (UC-13)
uv run python -m scripts.inspect_runs runs --limit 20

# Inspect one run and per-symbol counters (UC-13)
uv run python -m scripts.inspect_runs run <run_uuid>

# View data-quality report for a run (UC-14)
uv run python -m scripts.inspect_runs quality <run_uuid>

# Execute analytical SQL queries from sql/ (UC-15)
uv run python -m scripts.inspect_runs query top_gainers_losers
uv run python -m scripts.inspect_runs query monthly_avg_volume
uv run python -m scripts.inspect_runs query rolling_returns
uv run python -m scripts.inspect_runs query best_worst_days
uv run python -m scripts.inspect_runs query moving_average_crosscheck
```

### 4. Generate Price & Moving-Average Charts
Reads from `analytics.fact_daily_prices` using `analytics_reader` (`UC-16`):

```bash
uv run python -m scripts.view_chart --symbol AAPL --start 2024-01-01 --end 2024-12-31 --volume --format png
uv run python -m scripts.view_chart --symbol AAPL --start 2024-01-01 --end 2024-12-31 --format html
```

---

## Tests, Linting, and Type Checking

### ETL Package
```bash
uv run pytest
uv run ruff check .
uv run mypy
```

### Dashboard Backend (`backend/`)
Reads from PostgreSQL using the least-privilege `analytics_reader` role:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Verification
pytest -v
ruff check .
mypy app
```

### Dashboard Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev       # http://localhost:5173 (proxies /api, /health, /ready to 127.0.0.1:8000)

# Verification
npm test
npm run lint
npm run build
```

### Full Stack via Docker Compose
```bash
docker compose up -d --build
```
- **Dashboard UI**: `http://localhost:3000`
- **Backend API & OpenAPI Docs**: `http://localhost:8000/docs`
- **Airflow UI**: `http://localhost:8080`

For full details on the layered dashboard architecture, endpoints, and polling behavior, see [docs/DASHBOARD_ARCHITECTURE.md](docs/DASHBOARD_ARCHITECTURE.md).
