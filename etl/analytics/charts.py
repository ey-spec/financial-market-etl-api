import html
import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal

import matplotlib
import psycopg

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

ChartFormat = Literal["png", "html"]

FETCH_PRICE_SERIES_SQL = """
SELECT f.trade_date,
       f.close,
       f.ma_short,
       f.ma_long,
       f.volume,
       f.is_preliminary
FROM analytics.fact_daily_prices f
JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
WHERE s.symbol = %s
  AND f.trade_date BETWEEN %s AND %s
  AND (%s OR NOT f.is_preliminary)
ORDER BY f.trade_date ASC
"""


@dataclass(frozen=True)
class PriceSeriesRow:
    trade_date: date
    close: float
    ma_short: float | None
    ma_long: float | None
    volume: int | None
    is_preliminary: bool


def fetch_price_series(
    conn: psycopg.Connection[Any],
    symbol: str,
    start_date: date,
    end_date: date,
    *,
    include_preliminary: bool = False,
) -> list[PriceSeriesRow]:
    """Read daily close, moving averages, and volume from the analytics layer (UC-16 / FR-9.4)."""
    if start_date > end_date:
        raise ValueError(f"start_date ({start_date.isoformat()}) must not be after end_date ({end_date.isoformat()})")
    rows = conn.execute(
        FETCH_PRICE_SERIES_SQL,
        (symbol, start_date, end_date, include_preliminary),
    ).fetchall()
    return [
        PriceSeriesRow(
            trade_date=r[0],
            close=float(r[1]),
            ma_short=float(r[2]) if r[2] is not None else None,
            ma_long=float(r[3]) if r[3] is not None else None,
            volume=int(r[4]) if r[4] is not None else None,
            is_preliminary=bool(r[5]),
        )
        for r in rows
    ]


def render_price_chart(
    rows: Sequence[PriceSeriesRow],
    *,
    symbol: str,
    output_path: Path,
    chart_format: ChartFormat | None = None,
    include_volume: bool = False,
    short_window: int = 7,
    long_window: int = 30,
) -> Path | None:
    """Render close price + moving averages (and optional volume) to PNG or HTML.

    Returns the output Path, or None when `rows` is empty (UC-16 A1).
    """
    if not rows:
        return None

    fmt: ChartFormat = chart_format or ("html" if output_path.suffix.lower() == ".html" else "png")
    dates = [r.trade_date for r in rows]
    closes = [r.close for r in rows]

    # Leading NULL moving averages stay absent so lines start when the window is full (UC-16 A2)
    short_pts = [(r.trade_date, r.ma_short) for r in rows if r.ma_short is not None]
    long_pts = [(r.trade_date, r.ma_long) for r in rows if r.ma_long is not None]
    prelim_pts = [(r.trade_date, r.close) for r in rows if r.is_preliminary]

    if include_volume:
        fig, (ax_price, ax_vol) = plt.subplots(
            2,
            1,
            figsize=(12, 7),
            sharex=True,
            gridspec_kw={"height_ratios": [3, 1]},
        )
    else:
        fig, ax_price = plt.subplots(figsize=(12, 5))
        ax_vol = None

    ax_price.plot(dates, closes, label="Close", linewidth=1.8, color="#1f77b4")
    if short_pts:
        ax_price.plot(
            [p[0] for p in short_pts],
            [p[1] for p in short_pts],
            label=f"MA ({short_window})",
            linewidth=1.4,
            color="#ff7f0e",
        )
    if long_pts:
        ax_price.plot(
            [p[0] for p in long_pts],
            [p[1] for p in long_pts],
            label=f"MA ({long_window})",
            linewidth=1.4,
            color="#2ca02c",
        )
    if prelim_pts:
        ax_price.scatter(
            [p[0] for p in prelim_pts],
            [p[1] for p in prelim_pts],
            label="Preliminary bar",
            color="#d62728",
            marker="o",
            zorder=5,
        )

    ax_price.set_title(f"{symbol} Close Price & Moving Averages ({dates[0].isoformat()} to {dates[-1].isoformat()})")
    ax_price.set_ylabel("Price")
    ax_price.grid(True, linestyle="--", alpha=0.35)
    ax_price.legend(loc="best")

    if ax_vol is not None:
        vol_pts = [(r.trade_date, r.volume) for r in rows if r.volume is not None]
        if vol_pts:
            ax_vol.bar([p[0] for p in vol_pts], [p[1] for p in vol_pts], color="#7f7f7f", alpha=0.65, width=0.8)
        ax_vol.set_ylabel("Volume")
        ax_vol.set_xlabel("Trade Date")
        ax_vol.grid(True, linestyle="--", alpha=0.35)
        ax_vol.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))  # type: ignore[no-untyped-call]
    else:
        ax_price.set_xlabel("Trade Date")
        ax_price.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))  # type: ignore[no-untyped-call]

    fig.autofmt_xdate()
    fig.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "png":
        fig.savefig(output_path, format="png", dpi=150)
    else:
        svg_buf = io.StringIO()
        fig.savefig(svg_buf, format="svg")
        svg_markup = svg_buf.getvalue()
        safe_symbol = html.escape(symbol)
        doc = (
            "<!DOCTYPE html>\n"
            "<html lang=\"en\">\n"
            "<head>\n"
            "  <meta charset=\"utf-8\">\n"
            f"  <title>{safe_symbol} Price Chart</title>\n"
            "  <style>body{font-family:system-ui,sans-serif;margin:24px;background:#fafafa;}"
            ".card{background:#fff;padding:20px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.1);max-width:1240px;margin:auto;}"
            "svg{width:100%;height:auto;}</style>\n"
            "</head>\n"
            "<body>\n"
            "  <div class=\"card\">\n"
            f"    {svg_markup}\n"
            "  </div>\n"
            "</body>\n"
            "</html>\n"
        )
        output_path.write_text(doc, encoding="utf-8")
    plt.close(fig)
    return output_path
