CREATE TABLE IF NOT EXISTS ops.pipeline_runs (
    run_id               uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    airflow_dag_id       text,
    airflow_run_id       text        UNIQUE,
    idempotency_key      text        UNIQUE,
    trigger_type         text        NOT NULL CHECK (trigger_type IN ('scheduled', 'manual', 'api')),
    mode                 text        NOT NULL CHECK (mode IN ('incremental', 'backfill', 'reprocess')),
    status               text        NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'success', 'failed')),
    quality_status       text        CHECK (quality_status IN ('pass', 'warn', 'fail', 'skipped')),
    params               jsonb       NOT NULL DEFAULT '{}'::jsonb,
    started_at           timestamptz,
    ended_at             timestamptz,
    symbols_requested    integer     NOT NULL DEFAULT 0 CHECK (symbols_requested >= 0),
    symbols_succeeded    integer     NOT NULL DEFAULT 0 CHECK (symbols_succeeded >= 0),
    symbols_no_new_data  integer     NOT NULL DEFAULT 0 CHECK (symbols_no_new_data >= 0),
    symbols_failed       integer     NOT NULL DEFAULT 0 CHECK (symbols_failed >= 0),
    symbols_quarantined  integer     NOT NULL DEFAULT 0 CHECK (symbols_quarantined >= 0),
    symbols_deferred     integer     NOT NULL DEFAULT 0 CHECK (symbols_deferred >= 0),
    rows_extracted       integer     NOT NULL DEFAULT 0 CHECK (rows_extracted >= 0),
    rows_rejected        integer     NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    duplicates_removed   integer     NOT NULL DEFAULT 0 CHECK (duplicates_removed >= 0),
    rows_inserted        integer     NOT NULL DEFAULT 0 CHECK (rows_inserted >= 0),
    rows_updated         integer     NOT NULL DEFAULT 0 CHECK (rows_updated >= 0),
    rows_unchanged       integer     NOT NULL DEFAULT 0 CHECK (rows_unchanged >= 0),
    rows_loaded          integer     NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    rows_recalculated    integer     NOT NULL DEFAULT 0 CHECK (rows_recalculated >= 0),
    error_type           text,
    error_message        text,
    created_at           timestamptz NOT NULL DEFAULT now(),
    CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at)
);

CREATE INDEX IF NOT EXISTS ix_pipeline_runs_created_at
    ON ops.pipeline_runs (created_at DESC);

CREATE INDEX IF NOT EXISTS ix_pipeline_runs_last_success
    ON ops.pipeline_runs (ended_at DESC)
    WHERE status = 'success';