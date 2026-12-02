CREATE TABLE IF NOT EXISTS analytics.fact_daily_prices (
    symbol_id          bigint        NOT NULL REFERENCES analytics.dim_symbol (symbol_id),
    trade_date         date          NOT NULL REFERENCES analytics.dim_date (full_date),
    open               numeric(18,6) CHECK (open > 0),
    high               numeric(18,6) CHECK (high > 0),
    low                numeric(18,6) CHECK (low > 0),
    close              numeric(18,6) NOT NULL CHECK (close > 0),
    adjusted_close     numeric(18,6) CHECK (adjusted_close > 0),
    volume             bigint        CHECK (volume >= 0),
    daily_return       numeric(18,8),
    ma_short           numeric(18,6),
    ma_long            numeric(18,6),
    vol_avg_short      numeric(20,2),
    vol_avg_long       numeric(20,2),
    volatility_long    numeric(18,8),
    cumulative_return  numeric(18,8),
    rolling_high_long  numeric(18,6),
    rolling_low_long   numeric(18,6),
    has_missing_values boolean       NOT NULL DEFAULT false,
    is_preliminary     boolean       NOT NULL DEFAULT false,
    run_id             uuid          NOT NULL REFERENCES ops.pipeline_runs (run_id),
    created_at         timestamptz   NOT NULL DEFAULT now(),
    updated_at         timestamptz   NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol_id, trade_date),
    CHECK (high IS NULL OR low IS NULL OR high >= low)
);

CREATE INDEX IF NOT EXISTS ix_fact_daily_prices_trade_date
    ON analytics.fact_daily_prices (trade_date);