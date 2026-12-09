from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from app.core.config import BackendSettings
from app.main import create_app
from app.tests.conftest import SAMPLE_RUN_ID, FakeDbManager


def test_health_endpoint_no_db(api_client: TestClient) -> None:
    res = api_client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("X-Request-ID")
    body = res.json()
    assert body["status"] == "ok"


def test_ready_endpoint_connected_and_unavailable(api_client: TestClient) -> None:
    ok_res = api_client.get("/ready")
    assert ok_res.status_code == 200
    assert ok_res.json()["database"] == "connected"

    down_app = create_app(settings=BackendSettings(), db_manager=FakeDbManager(healthy=False))
    down_client = TestClient(down_app)
    down_res = down_client.get("/ready")
    assert down_res.status_code == 503
    err = down_res.json()["error"]
    assert err["code"] == "database_unavailable"
    assert err["request_id"]


def test_overview_and_normalized_trend(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_active_symbols"] == 2
    assert data["kpis"]["total_historical_records"] == 3
    assert data["kpis"]["overall_data_quality_status"] == "pass"
    assert len(data["top_gainers"]) == 2

    trend = api_client.get(
        "/api/v1/overview/market-trend",
        params=[("symbols", "AAPL"), ("symbols", "MSFT"), ("include_preliminary", "true")],
    )
    assert trend.status_code == 200
    series = {s["symbol"]: s for s in trend.json()["series"]}
    assert series["AAPL"]["points"][0]["normalized_return"] == 0.0
    assert series["AAPL"]["points"][1]["normalized_return"] == 0.05


def test_symbols_and_prices_endpoints(api_client: TestClient) -> None:
    sym_res = api_client.get("/api/v1/symbols")
    assert sym_res.status_code == 200
    assert sym_res.json()["total"] == 2

    detail_res = api_client.get("/api/v1/symbols/aapl")
    assert detail_res.status_code == 200
    assert detail_res.json()["symbol"]["symbol"] == "AAPL"

    missing_res = api_client.get("/api/v1/symbols/NOPE")
    assert missing_res.status_code == 404
    assert missing_res.json()["error"]["code"] == "symbol_not_found"

    # Preliminary excluded by default
    prices_default = api_client.get(
        "/api/v1/symbols/AAPL/prices",
        params={"start_date": "2026-04-01", "end_date": "2026-04-20"},
    )
    assert prices_default.status_code == 200
    assert prices_default.json()["total"] == 1
    assert prices_default.json()["items"][0]["is_preliminary"] is False

    # Preliminary included when requested
    prices_prelim = api_client.get(
        "/api/v1/symbols/AAPL/prices",
        params={"start_date": "2026-04-01", "end_date": "2026-04-20", "include_preliminary": "true"},
    )
    assert prices_prelim.status_code == 200
    assert prices_prelim.json()["total"] == 2

    # Invalid range returns 422
    bad_range = api_client.get(
        "/api/v1/symbols/AAPL/prices",
        params={"start_date": "2026-04-20", "end_date": "2026-04-01"},
    )
    assert bad_range.status_code == 422


def test_market_data_explorer_and_csv_export(api_client: TestClient) -> None:
    res = api_client.get(
        "/api/v1/market-data",
        params={"exchange": "NASDAQ", "sort_by": "close", "sort_order": "desc"},
    )
    assert res.status_code == 200
    assert res.json()["total"] == 2

    bad_sort = api_client.get("/api/v1/market-data", params={"sort_by": "drop_table"})
    assert bad_sort.status_code == 422

    csv_res = api_client.get("/api/v1/market-data/export", params={"symbols": "AAPL"})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "symbol,exchange,currency,trade_date" in csv_res.text
    assert "AAPL,NASDAQ,USD,2026-04-14" in csv_res.text


def test_analytics_endpoints(api_client: TestClient) -> None:
    movers = api_client.get("/api/v1/analytics/top-movers", params={"n": 1})
    assert movers.status_code == 200
    assert movers.json()["gainers"][0]["symbol"] == "AAPL"
    assert movers.json()["losers"][0]["symbol"] == "MSFT"

    monthly = api_client.get("/api/v1/analytics/monthly-volume", params={"symbol": "AAPL"})
    assert monthly.status_code == 200
    assert monthly.json()["items"][0]["min_volume"] == 40_000_000

    bwd = api_client.get("/api/v1/analytics/best-worst-days", params={"symbol": "AAPL"})
    assert bwd.status_code == 200
    assert len(bwd.json()["best_days"]) == 1
    assert len(bwd.json()["worst_days"]) == 1

    vol_stats = api_client.get("/api/v1/analytics/volume-stats")
    assert vol_stats.status_code == 200
    assert vol_stats.json()["items"][0]["trading_days"] == 250

    rolling = api_client.get("/api/v1/analytics/rolling-returns", params={"symbol": "AAPL"})
    assert rolling.status_code == 200
    assert rolling.json()["items"][0]["rolling_return_7d"] == 0.04


def test_runs_quality_and_system_endpoints(api_client: TestClient) -> None:
    runs = api_client.get("/api/v1/runs")
    assert runs.status_code == 200
    assert runs.json()["total"] == 1

    detail = api_client.get(f"/api/v1/runs/{SAMPLE_RUN_ID}")
    assert detail.status_code == 200
    assert detail.json()["run"]["status"] == "success"
    assert len(detail.json()["symbols"]) == 1

    bad_uuid = api_client.get("/api/v1/runs/not-a-uuid")
    assert bad_uuid.status_code == 422

    missing_run = api_client.get("/api/v1/runs/99999999-9999-9999-9999-999999999999")
    assert missing_run.status_code == 404

    run_quality = api_client.get(f"/api/v1/runs/{SAMPLE_RUN_ID}/quality")
    assert run_quality.status_code == 200
    assert run_quality.json()["pass_count"] == 1
    assert run_quality.json()["warn_count"] == 1

    summary = api_client.get("/api/v1/quality/summary")
    assert summary.status_code == 200
    assert summary.json()["overall_quality_status"] == "warn"

    sys_status = api_client.get("/api/v1/system/status")
    assert sys_status.status_code == 200
    assert sys_status.json()["database_connected"] is True
    assert sys_status.json()["api_usage"][0]["provider"] == "twelvedata"
    assert sys_status.json()["watermarks"][0]["last_loaded_date"] == date(2026, 4, 14).isoformat()
