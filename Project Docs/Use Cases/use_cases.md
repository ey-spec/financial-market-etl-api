# Use Case Specifications (Narrative)

**Project:** Financial Market Data Pipeline and ETL REST API Platform
**Scope:** 41 use cases in 3 parts, matching the 3 use case diagrams.

| Part | Diagram | Use cases |
|---|---|---|
| A | Phase 1: Financial Market Data Pipeline | UC-01 to UC-16 |
| B | Phase 2: ETL REST API | UC-17 to UC-29 |
| C | Phase 2: DevOps, CI/CD and Monitoring | UC-30 to UC-41 |

## How to read each use case

- **Actors:** who starts it (primary) and who helps it (secondary).
- **Preconditions:** what must be true before it starts.
- **Main flow:** the normal "happy path", step by step.
- **Alternative / exception flows:** what happens when something goes differently.
- **Postconditions:** what is true after it finishes.
- **Relationships:** `include` (always runs the other use case), `extend` (runs it only sometimes), `generalization` (is a specific kind of).
- **Source:** the user story or stories the use case comes from.

---

# Part A: Phase 1, Financial Market Data Pipeline

## UC-01: Run Pipeline (abstract)

| Field | Detail |
|---|---|
| **Actors** | Airflow Scheduler, Data Engineer (through its specializations UC-02 and UC-03) |
| **Description** | The common workflow shared by every run that fetches new data: fetch, validate, store raw, transform, load, check quality, refresh views. It is never started directly. |
| **Preconditions** | Database migrations applied. Configuration is valid (API key, symbol list, limits). No other run is active (`max_active_runs = 1`). |
| **Includes** | UC-05, UC-06, UC-08, UC-09, UC-10, UC-11, UC-12 |
| **Specialized by** | UC-02 Daily Incremental Run, UC-03 Historical Backfill |
| **Source** | E4-US2, E4-US5, E4-US7, E4-US8 |

**Main flow**
1. `start_run` creates the run record (status `running`) with a run ID, and plans the symbol batches. Order: deferred symbols first, then symbols with no watermark, then the oldest watermarks.
2. For each batch, the system runs Fetch Market Data, Validate Responses, Store Raw Responses, Transform Data, and Load into Analytics DB.
3. The system runs Run Quality Checks on the data loaded by this run.
4. The system runs Refresh Views.
5. `finalize_run` sums the per-symbol counters into the run totals, sets the end time, and sets the final status.

**Alternative / exception flows**
- **A1, a batch fails:** only that batch stops. Other batches continue. The failed symbols are marked `failed` and the run ends `failed`.
- **A2, nothing was loaded** (all deferred, no new data, or failed): quality checks are skipped (`quality_status = skipped`) and views are not refreshed.
- **A3, quality fails:** views are not refreshed, the run ends `failed`, and the committed data is kept.
- **A4, daily API credits exhausted:** remaining symbols are marked `deferred`. The run is still `success`.

**Postconditions:** the run has a final status (`success` or `failed`) and a quality status (`pass`, `warn`, `fail`, or `skipped`). Totals are stored in `pipeline_runs`.

---

## UC-02: Daily Incremental Run

| Field | Detail |
|---|---|
| **Actors** | Airflow Scheduler (primary) |
| **Description** | Automatically fetches only the new market data after each symbol's last loaded date (the watermark). |
| **Preconditions** | The schedule is enabled (default: 22:00 UTC, Monday to Friday). |
| **Generalization** | Is a kind of UC-01 Run Pipeline |
| **Source** | E1-US2, E4-US3 |

**Main flow**
1. The scheduler creates a run (`trigger_type = scheduled`, `mode = incremental`).
2. For each symbol, the system reads the watermark and requests only dates after it (watermark + 1 day).
3. The system continues with the Run Pipeline flow (UC-01).

**Alternative / exception flows**
- **A1, symbol has no watermark:** it is treated as a backfill from the configured start date.
- **A2, no new data for a symbol:** status `no_new_data`, the watermark is unchanged, the run continues.
- **A3, today's bar is not final yet:** it is flagged `has_preliminary_bar` and the watermark stays at the last finished day.
- **A4, missed schedule:** no flood of past runs (`catchup = False`). The next run fetches everything after each watermark, so nothing is lost.

**Postconditions:** each symbol is up to date, or its status explains why not.

---

## UC-03: Historical Backfill

| Field | Detail |
|---|---|
| **Actors** | Data Engineer (primary) |
| **Description** | Loads history for a past date range, in one run for the whole range. |
| **Preconditions** | Parameters are valid: start date not after end date, end date not in the future, symbols in the configured list. |
| **Generalization** | Is a kind of UC-01 Run Pipeline |
| **Source** | E1-US1, E4-US6 |

