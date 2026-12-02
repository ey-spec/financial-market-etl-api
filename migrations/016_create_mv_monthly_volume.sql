CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_monthly_volume AS
WITH monthly AS (
    SELECT f.symbol_id,
           date_trunc('month', f.trade_date)::date AS month_start,
           avg(f.volume)::numeric(20,2)            AS avg_volume,
           count(*)                                AS trading_days
    FROM analytics.fact_daily_prices f
    WHERE NOT f.is_preliminary
      AND f.volume IS NOT NULL
    GROUP BY f.symbol_id, date_trunc('month', f.trade_date)
)
SELECT m.symbol_id,
       s.symbol,
       m.month_start,
       m.avg_volume,
       m.trading_days,
       lag(m.avg_volume) OVER w AS prev_month_avg_volume,
       ((m.avg_volume / NULLIF(lag(m.avg_volume) OVER w, 0)) - 1)::numeric(18,8) AS change_vs_prev_month
FROM monthly m
JOIN analytics.dim_symbol s USING (symbol_id)
WINDOW w AS (PARTITION BY m.symbol_id ORDER BY m.month_start);

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_monthly_volume_symbol_month
    ON analytics.mv_monthly_volume (symbol_id, month_start);

GRANT SELECT ON analytics.mv_monthly_volume TO analytics_reader;