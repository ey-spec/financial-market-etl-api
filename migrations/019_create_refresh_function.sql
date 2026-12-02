CREATE OR REPLACE FUNCTION analytics.refresh_materialized_views()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, analytics
AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_symbol_volume_stats;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_monthly_volume;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_best_worst_days;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analytics.mv_top_movers_30d;
END;
$$;

REVOKE ALL ON FUNCTION analytics.refresh_materialized_views() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION analytics.refresh_materialized_views() TO etl_writer;