**Main flow**
1. The Data Engineer triggers the DAG with `mode = backfill`, `start_date`, `end_date`, and optional `symbols`.
2. The system validates the parameters before any API call.
3. The explicit dates override the watermark. Long ranges are split into chunks (the API allows at most 5000 points per request).
4. The system continues with the Run Pipeline flow (UC-01).

**Alternative / exception flows**
- **A1, invalid parameters:** the run fails at `start_run` with a clear message. No API call is made.
- **A2, one symbol fails after all retries:** the other symbols are still processed.
- **A3, run twice for the same range:** the data is identical, with no duplicates (idempotent).

**Postconditions:** history is loaded. The watermark never moves backward. Later metrics are recalculated if older rows changed.

---

## UC-04: Reprocess from Raw Data

| Field | Detail |
|---|---|
| **Actors** | Data Engineer (primary) |
| **Description** | Rebuilds the analytics data for a range from stored raw responses, with no API call. Used to repair data or apply new metric settings. |
| **Preconditions** | Raw responses exist for the range or the source run. |
| **Source** | E4-US6, E2-US7 |

**Main flow**
1. The Data Engineer triggers a run with `mode = reprocess` and a date range or a `source_run_id`.
2. The system skips fetch, validate, and store raw. No API request is made and no credit is used.
3. Transform reads the raw rows (`purpose = 'primary'` only).
4. The system runs Load into Analytics DB, Run Quality Checks, and Refresh Views.

**Alternative / exception flows**
- **A1, no raw rows for the range:** the transform finishes with zero rows and no error.
- **A2, quality fails:** same as UC-01 A3.

**Postconditions:** staging and fact rows carry the new run ID. Raw rows keep the original run ID. Running it twice gives identical data.

---

## UC-05: Fetch Market Data

| Field | Detail |
|---|---|
| **Actors** | Market Data Provider (secondary; the external API) |
| **Description** | Calls the provider's REST API for each symbol within its rate limits, retrying temporary failures. |
| **Preconditions** | API key and limits are configured. Daily credits remain. |
| **Included by** | UC-01 |
| **Source** | E1-US1 to E1-US4, E4-US5 |

**Main flow**
1. The system groups symbols into batches (up to 8 credits per minute for Twelve Data).
2. Before every call, the system reserves one credit atomically in `api_usage`.
3. The system calls the `time_series` endpoint with `interval=1day`.
4. The system saves each response, unchanged, in the landing table `stg_api_responses`.
5. After each batch, the system waits the configured pause (60 s) before the next one.

**Alternative / exception flows**
- **A1, timeout, 429, or 5xx:** retry with exponential backoff (base × 2^(attempt−1) plus jitter, capped). Every retry also reserves a credit.
- **A2, 400 or 404 for a symbol:** no retry. That symbol is marked `failed` and the run continues.
- **A3, 401 or 403 (bad key):** no retry. The task fails immediately, because every symbol would fail the same way.
- **A4, daily limit reached (800 credits):** no call is made. Remaining symbols are marked `deferred` and are taken first in the next run.

**Postconditions:** responses are in the landing table, and credit usage is recorded.

---

## UC-06: Validate Responses

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Checks the HTTP status and the payload structure of every response. It never calls the API again. |
| **Preconditions** | Responses exist in the landing table. |
| **Includes / Extended by** | Included by UC-01. Extended by UC-07 Quarantine Invalid Response. |
| **Source** | E1-US5 |

**Main flow**
1. The system reads each landing row.
2. It checks the HTTP status is 200 and `status = ok`.
3. It checks `meta` and `values[]` exist, `meta.symbol` matches the request, and every entry has datetime, open, high, low, close, and volume of the expected types.
4. The system marks the row `valid`.

**Alternative / exception flows**
- **A1, validation fails** (including an error message hidden inside a 200 response): extension point, see UC-07.
- **A2, empty `values[]` or the provider's "no data for this range" reply:** logged as zero rows. The symbol is `no_new_data`. Nothing is quarantined.

**Postconditions:** each landing row is `valid` or `invalid`.

---

## UC-07: Quarantine Invalid Response

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Saves a response that failed validation so it can be inspected, without letting it reach raw or analytics data. |
| **Relationship** | Extends UC-06, only when validation fails |
| **Source** | E1-US5 |

**Main flow**
1. The system saves the response body as text in `raw.quarantine`, with run ID, symbol, fetch time, endpoint, HTTP status, and a specific failure reason.
2. The symbol status is set to `quarantined`.
3. The batch continues with the other symbols.

**Alternative / exception flows**
- **A1, body is not valid JSON:** it is still stored (the column is text for this reason).

**Postconditions:** the bad response is kept for inspection and is never read by the transformation. The run is not failed only because of quarantine.

---

## UC-08: Store Raw Responses

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Copies every valid response into the append-only `raw` layer as JSONB, with metadata. |
| **Preconditions** | Responses are marked `valid`. |
| **Included by** | UC-01 |
| **Source** | E1-US6, E3-US2 |

