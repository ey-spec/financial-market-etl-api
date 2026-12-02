CREATE TABLE IF NOT EXISTS analytics.dim_symbol (
    symbol_id         bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    symbol            text        NOT NULL UNIQUE,
    name              text,
    exchange          text        NOT NULL,
    mic_code          text,
    currency          text,
    exchange_timezone text,
    instrument_type   text,
    primary_provider  text        NOT NULL,
    is_active         boolean     NOT NULL DEFAULT true,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);