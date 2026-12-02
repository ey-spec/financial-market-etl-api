CREATE TABLE IF NOT EXISTS ops.quality_results (
    result_id      bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id         uuid        NOT NULL REFERENCES ops.pipeline_runs (run_id),
    check_name     text        NOT NULL,
    symbol_id      bigint      REFERENCES analytics.dim_symbol (symbol_id),
    status         text        NOT NULL CHECK (status IN ('pass', 'warn', 'fail')),
    measured_value numeric,
    warn_threshold numeric,
    fail_threshold numeric,
    message        text,
    checked_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_quality_results_run_id
    ON ops.quality_results (run_id);