**Main flow**
1. The system inserts each valid response into `raw.raw_responses` with symbol, fetch time (UTC), run ID, provider, `purpose`, endpoint, request parameters, HTTP status, `has_preliminary_bar`, and the JSON payload.
2. The system never stores the API key in the endpoint or parameters.

**Alternative / exception flows**
- **A1, retried step:** the unique `landing_id` with `ON CONFLICT DO NOTHING` prevents duplicates.
- **A2, database write fails:** the transaction rolls back and the error is logged with the run ID.

**Postconditions:** raw rows are permanent. No job updates or deletes them (a trigger blocks it).

---

## UC-09: Transform Data (clean + metrics)

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Reads from the raw layer, parses and cleans the data, and calculates the financial metrics. |
| **Preconditions** | Raw rows exist for the run (or the reprocess range). |
| **Included by** | UC-01 |
| **Source** | E2-US1, E2-US2, E2-US3, E2-US7 |

**Main flow**
1. The system clears its own staging rows for this run and batch.
2. It reads raw rows (`purpose = 'primary'`) and parses JSON into typed columns.
3. It removes duplicates by (symbol, trade date), keeping the latest fetch time.
4. It rejects invalid rows (missing close, price ≤ 0, volume < 0, high < low) and flags rows with missing optional values.
5. It reads up to 31 prior rows per symbol from the fact table as lookback context.
6. It calculates daily return, moving averages (7 and 30), rolling volume averages, rolling 30-day volatility, cumulative return, and rolling high and low.
7. It writes the result to `stg_daily_prices`, tagging each row `new` or `recalculated`.

**Alternative / exception flows**
- **A1, malformed record:** that record is rejected and counted. The others continue.
- **A2, a past row was revised:** the next rows within the window are recalculated.
- **A3, no raw rows:** it finishes with zero rows and no error.

**Postconditions:** staging holds clean, typed rows with metrics. Counters for extracted, rejected, and duplicates removed are set per symbol.

---

## UC-10: Load into Analytics DB

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Upserts staged rows into the star schema in one transaction per symbol batch. |
| **Preconditions** | Staging rows exist for the batch. |
| **Included by** | UC-01 |
| **Source** | E3-US5, E3-US6 |

**Main flow**
1. The system creates any missing `dim_symbol` and `dim_date` rows.
2. It runs one set-based `INSERT ... ON CONFLICT DO UPDATE` into `fact_daily_prices`.
3. It moves the watermark to the latest finished trade date loaded.
4. It commits everything together and sets the inserted, updated, unchanged, and recalculated counters.

**Alternative / exception flows**
- **A1, any error:** the whole transaction rolls back, existing data and the old watermark are untouched, and a separate transaction marks the batch's symbols `failed`.
- **A2, same data loaded twice:** the result is identical (idempotent).
- **A3, row revised** (a preliminary bar replaced by the final bar): the existing row is updated and `is_preliminary` becomes false.

**Postconditions:** history is never deleted. The watermark never moves ahead of the data.

---

## UC-11: Run Quality Checks

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Runs read-only checks on the data loaded by this run and stores the results. |
| **Preconditions** | At least one symbol was loaded. |
| **Included by** | UC-01 |
| **Source** | E2-US4, E2-US5, E2-US6 |

**Main flow**
1. The system checks nulls in required columns, duplicate keys, invalid values (price ≤ 0, volume < 0, high < low), date gaps against the exchange trading calendar, and row-count balance per symbol.
2. It compares each measured value with the warn and fail thresholds from configuration.
3. It stores one result row per check (and per symbol) in `quality_results`.
4. It sets `quality_status` to `pass`, `warn`, or `fail`.

**Alternative / exception flows**
- **A1, nothing loaded:** the step is skipped and `quality_status = skipped`.
- **A2, `fail`:** the run is later marked `failed`, but the committed data is kept.
- **A3, `warn`:** the run stays `success`.

**Postconditions:** results are saved per run and can be queried by run ID.

---

## UC-12: Refresh Views

| Field | Detail |
|---|---|
| **Actors** | None (automatic step) |
| **Description** | Refreshes the materialized views so analytics reflect the latest checked data. |
| **Preconditions** | `quality_status` is `pass` or `warn`, and at least one symbol was loaded. |
| **Included by** | UC-01 |
| **Source** | E3-US8, E4-US8 |

**Main flow**
1. The system calls one `SECURITY DEFINER` function (it runs with its owner's rights, because only a view's owner can refresh it).
2. The function refreshes all materialized views in a defined order, using `CONCURRENTLY` so readers are not blocked.
3. The system reports success per view.

**Alternative / exception flows**
- **A1, quality failed or nothing loaded:** the step is skipped. Views keep their last good data.
- **A2, refresh fails:** previous contents stay readable, the task fails, and the run ends `failed`.

