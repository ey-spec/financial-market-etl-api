CREATE TABLE IF NOT EXISTS ops.api_usage (
    provider     text        NOT NULL,
    usage_date   date        NOT NULL,
    credits_used integer     NOT NULL DEFAULT 0 CHECK (credits_used >= 0),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, usage_date)
);