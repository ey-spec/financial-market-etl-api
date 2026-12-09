import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRouter } from "@/app/router";
import { ThemeProvider } from "@/app/theme";
import { THEME_STORAGE_KEY } from "@/themes/themes";

function jsonResponse(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderAt(route: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[route]}>
          <AppRouter />
        </MemoryRouter>
      </QueryClientProvider>
    </ThemeProvider>,
  );
}

describe("Financial Market Dashboard UI & API integration", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Overview KPIs, top movers, and latest market records from API", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/ready")) {
        return jsonResponse({ status: "ready", database: "connected", as_of: "2026-04-15T22:10:00Z", timestamp: "2026-04-15T22:11:00Z" });
      }
      if (url.includes("/api/v1/overview/market-trend")) {
        return jsonResponse({
          start_date: "2026-03-01",
          end_date: "2026-04-15",
          include_preliminary: false,
          series: [
            {
              symbol: "AAPL",
              base_date: "2026-04-14",
              base_close: 200,
              points: [{ trade_date: "2026-04-14", close: 200, normalized_return: 0, is_preliminary: false }],
            },
          ],
          as_of: "2026-04-15T22:10:00Z",
        });
      }
      if (url.includes("/api/v1/overview")) {
        return jsonResponse({
          kpis: {
            total_active_symbols: 3,
            total_historical_records: 1500,
            latest_trading_date: "2026-04-15",
            latest_final_trading_date: "2026-04-14",
            latest_pipeline_run: {
              run_id: "11111111-1111-1111-1111-111111111111",
              airflow_dag_id: "market_data_pipeline",
              airflow_run_id: "manual__1",
              trigger_type: "scheduled",
              mode: "incremental",
              status: "success",
              quality_status: "pass",
              params: {},
              started_at: "2026-04-15T22:05:00Z",
              ended_at: "2026-04-15T22:10:00Z",
              created_at: "2026-04-15T22:05:00Z",
              duration_seconds: 300,
              is_in_progress: false,
              symbols_requested: 3,
              symbols_succeeded: 3,
              symbols_no_new_data: 0,
              symbols_failed: 0,
              symbols_quarantined: 0,
              symbols_deferred: 0,
              rows_extracted: 30,
              rows_rejected: 0,
              duplicates_removed: 0,
              rows_inserted: 3,
              rows_updated: 0,
              rows_unchanged: 27,
              rows_loaded: 30,
              rows_recalculated: 0,
              error_type: null,
              error_message: null,
            },
            total_rows_loaded_latest_run: 30,
            overall_data_quality_status: "pass",
          },
          top_gainers: [
            {
              symbol_id: 1,
              symbol: "AAPL",
              name: "Apple Inc.",
              exchange: "NASDAQ",
              currency: "USD",
              period_start: "2026-03-16",
              period_end: "2026-04-14",
              start_close: 180,
              end_close: 200,
              period_return: 0.1111,
              rows_in_period: 21,
              gainer_rank: 1,
              loser_rank: 3,
            },
          ],
          top_losers: [],
          latest_records: [
            {
              symbol: "AAPL",
              exchange: "NASDAQ",
              currency: "USD",
              trade_date: "2026-04-15",
              open: 199,
              high: 202,
              low: 198,
              close: 200,
              adjusted_close: 200,
              volume: 55000000,
              daily_return: 0.015,
              cumulative_return: 0.12,
              ma_short: 197,
              ma_long: 190,
              vol_avg_short: 50000000,
              vol_avg_long: 48000000,
              volatility_long: 0.014,
              rolling_high_long: 202,
              rolling_low_long: 180,
              has_missing_values: false,
              is_preliminary: true,
            },
          ],
          latest_records_total: 1,
          as_of: "2026-04-15T22:10:00Z",
        });
      }
      if (url.includes("/api/v1/symbols")) {
        return jsonResponse({
          items: [
            {
              symbol_id: 1,
              symbol: "AAPL",
              name: "Apple Inc.",
              exchange: "NASDAQ",
              mic_code: "XNAS",
              currency: "USD",
              exchange_timezone: "America/New_York",
              instrument_type: "Common Stock",
              primary_provider: "twelvedata",
              is_active: true,
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-04-15T22:10:00Z",
              last_loaded_date: "2026-04-14",
              latest_trade_date: "2026-04-15",
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
          exchanges: ["NASDAQ"],
          as_of: "2026-04-15T22:10:00Z",
        });
      }
      return jsonResponse({}, 404);
    });

    renderAt("/");

    await waitFor(() => {
      expect(screen.getByText("1,500")).toBeInTheDocument();
    });
    expect(screen.getByText("30-Day Top Gainers")).toBeInTheDocument();
    expect(screen.getByText("+11.11%")).toBeInTheDocument();
    expect(screen.getByAltText("3D Charging Bull Financial Emblem")).toBeInTheDocument();
    expect(screen.getByAltText("Financial district night skyline")).toBeInTheDocument();
    expect(screen.getByText(/Turn Data/i)).toBeInTheDocument();
    expect(screen.getByText("Real-time insights. Powerful analytics. Smarter decisions.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });

  it("displays explicit error state when backend returns 503 database_unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/ready")) {
        return jsonResponse(
          { error: { code: "database_unavailable", message: "PostgreSQL database is unreachable", details: null, request_id: "req-1" } },
          503,
        );
      }
      return jsonResponse(
        { error: { code: "database_unavailable", message: "Database is currently unavailable", details: null, request_id: "req-2" } },
        503,
      );
    });

    renderAt("/system");

    await waitFor(() => {
      expect(screen.getByText("Backend API Unreachable")).toBeInTheDocument();
    });
    expect(screen.getByText("Database is currently unavailable")).toBeInTheDocument();
  });

  it("renders Pipeline Monitoring runs and opens run details on click", async () => {
    const runId = "11111111-1111-1111-1111-111111111111";
    const runItem = {
      run_id: runId,
      airflow_dag_id: "market_data_pipeline",
      airflow_run_id: "manual__2026-04-15",
      trigger_type: "manual",
      mode: "backfill",
      status: "success",
      quality_status: "warn",
      params: {},
      started_at: "2026-04-15T22:00:00Z",
      ended_at: "2026-04-15T22:02:00Z",
      created_at: "2026-04-15T22:00:00Z",
      duration_seconds: 120,
      is_in_progress: false,
      symbols_requested: 1,
      symbols_succeeded: 1,
      symbols_no_new_data: 0,
      symbols_failed: 0,
      symbols_quarantined: 0,
      symbols_deferred: 0,
      rows_extracted: 100,
      rows_rejected: 2,
      duplicates_removed: 0,
      rows_inserted: 98,
      rows_updated: 0,
      rows_unchanged: 0,
      rows_loaded: 98,
      rows_recalculated: 0,
      error_type: null,
      error_message: null,
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/ready")) {
        return jsonResponse({ status: "ready", database: "connected", as_of: null, timestamp: "2026-04-15T22:00:00Z" });
      }
      if (url.includes(`/api/v1/runs/${runId}/quality`)) {
        return jsonResponse({
          run_id: runId,
          quality_status: "warn",
          pass_count: 1,
          warn_count: 1,
          fail_count: 0,
          total_checks: 2,
          checks: [
            {
              result_id: 1,
              run_id: runId,
              check_name: "invalid_rate",
              symbol: "AAPL",
              status: "warn",
              measured_value: 0.02,
              warn_threshold: 0.005,
              fail_threshold: 0.05,
              message: "AAPL: 2 of 100 rows rejected",
              checked_at: "2026-04-15T22:02:00Z",
            },
          ],
          note: null,
        });
      }
      if (url.includes(`/api/v1/runs/${runId}`)) {
        return jsonResponse({
          run: runItem,
          symbols: [
            {
              run_id: runId,
              symbol: "AAPL",
              provider: "twelvedata",
              batch_no: 1,
              status: "success",
              rows_extracted: 100,
              rows_rejected: 2,
              duplicates_removed: 0,
              rows_inserted: 98,
              rows_updated: 0,
              rows_unchanged: 0,
              rows_loaded: 98,
              rows_recalculated: 0,
              error_type: null,
              error_message: null,
              started_at: "2026-04-15T22:00:00Z",
              ended_at: "2026-04-15T22:02:00Z",
              updated_at: "2026-04-15T22:02:00Z",
            },
          ],
          note: null,
        });
      }
      if (url.includes("/api/v1/runs")) {
        return jsonResponse({ items: [runItem], total: 1, limit: 20, offset: 0 });
      }
      return jsonResponse({}, 404);
    });

    renderAt("/pipeline");

    await waitFor(() => {
      expect(screen.getByText("11111111…")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("11111111…"));

    await waitFor(() => {
      expect(screen.getByText("Per-Symbol Execution Breakdown")).toBeInTheDocument();
      expect(screen.getByText("AAPL: 2 of 100 rows rejected")).toBeInTheDocument();
    });
  });

  it("renders Market Explorer, Symbol Details, Analytics, and Data Quality pages", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/ready")) {
        return jsonResponse({ status: "ready", database: "connected", as_of: null, timestamp: "2026-04-15T22:00:00Z" });
      }
      if (url.includes("/api/v1/symbols/exchanges")) {
        return jsonResponse({ exchanges: ["NASDAQ"] });
      }
      if (url.includes("/api/v1/symbols/AAPL/prices")) {
        return jsonResponse({
          symbol: "AAPL",
          start_date: "2026-01-15",
          end_date: "2026-04-15",
          include_preliminary: true,
          short_window: 7,
          long_window: 30,
          items: [
            {
              symbol: "AAPL",
              exchange: "NASDAQ",
              currency: "USD",
              trade_date: "2026-04-14",
              open: 199,
              high: 202,
              low: 198,
              close: 200,
              adjusted_close: 200,
              volume: 50000000,
              daily_return: 0.01,
              cumulative_return: 0.1,
              ma_short: 197,
              ma_long: 190,
              vol_avg_short: 49000000,
              vol_avg_long: 47000000,
              volatility_long: 0.015,
              rolling_high_long: 202,
              rolling_low_long: 185,
              has_missing_values: false,
              is_preliminary: false,
            },
          ],
          total: 1,
          limit: 1000,
          offset: 0,
          as_of: "2026-04-15T22:00:00Z",
        });
      }
      if (url.includes("/api/v1/symbols/AAPL")) {
        return jsonResponse({
          symbol: {
            symbol_id: 1,
            symbol: "AAPL",
            name: "Apple Inc.",
            exchange: "NASDAQ",
            mic_code: "XNAS",
            currency: "USD",
            exchange_timezone: "America/New_York",
            instrument_type: "Common Stock",
            primary_provider: "twelvedata",
            is_active: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-04-15T22:00:00Z",
            last_loaded_date: "2026-04-14",
            latest_trade_date: "2026-04-14",
          },
          as_of: "2026-04-15T22:00:00Z",
        });
      }
      if (url.includes("/api/v1/symbols")) {
        return jsonResponse({
          items: [
            {
              symbol_id: 1,
              symbol: "AAPL",
              name: "Apple Inc.",
              exchange: "NASDAQ",
              mic_code: "XNAS",
              currency: "USD",
              exchange_timezone: "America/New_York",
              instrument_type: "Common Stock",
              primary_provider: "twelvedata",
              is_active: true,
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-04-15T22:00:00Z",
              last_loaded_date: "2026-04-14",
              latest_trade_date: "2026-04-14",
            },
          ],
          total: 1,
          limit: 200,
          offset: 0,
          exchanges: ["NASDAQ"],
          as_of: null,
        });
      }
      if (url.includes("/api/v1/market-data")) {
        return jsonResponse({
          items: [
            {
              symbol: "AAPL",
              exchange: "NASDAQ",
              currency: "USD",
              trade_date: "2026-04-14",
              open: 199,
              high: 202,
              low: 198,
              close: 200,
              adjusted_close: 200,
              volume: 50000000,
              daily_return: 0.01,
              cumulative_return: 0.1,
              ma_short: 197,
              ma_long: 190,
              vol_avg_short: 49000000,
              vol_avg_long: 47000000,
              volatility_long: 0.015,
              rolling_high_long: 202,
              rolling_low_long: 185,
              has_missing_values: false,
              is_preliminary: false,
            },
          ],
          total: 1,
          limit: 25,
          offset: 0,
          short_window: 7,
          long_window: 30,
          as_of: null,
        });
      }
      if (url.includes("/api/v1/analytics/top-movers")) {
        return jsonResponse({ n: 5, gainers: [], losers: [], as_of: null });
      }
      if (url.includes("/api/v1/analytics/monthly-volume")) {
        return jsonResponse({
          items: [],
          total: 0,
          limit: 24,
          offset: 0,
          volume_comparability_note: "Only comparable within one symbol.",
          as_of: null,
        });
      }
      if (url.includes("/api/v1/analytics/best-worst-days")) {
        return jsonResponse({ symbol: null, items: [], best_days: [], worst_days: [], as_of: null });
      }
      if (url.includes("/api/v1/analytics/volume-stats")) {
        return jsonResponse({ items: [], volume_comparability_note: "Only comparable within one symbol.", as_of: null });
      }
      if (url.includes("/api/v1/analytics/rolling-returns")) {
        return jsonResponse({ items: [], total: 0, limit: 30, offset: 0, as_of: null });
      }
      if (url.includes("/api/v1/quality/summary")) {
        return jsonResponse({
          overall_quality_status: "unavailable",
          latest_run_id: null,
          latest_run_ended_at: null,
          pass_count: 0,
          warn_count: 0,
          fail_count: 0,
          available_checks: [],
          latest_checks: [],
          check_breakdown: [],
          history: [],
        });
      }
      if (url.includes("/api/v1/quality/checks")) {
        return jsonResponse({ items: [], total: 0, limit: 50, offset: 0, available_checks: [] });
      }
      return jsonResponse({}, 404);
    });

    const explorerView = renderAt("/explorer");
    await waitFor(() => {
      expect(screen.getByText("Export CSV")).toBeInTheDocument();
      expect(screen.getByText("2026-04-14")).toBeInTheDocument();
    });
    explorerView.unmount();

    const symbolView = renderAt("/symbols/AAPL");
    await waitFor(() => {
      expect(screen.getByText("AAPL Historical Price & Moving Averages")).toBeInTheDocument();
      expect(screen.getByText("XNAS")).toBeInTheDocument();
    });
    symbolView.unmount();

    const analyticsView = renderAt("/analytics");
    await waitFor(() => {
      expect(screen.getByText("Rolling Returns (7-Row & 30-Row Windows)")).toBeInTheDocument();
    });
    analyticsView.unmount();

    const qualityView = renderAt("/quality");
    await waitFor(() => {
      expect(screen.getByText("Overall Quality Status")).toBeInTheDocument();
      expect(screen.getByText("unavailable")).toBeInTheDocument();
    });
    qualityView.unmount();
  });

  it("supports switching all 4 themes with instant DOM update, persistence, and zero extra API calls", async () => {
    window.localStorage.removeItem(THEME_STORAGE_KEY);
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/ready")) {
        return jsonResponse({ status: "ready", database: "connected", as_of: null, timestamp: "2026-04-15T22:00:00Z" });
      }
      if (url.includes("/api/v1/system/status")) {
        return jsonResponse({
          api_status: "ok",
          database_connected: true,
          database_readiness: "ready",
          database_role: "analytics_reader",
          latest_successful_run_id: null,
          latest_successful_run_ended_at: null,
          latest_successful_run_quality_status: null,
          latest_trading_date: null,
          latest_final_trading_date: null,
          total_active_symbols: 2,
          total_historical_records: 0,
          api_usage: [],
          watermarks: [],
          checked_at: "2026-04-15T22:00:00Z",
        });
      }
      return jsonResponse({}, 404);
    });

    const firstMount = renderAt("/system");
    await waitFor(() => {
      expect(screen.getByText("analytics_reader")).toBeInTheDocument();
    });
    expect(document.documentElement.getAttribute("data-theme")).toBe("navy");

    const callsBeforeThemeSwitch = fetchMock.mock.calls.length;

    const themeButton = screen.getByRole("button", { name: "Select dashboard theme" });

    fireEvent.click(themeButton);
    fireEvent.click(screen.getByRole("option", { name: /^Green$/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("emerald");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("emerald");

    fireEvent.click(themeButton);
    fireEvent.click(screen.getByRole("option", { name: /^Orange$/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("orange");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("orange");

    fireEvent.click(themeButton);
    fireEvent.click(screen.getByRole("option", { name: /^Red$/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("crimson");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("crimson");

    // Switching themes must not trigger extra API fetches
    expect(fetchMock.mock.calls.length).toBe(callsBeforeThemeSwitch);
    firstMount.unmount();

    // Persists across simulated reload
    const secondMount = renderAt("/system");
    await waitFor(() => {
      expect(document.documentElement.getAttribute("data-theme")).toBe("crimson");
    });
    secondMount.unmount();
    window.localStorage.removeItem(THEME_STORAGE_KEY);
  });
});