**Postconditions:** views match the latest checked data, or keep the last good data.

---

## UC-13: Review Run History

| Field | Detail |
|---|---|
| **Actors** | Data Engineer |
| **Description** | Looks at past runs to see status, counts, and errors. |
| **Preconditions** | At least one run exists. |
| **Source** | E4-US7 |

**Main flow**
1. The Data Engineer queries `pipeline_runs` (status, quality status, times, totals, errors) and `pipeline_run_symbols` (per-symbol status and counters).
2. They find a run by run ID, which also links to its raw, quarantine, and quality rows.

**Alternative / exception flows**
- **A1, run is still in progress:** totals are not final yet, because only `finalize_run` writes them.

**Postconditions:** none (read-only). In Phase 2 the same information is available through UC-19 to UC-21.

---

## UC-14: Review Quality Report

| Field | Detail |
|---|---|
| **Actors** | Data Engineer, Data Analyst |
| **Description** | Reads the data-quality results of a run to decide whether the data can be trusted. |
| **Preconditions** | The run reached the quality step. |
| **Source** | E2-US5 |

**Main flow**
1. The actor selects a run ID.
2. The system shows pass, warn, and fail counts and lists every non-pass check, with measured value and thresholds.

**Alternative / exception flows**
- **A1, `quality_status = skipped`:** no results exist and the report says so.

**Postconditions:** none (read-only).

---

## UC-15: Run Analytical SQL Queries

| Field | Detail |
|---|---|
| **Actors** | Data Analyst |
| **Description** | Runs the documented SQL queries (window functions and CTEs) on the analytics layer. |
| **Preconditions** | Data is loaded. The analyst connects with the read-only `analytics_reader` role. |
| **Source** | E3-US7 |

**Main flow**
1. The analyst picks a query: top gainers and losers, monthly average volume with change versus the previous month, rolling 7- and 30-row returns, best and worst 5 days per symbol, or the moving-average cross-check.
2. The system runs it on the `analytics` schema only, excluding preliminary bars and null values.
3. The system returns the result.

**Alternative / exception flows**
- **A1, symbol has fewer than 2 rows in the period:** it is excluded from top gainers and losers.
- **A2, access to `raw`:** denied by database permissions.

**Postconditions:** none (read-only).

---

## UC-16: View Price Chart

| Field | Detail |
|---|---|
| **Actors** | Data Analyst |
| **Description** | Generates a chart of the close price with moving averages for one symbol. |
| **Preconditions** | The symbol has data in the range. |
| **Source** | E3-US9 |

**Main flow**
1. The analyst gives a symbol and a date range.
2. The script reads the analytics layer through `analytics_reader`.
3. It plots close price with the short and long moving averages, with title, axis labels, and a legend. Optionally it adds a volume panel.
4. It saves the chart as PNG or HTML.

**Alternative / exception flows**
- **A1, no data in the range:** a clear message is printed and the script exits without crashing.
- **A2, moving average is null at the start:** those lines start later (no zeros drawn).
- **A3, preliminary bar:** excluded or visibly marked.

**Postconditions:** a chart file exists at the configured path.

---

# Part B: Phase 2, ETL REST API

**Common rules for all `/api/v1` use cases** (written once, not repeated below):
- The client sends an `X-API-Key` header. Missing or invalid key returns **401**.
- Every error uses one JSON shape (`error.code`, `error.message`, `error.details`, `request_id`) and never shows secrets, SQL, or stack traces.
- Read endpoints use the `analytics_reader` database role and cannot read `raw`.
- Timestamps are UTC. Returns are fractions (0.0123 = 1.23%). Volumes are only comparable within one symbol.
- API Operator is a specialization of API Reader: it can do everything a Reader can.

## UC-17: Trigger Pipeline Run

| Field | Detail |
|---|---|
| **Actors** | API Operator (primary), Airflow (secondary) |
| **Description** | Starts an incremental, backfill, or reprocess run through the API, without opening Airflow. |
| **Preconditions** | The client has a valid `operator` key. |
| **Includes** | UC-18 Start DAG Run |
| **Endpoint** | `POST /api/v1/runs` |
| **Source** | E5-US3 |

**Main flow**
1. The operator sends `mode`, and optionally `symbols`, `start_date`, `end_date`, `source_run_id`, plus an optional `Idempotency-Key` header.
2. The system checks the key and role.
3. The system validates the parameters with the same shared function used by `start_run` (UC-03).
4. The system inserts a `pipeline_runs` row with `status = queued`, `trigger_type = api`, and the caller's key name (never the key itself) in `params`.
5. The system performs UC-18 Start DAG Run.
6. The system returns **202** with the run ID and a link to `GET /runs/{run_id}`.

