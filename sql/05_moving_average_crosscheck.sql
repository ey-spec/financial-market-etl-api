-- UC-15 / FR-6.1: Moving-average cross-check comparing SQL AVG OVER window calculations
-- against the Pandas-computed ma_short (7-row) and ma_long (30-row) columns in fact_daily_prices.
WITH sql_mas AS (
    SELECT s.symbol,
           f.trade_date,
           f.close,
           f.ma_short,
           f.ma_long,
           count(*) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)  AS win_7_count,
           avg(f.close) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS sql_ma_7,
           count(*) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS win_30_count,
           avg(f.close) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS sql_ma_30
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s USING (symbol_id)
    WHERE NOT f.is_preliminary
)
SELECT symbol,
       trade_date,
       close,
       ma_short,
       CASE WHEN win_7_count = 7 THEN sql_ma_7::numeric(18, 6) ELSE NULL END AS sql_ma_7,
       (ma_short - CASE WHEN win_7_count = 7 THEN sql_ma_7::numeric(18, 6) ELSE NULL END) AS diff_ma_7,
       ma_long,
       CASE WHEN win_30_count = 30 THEN sql_ma_30::numeric(18, 6) ELSE NULL END AS sql_ma_30,
       (ma_long - CASE WHEN win_30_count = 30 THEN sql_ma_30::numeric(18, 6) ELSE NULL END) AS diff_ma_30
FROM sql_mas
ORDER BY symbol, trade_date;
