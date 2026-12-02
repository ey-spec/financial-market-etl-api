DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analytics_reader') THEN
        CREATE ROLE analytics_reader LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'etl_writer') THEN
        CREATE ROLE etl_writer LOGIN;
    END IF;
END
$$;

-- analytics_reader: read-only on analytics and ops. No access to raw or staging.
GRANT USAGE ON SCHEMA analytics, ops TO analytics_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics, ops TO analytics_reader;

-- etl_writer: the pipeline's role.
GRANT USAGE ON SCHEMA raw, staging, analytics, ops TO etl_writer;
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA raw TO etl_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA staging TO etl_writer;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA analytics, ops TO etl_writer;

-- Tables created by future migrations get the same rights automatically.
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics, ops GRANT SELECT ON TABLES TO analytics_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA raw GRANT SELECT, INSERT ON TABLES TO etl_writer;
ALTER DEFAULT PRIVILEGES IN SCHEMA staging GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO etl_writer;
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics, ops GRANT SELECT, INSERT, UPDATE ON TABLES TO etl_writer;