**Alternative / exception flows**
- **A1, `reader` key:** 403.
- **A2, invalid parameters:** 422 with field-level details. No row is created.
- **A3, same `Idempotency-Key` and same body:** the original run is returned. A different body returns 409.
- **A4, Airflow unreachable or rejects the trigger:** the row is marked `failed` with a sanitized error and the API returns 502. A run is never left `queued` with no DAG run behind it.
- **A5, another run is active:** the new run is accepted and stays `queued` until Airflow starts it.

**Postconditions:** an audit row exists for every request that passed validation.

---

## UC-18: Start DAG Run

| Field | Detail |
|---|---|
| **Actors** | Airflow (secondary; the orchestrator) |
| **Description** | The API asks Airflow to start the pipeline DAG for the new run. |
| **Relationship** | Included by UC-17 |
| **Source** | E5-US3, E4-US7 |

**Main flow**
1. The API calls the Airflow REST API with `dag_run.conf.run_id` and sets the Airflow `dag_run_id` to `api__<run_id>`.
2. The call uses a configured timeout and credentials from configuration.
3. Airflow starts the DAG (UC-01). `start_run` finds the `queued` row and moves it to `running`.

**Alternative / exception flows**
- **A1, Airflow unavailable:** see UC-17 A4.

**Postconditions:** the run ID is linked to the Airflow run ID. Airflow's URL and credentials never appear in logs or responses.

---

## UC-19: List Runs

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/runs` |
| **Source** | E5-US4 |

**Main flow**
1. The client optionally filters by `status`, `mode`, `trigger_type`, and date range, and sets `limit` and `offset`.
2. The system returns runs newest first, with run ID, status, quality status, mode, trigger type, start, end, and duration, plus `total`.

**Alternative / exception flows**
- **A1, invalid filter or `limit` out of range (1 to 1000):** 422.

**Postconditions:** none (read-only).

---

## UC-20: View Run Details

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/runs/{run_id}` |
| **Source** | E5-US4 |

**Main flow**
1. The client sends a run ID.
2. The system returns the full run: totals, counters, params, error fields, and the Airflow run ID.

**Alternative / exception flows**
- **A1, unknown run ID:** 404. Malformed UUID: 422.
- **A2, run still in progress:** current state is returned with `ended_at` empty. Totals are not final yet.

**Postconditions:** none (read-only).

---

## UC-21: View Per-Symbol Results

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/runs/{run_id}/symbols` |
| **Source** | E5-US4 |

**Main flow**
1. The client sends a run ID and optionally a `status` filter.
2. The system returns one entry per symbol: provider, batch number, status (`success`, `no_new_data`, `failed`, `quarantined`, `deferred`), row counters, and sanitized error fields.

**Alternative / exception flows**
- **A1, run is `queued`:** the list is empty, because symbol rows are created when the run starts.
- **A2, unknown run:** 404.

**Postconditions:** none (read-only).

---

## UC-22: View Quality Results

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/runs/{run_id}/quality` |
| **Source** | E5-US4 |

**Main flow**
1. The client sends a run ID.
2. The system returns each check with measured value, warn and fail thresholds, status, and symbol (nullable), plus pass, warn, and fail counts.

**Alternative / exception flows**
- **A1, `quality_status = skipped`:** an empty list is returned with that status stated.
- **A2, unknown run:** 404.

**Postconditions:** none (read-only).

---

## UC-23: List Symbols

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/symbols` |
| **Source** | E5-US5 |

**Main flow**
1. The client optionally filters by `exchange` and `is_active`.
2. The system returns symbols from `dim_symbol`: symbol, name, exchange, currency, instrument type, and provider.

**Postconditions:** none (read-only).

---

## UC-24: Get Daily Prices + Metrics

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/symbols/{symbol}/prices` |
| **Source** | E5-US5 |

**Main flow**
1. The client sends a symbol and optionally `start_date`, `end_date` (default: last 90 days), and `include_preliminary`.
2. The system returns daily rows in ascending date order: open, high, low, close, volume, and the metrics (`daily_return`, `ma_short`, `ma_long`, `vol_avg_short`, `vol_avg_long`, `volatility_long`, `cumulative_return`, `rolling_high_long`, `rolling_low_long`).
3. The response includes `as_of`, the end time of the latest successful run, so the client can judge freshness.

**Alternative / exception flows**
- **A1, unknown symbol:** 404. Known symbol with no data in the range: 200 with an empty list.
- **A2, start date after end date or malformed date:** 422.
- **A3, metric window not full:** the value is `null`, never `0`.

**Postconditions:** none (read-only). Preliminary bars are excluded unless requested.

---

## UC-25: Get Top Movers

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/analytics/top-movers` |
| **Source** | E5-US6 |

**Main flow**
1. The client optionally sets `n` (default 5).
2. The system reads `mv_top_movers_30d` and returns the top `n` gainers and bottom `n` losers, with period return and period dates.

**Alternative / exception flows**
- **A1, views not refreshed because quality failed:** the last good data is served, with `as_of`.
- **A2, view empty:** 200 with an empty list.

**Postconditions:** none (read-only).

---

## UC-26: Get Monthly Volume

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/analytics/monthly-volume` |
| **Source** | E5-US6 |

