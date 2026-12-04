from collections.abc import Mapping
from datetime import date

import numpy as np
import pandas as pd

METRIC_COLUMNS = (
    "daily_return",
    "ma_short",
    "ma_long",
    "vol_avg_short",
    "vol_avg_long",
    "volatility_long",
    "cumulative_return",
    "rolling_high_long",
    "rolling_low_long",
)


def compute_metrics(
    frame: pd.DataFrame,
    *,
    short: int,
    long: int,
    start_date: date,
    baseline_closes: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Add the metric columns to clean rows (new rows plus lookback rows), per symbol, oldest to newest.

    A window of N is the last N trading rows including the current one. Days are never filled,
    so a window with fewer than N rows, or with a null inside it, gives null.
    """
    ordered = frame.sort_values(["symbol", "trade_date"]).reset_index(drop=True)
    by_symbol = ordered.groupby("symbol", sort=False)
    volume = ordered["volume"].astype("float64")

    # Plain division instead of pct_change: no fill_method behaviour to depend on, and a zero previous close becomes null
    ordered["daily_return"] = (ordered["close"] / by_symbol["close"].shift(1) - 1).replace([np.inf, -np.inf], np.nan)

    ordered["ma_short"] = _rolling(ordered["close"], ordered["symbol"], short, "mean")
    ordered["ma_long"] = _rolling(ordered["close"], ordered["symbol"], long, "mean")
    ordered["vol_avg_short"] = _rolling(volume, ordered["symbol"], short, "mean")
    ordered["vol_avg_long"] = _rolling(volume, ordered["symbol"], long, "mean")
    # Sample standard deviation (n-1) of the last `long` returns, daily and not annualized
    ordered["volatility_long"] = _rolling(ordered["daily_return"], ordered["symbol"], long, "std")
    ordered["rolling_high_long"] = _rolling(ordered["high"], ordered["symbol"], long, "max")
    ordered["rolling_low_long"] = _rolling(ordered["low"], ordered["symbol"], long, "min")

    baselines = _resolve_baselines(ordered, start_date, baseline_closes or {})
    ordered["cumulative_return"] = ordered["close"] / ordered["symbol"].map(baselines).astype("float64") - 1
    return ordered


def _rolling(values: pd.Series, symbols: pd.Series, window: int, how: str) -> pd.Series:
    # min_periods=window makes the result null until the window is full, and null if any value inside it is null
    return values.groupby(symbols, sort=False).transform(lambda s: getattr(s.rolling(window, min_periods=window), how)())


def _resolve_baselines(ordered: pd.DataFrame, start_date: date, provided: Mapping[str, float]) -> dict[str, float]:
    # Baseline from the database (E2 decision) wins; otherwise the first row on or after start_date in this frame
    after_start = ordered[ordered["trade_date"] >= start_date]
    from_frame = {str(symbol): float(close) for symbol, close in after_start.groupby("symbol")["close"].first().items()}
    return {**from_frame, **provided}