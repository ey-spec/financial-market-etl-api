-- UC-15 / FR-6.1, FR-6.2: Top gainers and losers over the latest 30 calendar days.
-- Excludes preliminary bars and symbols with fewer than 2 rows in the period (UC-15 A1).
WITH latest AS (
    SELECT max(trade_date) AS max_date
    FROM analytics.fact_daily_prices
    WHERE NOT is_preliminary
),
period_rows AS (
    SELECT f.symbol_id,
           s.symbol,
           f.trade_date,
           f.close,
           row_number() OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ASC)  AS rn_first,
           row_number() OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date DESC) AS rn_last,
           count(*)     OVER (PARTITION BY f.symbol_id)                            AS rows_in_period
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s USING (symbol_id)
    CROSS JOIN latest l
    WHERE NOT f.is_preliminary
      AND f.trade_date > l.max_date - 30
),
returns AS (
    SELECT symbol,
           min(trade_date)                                                   AS period_start,
           max(trade_date)                                                   AS period_end,
           max(close) FILTER (WHERE rn_first = 1)                            AS start_close,
           max(close) FILTER (WHERE rn_last = 1)                             AS end_close,
           ((max(close) FILTER (WHERE rn_last = 1)
             / NULLIF(max(close) FILTER (WHERE rn_first = 1), 0)) - 1)::numeric(18, 8) AS period_return,
           max(rows_in_period)                                               AS rows_in_period
    FROM period_rows
    GROUP BY symbol_id, symbol
    HAVING max(rows_in_period) >= 2
)
SELECT symbol,
       period_start,
       period_end,
       start_close,
       end_close,
       period_return,
       rows_in_period,
       rank() OVER (ORDER BY period_return DESC) AS gainer_rank,
       rank() OVER (ORDER BY period_return ASC)  AS loser_rank
FROM returns
ORDER BY period_return DESC, symbol;
