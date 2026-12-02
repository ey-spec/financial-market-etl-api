CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_best_worst_days AS
WITH ranked AS (
    SELECT f.symbol_id,
           f.trade_date,
           f.daily_return,
           rank() OVER (PARTITION BY f.symbol_id ORDER BY f.daily_return DESC) AS best_rank,
           rank() OVER (PARTITION BY f.symbol_id ORDER BY f.daily_return ASC)  AS worst_rank
    FROM analytics.fact_daily_prices f
    WHERE NOT f.is_preliminary
      AND f.daily_return IS NOT NULL
)
SELECT r.symbol_id,
       s.symbol,
       r.trade_date,
       r.daily_return,
       r.best_rank,
       r.worst_rank
FROM ranked r
JOIN analytics.dim_symbol s USING (symbol_id)
WHERE r.best_rank <= 5
   OR r.worst_rank <= 5;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_best_worst_days_symbol_date
    ON analytics.mv_best_worst_days (symbol_id, trade_date);

GRANT SELECT ON analytics.mv_best_worst_days TO analytics_reader;