CREATE TABLE IF NOT EXISTS ops.symbol_watermark (
    symbol_id        bigint      PRIMARY KEY REFERENCES analytics.dim_symbol (symbol_id),
    last_loaded_date date        NOT NULL,
    run_id           uuid        REFERENCES ops.pipeline_runs (run_id),
    updated_at       timestamptz NOT NULL DEFAULT now()
);