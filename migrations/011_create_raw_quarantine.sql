CREATE TABLE IF NOT EXISTS raw.quarantine (
    quarantine_id   bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    landing_id      uuid        NOT NULL UNIQUE,
    run_id          uuid        NOT NULL REFERENCES ops.pipeline_runs (run_id),
    provider        text        NOT NULL,
    symbol          text        NOT NULL,
    source_endpoint text        NOT NULL,
    request_params  jsonb       NOT NULL DEFAULT '{}'::jsonb,
    http_status     integer     NOT NULL CHECK (http_status BETWEEN 100 AND 599),
    fetched_at      timestamptz NOT NULL,
    failure_reason  text        NOT NULL,
    response_body   text        NOT NULL,
    quarantined_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT quarantine_no_secrets CHECK (
        NOT (request_params ?| ARRAY['apikey', 'api_token'])
        AND source_endpoint !~* '(apikey|api_token)'
    )
);

CREATE INDEX IF NOT EXISTS ix_quarantine_run_id
    ON raw.quarantine (run_id);