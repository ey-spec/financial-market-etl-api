CREATE TABLE IF NOT EXISTS raw.raw_responses (
    raw_id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    landing_id          uuid        NOT NULL UNIQUE,
    run_id              uuid        NOT NULL REFERENCES ops.pipeline_runs (run_id),
    provider            text        NOT NULL,
    purpose             text        NOT NULL CHECK (purpose IN ('primary', 'cross_check', 'latest_price')),
    symbol              text        NOT NULL,
    source_endpoint     text        NOT NULL,
    request_params      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    http_status         integer     NOT NULL CHECK (http_status BETWEEN 100 AND 599),
    fetched_at          timestamptz NOT NULL,
    has_preliminary_bar boolean     NOT NULL DEFAULT false,
    payload             jsonb       NOT NULL,
    inserted_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT raw_responses_no_secrets CHECK (
        NOT (request_params ?| ARRAY['apikey', 'api_token'])
        AND source_endpoint !~* '(apikey|api_token)'
    )
);

CREATE INDEX IF NOT EXISTS ix_raw_responses_run_id
    ON raw.raw_responses (run_id);

CREATE INDEX IF NOT EXISTS ix_raw_responses_symbol_purpose_fetched
    ON raw.raw_responses (symbol, purpose, fetched_at DESC);

CREATE OR REPLACE FUNCTION raw.block_modification()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'raw.% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END;
$$;

CREATE OR REPLACE TRIGGER trg_raw_responses_append_only
    BEFORE UPDATE OR DELETE ON raw.raw_responses
    FOR EACH ROW EXECUTE FUNCTION raw.block_modification();

CREATE OR REPLACE TRIGGER trg_raw_responses_no_truncate
    BEFORE TRUNCATE ON raw.raw_responses
    FOR EACH STATEMENT EXECUTE FUNCTION raw.block_modification();