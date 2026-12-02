CREATE TABLE IF NOT EXISTS ops.pipeline_run_symbols (
    run_id             uuid        NOT NULL REFERENCES ops.pipeline_runs (run_id),
    symbol             text        NOT NULL,
    provider           text        NOT NULL,
    batch_no           integer     CHECK (batch_no >= 1),
    status             text        NOT NULL DEFAULT 'pending'
                                   CHECK (status IN ('pending', 'success', 'no_new_data', 'failed', 'quarantined', 'deferred')),
    rows_extracted     integer     NOT NULL DEFAULT 0 CHECK (rows_extracted >= 0),
    rows_rejected      integer     NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    duplicates_removed integer     NOT NULL DEFAULT 0 CHECK (duplicates_removed >= 0),
    rows_inserted      integer     NOT NULL DEFAULT 0 CHECK (rows_inserted >= 0),
    rows_updated       integer     NOT NULL DEFAULT 0 CHECK (rows_updated >= 0),
    rows_unchanged     integer     NOT NULL DEFAULT 0 CHECK (rows_unchanged >= 0),
    rows_loaded        integer     NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    rows_recalculated  integer     NOT NULL DEFAULT 0 CHECK (rows_recalculated >= 0),
    error_type         text,
    error_message      text,
    started_at         timestamptz,
    ended_at           timestamptz,
    updated_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, symbol),
    CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at)
);