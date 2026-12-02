CREATE TABLE IF NOT EXISTS staging.stg_api_responses (
    landing_id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id              uuid        NOT NULL REFERENCES ops.pipeline_runs (run_id),
    batch_no            integer     NOT NULL CHECK (batch_no >= 1),
    provider            text        NOT NULL,
    purpose             text        NOT NULL CHECK (purpose IN ('primary', 'cross_check', 'latest_price')),
    symbol              text        NOT NULL,
    source_endpoint     text        NOT NULL,
    request_params      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    http_status         integer     NOT NULL CHECK (http_status BETWEEN 100 AND 599),
    fetched_at          timestamptz NOT NULL DEFAULT now(),
    has_preliminary_bar boolean     NOT NULL DEFAULT false,
    body                text        NOT NULL,
    validation_status   text        NOT NULL DEFAULT 'pending' CHECK (validation_status IN ('pending', 'valid', 'invalid')),
    failure_reason      text,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_stg_api_responses_run_validation
    ON staging.stg_api_responses (run_id, validation_status);