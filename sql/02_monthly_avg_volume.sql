-- UC-15 / FR-6.1, FR-6.2: Monthly average volume and change versus the previous month.
-- Excludes preliminary bars and null volumes.
WITH monthly AS (
    SELECT f.symbol_id,
           s.symbol,
           date_trunc('month', f.trade_date)::date AS month_start,
           avg(f.volume)::numeric(20, 2)           AS avg_volume,
           min(f.volume)                           AS min_volume,
           max(f.volume)                           AS max_volume,
           count(*)                                AS trading_days
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s USING (symbol_id)
    WHERE NOT f.is_preliminary
      AND f.volume IS NOT NULL
    GROUP BY f.symbol_id, s.symbol, date_trunc('month', f.trade_date)
)
SELECT symbol,
       month_start,
       avg_volume,
       min_volume,
       max_volume,
       trading_days,
       lag(avg_volume) OVER w AS prev_month_avg_volume,
       ((avg_volume / NULLIF(lag(avg_volume) OVER w, 0)) - 1)::numeric(18, 8) AS change_vs_prev_month
FROM monthly
WINDOW w AS (PARTITION BY symbol_id ORDER BY month_start)
ORDER BY symbol, month_start;
