# Financial Market Analytics Dashboard Architecture

## 1. Layered Architecture

The dashboard extension preserves the existing `etl/` pipeline untouched and introduces a strict 6-layer architecture:

1. **Layer 1 — Data Layer (`backend/app/core/`)**
   - `config.py`: Reuses `etl.db.AnalyticsReaderSettings` when `etl` is on `PYTHONPATH` (with an identical fallback model) so `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, and `ANALYTICS_READER_PASSWORD` remain a single source of truth.
   - `database.py`: Manages a `psycopg_pool.ConnectionPool` authenticating strictly as `analytics_reader` with `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY` and configurable `statement_timeout`.
   - `dependencies.py` & `exceptions.py`: Dependency injection factories, `X-Request-ID` propagation, and uniform JSON error responses (`error.code`, `error.message`, `error.details`, `error.request_id`).

2. **Layer 2 — Repository Layer (`backend/app/repositories/`)**
   - `SymbolsRepository` (`symbols_repository.py`): Queries `analytics.dim_symbol` and `ops.symbol_watermark`.
   - `PricesRepository` (`prices_repository.py`): Queries `analytics.fact_daily_prices` with allow-listed `ORDER BY` column mapping and parameterized filters.
   - `AnalyticsRepository` (`analytics_repository.py`): Queries `analytics.mv_top_movers_30d`, `analytics.mv_monthly_volume`, `analytics.mv_best_worst_days`, `analytics.mv_symbol_volume_stats`, and the documented `LAG` window query from `sql/03_rolling_returns.sql`.
   - `PipelineRunsRepository` (`pipeline_runs_repository.py`): Queries `ops.pipeline_runs` and `ops.pipeline_run_symbols`.
   - `DataQualityRepository` (`data_quality_repository.py`): Queries `ops.quality_results` and run-level quality summaries.
   - `SystemRepository` (`system_repository.py`): Queries `ops.api_usage`, `ops.symbol_watermark`, and latest successful run timestamps.

3. **Layer 3 — Service / Business Logic Layer (`backend/app/services/`)**
   - `MarketOverviewService` (`overview_service.py`)
   - `SymbolService` (`symbols_service.py`)
   - `MarketDataService` (`market_data_service.py`) — date-range validation, normalized multi-symbol returns (`(close / base_close) - 1`), and CSV export with formula neutralization.
   - `FinancialAnalyticsService` (`analytics_service.py`)
   - `PipelineMonitoringService` (`pipeline_monitoring_service.py`)
   - `DataQualityService` (`data_quality_service.py`) — explicitly preserves `unavailable` / `skipped` status without falsely marking missing checks as `pass`.
   - `SystemHealthService` (`system_health_service.py`)

4. **Layer 4 — API / Presentation Backend Layer (`backend/app/api/v1/`)**
   - FastAPI routers in `endpoints/` (`overview.py`, `symbols.py`, `market_data.py`, `analytics.py`, `pipeline_runs.py`, `data_quality.py`, `system.py`) and Pydantic schemas in `backend/app/schemas/`.

5. **Layer 5 — Frontend API / Integration Layer (`frontend/src/services/api/`, `frontend/src/hooks/`)**
   - Typed fetch client (`client.ts`, `endpoints.ts`) and domain API modules (`overview.api.ts`, `symbols.api.ts`, `market-data.api.ts`, `analytics.api.ts`, `pipeline.api.ts`, `quality.api.ts`, `system.api.ts`).
   - TanStack Query hooks (`useOverview.ts`, `useSymbols.ts`, `useMarketData.ts`, `useAnalytics.ts`, `usePipelineRuns.ts`, `useDataQuality.ts`, `useSystemHealth.ts`).

6. **Layer 6 — Frontend UI Layer (`frontend/src/layouts/`, `frontend/src/pages/`, `frontend/src/components/`)**
   - Seven dark terminal-styled pages: `OverviewPage`, `MarketExplorerPage`, `SymbolDetailsPage`, `AnalyticsPage`, `PipelineMonitoringPage`, `DataQualityPage`, and `SystemStatusPage`.

---

## 2. Backend REST API Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Process liveness check (no DB access) |
| `GET` | `/ready` | PostgreSQL `analytics_reader` readiness check (`200` or `503`) |
| `GET` | `/api/v1/overview` | KPI cards, top movers, latest pipeline summary, latest records |
| `GET` | `/api/v1/overview/market-trend` | Normalized return series for comparing multiple symbols |
| `GET` | `/api/v1/symbols` | Paginated, filterable symbol list from `analytics.dim_symbol` |
| `GET` | `/api/v1/symbols/exchanges` | Distinct exchanges |
| `GET` | `/api/v1/symbols/{symbol}` | Single symbol metadata and watermarks |
| `GET` | `/api/v1/symbols/{symbol}/prices` | Daily OHLCV + computed metrics (preliminary excluded unless `include_preliminary=true`) |
| `GET` | `/api/v1/market-data` | Server-side search, filter, sort, and pagination across `fact_daily_prices` |
| `GET` | `/api/v1/market-data/export` | CSV download matching active filters |
| `GET` | `/api/v1/analytics/top-movers` | Top gainers and losers from `mv_top_movers_30d` |
| `GET` | `/api/v1/analytics/monthly-volume` | Monthly volume metrics from `mv_monthly_volume` |
| `GET` | `/api/v1/analytics/best-worst-days` | Top 5 best/worst daily returns from `mv_best_worst_days` |
| `GET` | `/api/v1/analytics/volume-stats` | Symbol volume stats from `mv_symbol_volume_stats` |
| `GET` | `/api/v1/analytics/rolling-returns` | 7-row and 30-row rolling returns via `LAG` window SQL |
| `GET` | `/api/v1/runs` | Filterable, paginated pipeline execution history (`ops.pipeline_runs`) |
| `GET` | `/api/v1/runs/{run_id}` | Run execution detail and per-symbol counters |
| `GET` | `/api/v1/runs/{run_id}/symbols` | Per-symbol execution breakdown for a run |
| `GET` | `/api/v1/runs/{run_id}/quality` | All data quality check results for a run |
| `GET` | `/api/v1/quality/summary` | Overall quality status, latest run breakdown, and run history |
| `GET` | `/api/v1/quality/checks` | Filterable, paginated quality check results across runs and symbols |
| `GET` | `/api/v1/system/status` | API/DB readiness, latest successful run, trading dates, `ops.api_usage`, watermarks |

---

## 3. Environment Variables

Backend (`backend/` reads from root `.env` or environment):
- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `ANALYTICS_READER_PASSWORD` (reused from ETL configuration)
- `CORS_ORIGINS` (comma-separated allowed browser origins)
- `DB_POOL_MIN_SIZE`, `DB_POOL_MAX_SIZE`, `DB_STATEMENT_TIMEOUT_MS`
- `DEFAULT_PRICE_RANGE_DAYS`, `MAX_PRICE_RANGE_DAYS`, `MAX_EXPORT_ROWS`

Frontend (`frontend/`):
- `VITE_API_BASE_URL` (optional; blank uses same-origin `/api` proxy in Vite dev and Nginx prod)
- `VITE_API_PROXY_TARGET` (optional Vite dev proxy target, default `http://127.0.0.1:8000`)

---

## 4. Automatic Data Refresh

TanStack Query polls read endpoints every 45 seconds (`DEFAULT_POLL_INTERVAL_MS = 45_000`) and refetches on window focus. The top bar also provides a manual **Refresh** button that invalidates all active queries and visibly distinguishes:
- **Last ETL Run** (`as_of` — `ended_at` of the latest successful pipeline run)
- **Last UI Refresh** (client-side TanStack Query `dataUpdatedAt`)
- **Latest Trading Date** (displayed in Overview and System Status)

Because the ETL ingests daily batch OHLCV bars, updates appear automatically on the next polling cycle or manual refresh without claiming live intraday streaming.
