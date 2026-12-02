CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_top_movers_30d AS
WITH latest AS (
    SELECT max(trade_date) AS max_date
    FROM analytics.fact_daily_prices
    WHERE NOT is_preliminary
),
ranked AS (
    SELECT f.symbol_id,
           f.trade_date,
           f.close,
           row_number() OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ASC)  AS rn_first,
           row_number() OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date DESC) AS rn_last,
           count(*)     OVER (PARTITION BY f.symbol_id)                            AS rows_in_period
    FROM analytics.fact_daily_prices f
    CROSS JOIN latest l
    WHERE NOT f.is_preliminary
      AND f.trade_date > l.max_date - 30
)
SELECT r.symbol_id,
       s.symbol,
       min(r.trade_date)                                  AS period_start,
       max(r.trade_date)                                  AS period_end,
       max(r.close) FILTER (WHERE r.rn_first = 1)         AS start_close,
       max(r.close) FILTER (WHERE r.rn_last = 1)          AS end_close,
       (max(r.close) FILTER (WHERE r.rn_last = 1)
          / max(r.close) FILTER (WHERE r.rn_first = 1) - 1)::numeric(18,8) AS period_return,
       max(r.rows_in_period)                              AS rows_in_period
FROM ranked r
JOIN analytics.dim_symbol s USING (symbol_id)
GROUP BY r.symbol_id, s.symbol
HAVING max(r.rows_in_period) >= 2;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_top_movers_30d_symbol
    ON analytics.mv_top_movers_30d (symbol_id);

GRANT SELECT ON analytics.mv_top_movers_30d TO analytics_reader;