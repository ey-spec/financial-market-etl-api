import argparse
from uuid import UUID

from etl.analytics.reports import (
    ANALYTICAL_QUERIES,
    fetch_quality_report,
    fetch_run_details,
    fetch_run_history,
    run_analytical_query,
)
from etl.db import connect_analytics_reader


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect run history (UC-13), quality reports (UC-14), or run analytical SQL queries (UC-15)")
    sub = parser.add_subparsers(dest="command", required=True)

    runs_cmd = sub.add_parser("runs", help="List recent pipeline runs (UC-13)")
    runs_cmd.add_argument("--limit", type=int, default=20, help="Number of recent runs to show")

    run_cmd = sub.add_parser("run", help="Show details and per-symbol counters for one run (UC-13)")
    run_cmd.add_argument("run_id", type=UUID, help="Pipeline run UUID")

    quality_cmd = sub.add_parser("quality", help="Show the data-quality report for a run (UC-14)")
    quality_cmd.add_argument("run_id", type=UUID, help="Pipeline run UUID")

    query_cmd = sub.add_parser("query", help="Run a documented analytical SQL query (UC-15)")
    query_cmd.add_argument("name", choices=sorted(ANALYTICAL_QUERIES), help="Analytical query name")
    query_cmd.add_argument("--limit", type=int, default=25, help="Max rows to print")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with connect_analytics_reader() as conn:
        if args.command == "runs":
            runs = fetch_run_history(conn, limit=args.limit)
            if not runs:
                print("No pipeline runs found.")
                return
            for r in runs:
                print(
                    f"{r.run_id} | {r.mode} ({r.trigger_type}) | status={r.status} quality={r.quality_status} | "
                    f"symbols={r.symbols_succeeded}/{r.symbols_requested} loaded={r.rows_loaded} err={r.error_type or '-'}"
                )
        elif args.command == "run":
            details = fetch_run_details(conn, args.run_id)
            if details is None:
                print(f"Run {args.run_id} not found.")
                return
            r = details.run
            print(f"Run {r.run_id} [{r.mode}/{r.trigger_type}] status={r.status} quality={r.quality_status}")
            if r.error_type:
                print(f"Error: {r.error_type}: {r.error_message}")
            for s in details.symbols:
                print(
                    f"  {s.symbol} (batch {s.batch_no}, {s.provider}): {s.status} "
                    f"extracted={s.rows_extracted} rejected={s.rows_rejected} loaded={s.rows_loaded}"
                )
        elif args.command == "quality":
            report = fetch_quality_report(conn, args.run_id)
            if report is None:
                print(f"Run {args.run_id} not found.")
                return
            if report.quality_status in (None, "skipped"):
                print(f"Quality checks were skipped for run {args.run_id} (quality_status={report.quality_status}).")
                return
            print(
                f"Quality {report.quality_status}: pass={report.pass_count} warn={report.warn_count} fail={report.fail_count}"
            )
            for chk in report.non_pass_checks:
                print(
                    f"  [{chk.status}] {chk.check_name} ({chk.symbol or '-'}): "
                    f"value={chk.measured_value} warn={chk.warn_threshold} fail={chk.fail_threshold} - {chk.message}"
                )
        elif args.command == "query":
            columns, rows = run_analytical_query(conn, args.name)
            print(" | ".join(columns))
            for row in rows[: args.limit]:
                print(" | ".join(str(v) for v in row))


if __name__ == "__main__":
    main()
