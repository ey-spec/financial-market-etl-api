-- UC-15 / FR-6.1, FR-6.2: Rolling 7-row and 30-row returns per symbol using CTEs and LAG window functions.
-- Excludes preliminary bars; returns NULL until the full window of prior trading rows exists.
WITH ordered_prices AS (
    SELECT f.symbol_id,
           s.symbol,
           f.trade_date,
           f.close,
           lag(f.close, 7)  OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date) AS close_7_rows_ago,
           lag(f.close, 30) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date) AS close_30_rows_ago
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s USING (symbol_id)
    WHERE NOT f.is_preliminary
)
SELECT symbol,
       trade_date,
       close,
       ((close / NULLIF(close_7_rows_ago, 0)) - 1)::numeric(18, 8)  AS rolling_return_7d,
       ((close / NULLIF(close_30_rows_ago, 0)) - 1)::numeric(18, 8) AS rolling_return_30d
FROM ordered_prices
ORDER BY symbol, trade_date;
