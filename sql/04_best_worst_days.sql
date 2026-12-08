-- UC-15 / FR-6.1, FR-6.2: Best 5 and worst 5 trading days per symbol by daily return.
-- Ties share a rank (RANK). Excludes preliminary bars and NULL daily returns.
WITH ranked AS (
    SELECT s.symbol,
           f.trade_date,
           f.daily_return,
           rank() OVER (PARTITION BY f.symbol_id ORDER BY f.daily_return DESC) AS best_rank,
           rank() OVER (PARTITION BY f.symbol_id ORDER BY f.daily_return ASC)  AS worst_rank
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s USING (symbol_id)
    WHERE NOT f.is_preliminary
      AND f.daily_return IS NOT NULL
)
SELECT symbol,
       trade_date,
       daily_return,
       best_rank,
       worst_rank,
       CASE
           WHEN best_rank <= 5 AND worst_rank <= 5 THEN 'both'
           WHEN best_rank <= 5 THEN 'best'
           ELSE 'worst'
       END AS bucket
FROM ranked
WHERE best_rank <= 5
   OR worst_rank <= 5
ORDER BY symbol, daily_return DESC, trade_date;