**Main flow**
1. The client sends `symbol` and optionally a month range.
2. The system reads `mv_monthly_volume` and returns average volume per month and the change versus the previous month.

**Alternative / exception flows**
- **A1, unknown symbol:** 404.

**Postconditions:** none (read-only).

---

## UC-27: Get Best/Worst Days

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/analytics/best-worst-days` |
| **Source** | E5-US6 |

**Main flow**
1. The client sends `symbol`.
2. The system reads `mv_best_worst_days` and returns the top 5 and bottom 5 daily returns. Tied days share a rank.

**Alternative / exception flows**
- **A1, unknown symbol:** 404.

**Postconditions:** none (read-only).

---

## UC-28: Get Volume Stats

| Field | Detail |
|---|---|
| **Actors** | API Reader |
| **Endpoint** | `GET /api/v1/analytics/volume-stats` |
| **Source** | E5-US6 |

**Main flow**
1. The client optionally sends one `symbol`.
2. The system reads `mv_symbol_volume_stats` and returns average, min, and max volume per symbol.

**Alternative / exception flows**
- **A1, unknown symbol:** 404.

**Postconditions:** none (read-only). Volumes are only comparable within one symbol.

---

## UC-29: Check Health / Readiness

| Field | Detail |
|---|---|
| **Actors** | Monitoring System |
| **Description** | Checks whether the API process is alive and whether it can reach its database. The only API endpoints that need no key (besides `/metrics`, see UC-37). |
| **Endpoints** | `GET /health`, `GET /ready` |
| **Source** | E5-US1 |

**Main flow**
1. The monitoring system calls `/health`. The API returns 200 without touching the database.
2. The monitoring system calls `/ready`. The API checks the database and returns 200.

**Alternative / exception flows**
- **A1, database unreachable:** `/ready` returns 503.
- **A2, Airflow unreachable:** reported in the `/ready` body, but the status code stays 200, because read endpoints work without Airflow.

**Postconditions:** none (read-only).

---

# Part C: Phase 2, DevOps, CI/CD and Monitoring

## UC-30: Run CI Checks

| Field | Detail |
|---|---|
| **Actors** | Developer (primary, by pushing code), GitHub Actions (secondary, runs the workflow) |
| **Description** | Automatically checks every push and pull request so broken code, schema drift, and API contract changes are caught before merge. |
| **Preconditions** | The workflow file exists. Test values are dummy values (never real keys). |
| **Includes** | UC-31, UC-32, UC-33 |
| **Source** | E6-US4 |

**Main flow**
1. The developer pushes a commit or opens a pull request.
2. GitHub Actions starts the workflow.
3. The workflow runs Lint & Secret Scan, Run Test Suites, and Build Docker Images.
4. It also checks that the OpenAPI document and the ERD match the code and migrations.
5. Test reports are uploaded as artifacts.

**Alternative / exception flows**
- **A1, any job fails:** merge is blocked and the failing job's log shows the reason.

**Postconditions:** the change is either safe to merge or blocked.

---

## UC-31: Lint & Secret Scan

| Field | Detail |
|---|---|
| **Actors** | GitHub Actions |
| **Relationship** | Included by UC-30 |
| **Source** | E6-US3, E6-US4 |

**Main flow**
1. The workflow runs the lint and format check.
2. It scans the changes for keys, tokens, and passwords.
3. It checks that every variable read by the configuration code appears in `.env.example`.

**Alternative / exception flows**
- **A1, secret or style problem found:** the build fails.

**Postconditions:** no secret is committed.

---

## UC-32: Run Test Suites

| Field | Detail |
|---|---|
| **Actors** | GitHub Actions |
| **Relationship** | Included by UC-30 |
| **Source** | E6-US4, E2-US8, E3-US6, E4-US9, E5-US8 |

**Main flow**
1. The workflow runs unit tests (transform and quality logic, no network, no database).
2. It starts a PostgreSQL service container built by the real migrations and runs the integration tests: migrations twice, idempotent reload, rollback, role permissions, and API tests.
3. It runs the DAG parse test and the end-to-end test with a mocked provider.

**Alternative / exception flows**
- **A1, any test fails:** the job fails and merge is blocked.

**Postconditions:** tests pass without any real API key or real provider call.

---

## UC-33: Build Docker Images

| Field | Detail |
|---|---|
| **Actors** | GitHub Actions |
| **Description** | Builds the `api` and `airflow` images from one Dockerfile. |
| **Relationship** | Included by UC-30. Extended by UC-34 Publish Images. |
| **Source** | E6-US1, E6-US4 |

**Main flow**
1. The workflow builds both image targets with pinned versions.
2. It validates the Compose files with `docker compose config`.
3. On a pull request, it builds without pushing.

**Alternative / exception flows**
- **A1, build fails:** the job fails.

**Postconditions:** both images build. No secret is inside any layer.

---

## UC-34: Publish Images

| Field | Detail |
|---|---|
| **Actors** | GitHub Actions |
| **Description** | Publishes the tested images to GitHub Container Registry after a merge to `main`. |
| **Relationship** | Extends UC-33, only on merge to `main` |
| **Preconditions** | CI passed on `main`. |
| **Source** | E6-US5 |

**Main flow**
1. The workflow builds the images and scans them for vulnerabilities.
2. It pushes them with an immutable commit-SHA tag and the moving `main` tag. A release tag `vX.Y.Z` also adds a version tag.
3. It uses the repository's built-in token, with no stored personal credential.

**Alternative / exception flows**
- **A1, critical vulnerability found, or the build fails:** nothing is published and the previous images stay available.

**Postconditions:** the exact tested version can be pulled with `docker compose pull`.

---

## UC-35: Start Full Stack (Docker Compose)

| Field | Detail |
|---|---|
| **Actors** | DevOps Engineer |
| **Description** | Starts the whole platform with one command. |
| **Preconditions** | Docker is installed. `.env` was copied from `.env.example`. |
| **Source** | E6-US2 |

**Main flow**
1. The engineer runs `docker compose up -d`.
2. PostgreSQL starts first. The one-shot `migrate` service applies the migrations, creates the roles, and seeds `dim_date`.
3. `airflow-init` creates the admin user, the database connection, and the API pools.
4. Airflow, the API, Prometheus, and Grafana start when their dependencies are healthy.

**Alternative / exception flows**
- **A1, required setting missing:** the container exits with a message naming the setting.
- **A2, stack started a second time:** `migrate` and `airflow-init` change nothing (idempotent).
- **A3, `docker compose down` then `up`:** data persists in named volumes. `down -v` deletes it.

**Postconditions:** all services are healthy. Ports are bound to `127.0.0.1` only.

---

## UC-36: Run Smoke Test

| Field | Detail |
|---|---|
| **Actors** | DevOps Engineer |
| **Description** | Proves the whole stack works from a clean start, using a mock provider and no real key. |
| **Preconditions** | Docker is installed. The `test` Compose profile is available. |
| **Source** | E6-US11 |

**Main flow**
1. The script starts Compose with the `test` profile and waits until all services are healthy.
2. It calls `POST /runs` with an operator key, then polls `GET /runs/{run_id}` until the run ends with `success`.
3. It reads prices and one analytics endpoint and compares them with the fixture values.
4. It reads `/metrics` and checks the new run is counted.
5. It checks that the Prometheus target is up and the Grafana dashboard loads.
6. It triggers the same run again and checks for no duplicates. It calls `POST /runs` with a `reader` key and expects 403.
7. It removes its own containers and volumes.

**Alternative / exception flows**
- **A1, a service is not healthy:** the script fails with a clear message.

**Postconditions:** the project is verified as one system. It never touches a developer's real volumes.

---

## UC-37: Expose Metrics

| Field | Detail |
|---|---|
| **Actors** | None (system behavior, called by Prometheus through UC-38) |
| **Description** | The API publishes pipeline and HTTP metrics in Prometheus text format. |
| **Relationship** | Included by UC-38 Scrape Metrics |
| **Endpoint** | `GET /metrics` (bearer token) |
| **Source** | E6-US6 |

**Main flow**
1. A request arrives with the correct bearer token.
2. The system computes the pipeline metrics from `pipeline_runs`, `pipeline_run_symbols`, and `api_usage` through `analytics_reader`, with a short cache (default 15 s).
3. It adds the HTTP metrics (request count, latency), labeled by route template only.
4. It returns the metrics text.

**Alternative / exception flows**
- **A1, missing or wrong token:** 401.
- **A2, database unreachable:** HTTP metrics are still returned and `pipeline_metrics_db_up` is 0. No 500 error.

**Postconditions:** the output contains no secrets, symbols, or run IDs.

---

## UC-38: Scrape Metrics

| Field | Detail |
|---|---|
| **Actors** | Prometheus |
| **Description** | Prometheus collects the metrics from the API every 15 seconds and stores them. |
| **Includes** | UC-37 Expose Metrics |
| **Source** | E6-US7 |

**Main flow**
1. Prometheus calls `/metrics` with the bearer token from configuration.
2. It stores the samples on a named volume.
3. It evaluates the alert rules (see UC-40).

**Alternative / exception flows**
- **A1, API target down:** the target shows as down and an alert fires.

**Postconditions:** metric history is available to Grafana.

---

## UC-39: View Grafana Dashboard

| Field | Detail |
|---|---|
| **Actors** | DevOps Engineer |
| **Description** | Looks at pipeline health on the Grafana dashboard. |
| **Preconditions** | The stack is running. Prometheus is scraping. |
| **Source** | E6-US7 |

**Main flow**
1. The engineer opens Grafana. The datasource and dashboard are already provisioned from files in Git.
2. The dashboard shows time since the last success, latest run and quality status, runs by status, run duration, rows extracted, loaded, and rejected, symbols per status, credits used against the daily limit, API request rate, p95 latency, and 5xx rate.
3. Optionally, a market panel shows close price with moving averages for a symbol chosen from a dropdown.

**Alternative / exception flows**
- **A1, run fails:** the failure appears within two scrape intervals.

**Postconditions:** none (read-only). History persists across restarts.

---

## UC-40: Receive Alerts

| Field | Detail |
|---|---|
| **Actors** | DevOps Engineer |
| **Description** | Gets notified when the pipeline needs attention, so nobody has to watch the dashboard all day. |
| **Preconditions** | Alert rules are loaded in Prometheus. |
| **Source** | E6-US8 |

**Main flow**
1. Prometheus evaluates the rules.
2. An alert fires and appears in Prometheus and Grafana, with a severity and a one-line summary with the likely first action.
3. The engineer investigates using the runbook.

**Alerts**

| Condition | Severity |
|---|---|
| Latest finished run has `status = failed` | critical |
| Latest finished run has `quality_status = fail` | critical |
| No successful run for longer than 80 hours (configurable) | warning |
| Credits used reach 90% of the daily limit (configurable) | warning |
| API target down, or 5xx rate above threshold | alert |

**Alternative / exception flows**
- **A1, `quality_status = warn`:** no alert (the run is a success).
- **A2, deferred symbols:** shown on the dashboard, but not an alert by themselves.
- **A3, external delivery** (email or chat): optional, set by environment variables.

**Postconditions:** the engineer knows what failed and where to look.

---

## UC-41: Read API Docs / README

| Field | Detail |
|---|---|
| **Actors** | Developer, DevOps Engineer |
| **Description** | Uses the documentation to set up, run, and operate the project without asking anyone. |
| **Source** | E6-US9, E6-US10 |

**Main flow**
1. The actor opens the README for setup, configuration, how to run tests, and how to trigger incremental, backfill, and reprocess runs.
2. The actor opens `/docs` (Swagger/OpenAPI) for endpoints, parameters, examples, error shapes, and required roles.
3. The actor opens the architecture diagram, the ERD, and the operations runbook (failed runs, deferred or quarantined symbols, key rotation, backup and restore).

**Postconditions:** none (read-only). Docs, diagrams, and `openapi.json` are updated in the same pull request as the change they describe.

---

# Traceability: use case to diagram relationship

| Relationship | From | To |
|---|---|---|
| Generalization | UC-02, UC-03 | UC-01 |
| Include | UC-01 | UC-05, UC-06, UC-08, UC-09, UC-10, UC-11, UC-12 |
| Extend | UC-07 | UC-06 |
| Include | UC-17 | UC-18 |
| Generalization (actor) | API Operator | API Reader |
| Include | UC-30 | UC-31, UC-32, UC-33 |
| Extend | UC-34 | UC-33 |
| Include | UC-38 | UC-37 |

# Glossary

| Term | Meaning |
|---|---|
| **Use case** | One goal an actor wants to achieve with the system. |
| **Actor** | A person or external system that interacts with the system. |
| **ETL** | Extract, Transform, Load: pull data, clean and calculate it, store it. |
| **DAG** | Directed Acyclic Graph: an Airflow workflow whose tasks have an order and no loops. |
| **Watermark** | The last loaded date saved per symbol, so only newer data is requested. |
| **Backfill** | Loading history for a past date range. |
| **Reprocess** | Rebuilding analytics from stored raw data, with no API call. |
| **Raw layer** | Unchanged copies of API responses, kept forever for audit. |
| **Quarantine** | A separate table for responses that failed validation. |
| **Upsert** | Insert a row, or update it if it already exists. This makes reruns safe. |
| **Idempotent** | Running something twice gives the same result as running it once. |
| **Materialized view** | A saved query result stored as a table that is refreshed on demand. |
| **OHLCV** | Open, High, Low, Close, Volume: the daily market data fields. |
| **Preliminary bar** | Today's price row before the market closes. It can still change. |
| **REST API** | A web interface where URLs and HTTP methods (`GET`, `POST`) read or trigger things. |
| **JSONB** | PostgreSQL's binary JSON column type. |
| **CI/CD** | Continuous Integration (auto-test each change) and Continuous Delivery (auto-build and publish). |
| **Prometheus / Grafana** | Prometheus collects metrics. Grafana draws them as dashboards. |
| **Smoke test** | A quick end-to-end check that the whole system starts and works. |