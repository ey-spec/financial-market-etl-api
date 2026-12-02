CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.mv_symbol_volume_stats AS
SELECT f.symbol_id,
       s.symbol,
       avg(f.volume)::numeric(20,2) AS avg_volume,
       min(f.volume)                AS min_volume,
       max(f.volume)                AS max_volume,
       count(*)                     AS trading_days
FROM analytics.fact_daily_prices f
JOIN analytics.dim_symbol s USING (symbol_id)
WHERE NOT f.is_preliminary
  AND f.volume IS NOT NULL
GROUP BY f.symbol_id, s.symbol;

CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_symbol_volume_stats_symbol
    ON analytics.mv_symbol_volume_stats (symbol_id);

GRANT SELECT ON analytics.mv_symbol_volume_stats TO analytics_reader;