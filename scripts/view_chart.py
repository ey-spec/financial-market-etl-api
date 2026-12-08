import argparse
from datetime import date
from pathlib import Path

from etl.analytics.charts import ChartFormat, fetch_price_series, render_price_chart
from etl.config import Settings
from etl.db import connect_analytics_reader


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a close price + moving averages chart from the analytics layer (UC-16)")
    parser.add_argument("--symbol", required=True, help="Configured symbol to chart, e.g. AAPL")
    parser.add_argument("--start", required=True, type=date.fromisoformat, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="End date (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, help="Output file path (default: docs/<symbol>_chart.<format>)")
    parser.add_argument("--format", choices=["png", "html"], default="png", help="Output chart format (png or html)")
    parser.add_argument("--volume", action="store_true", help="Include a trading volume subplot")
    parser.add_argument("--include-preliminary", action="store_true", help="Include and highlight preliminary bars")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings()  # type: ignore[call-arg]
    chart_format: ChartFormat = args.format
    output_path: Path = args.output or Path("docs") / f"{args.symbol}_{args.start.isoformat()}_{args.end.isoformat()}.{chart_format}"

    with connect_analytics_reader() as conn:
        rows = fetch_price_series(
            conn,
            args.symbol,
            args.start,
            args.end,
            include_preliminary=args.include_preliminary,
        )

    if not rows:
        print(f"No analytics data found for {args.symbol} between {args.start.isoformat()} and {args.end.isoformat()}.")
        return

    saved = render_price_chart(
        rows,
        symbol=args.symbol,
        output_path=output_path,
        chart_format=chart_format,
        include_volume=args.volume,
        short_window=settings.metric_window_short,
        long_window=settings.metric_window_long,
    )
    print(f"Saved chart to {saved}")


if __name__ == "__main__":
    main()
