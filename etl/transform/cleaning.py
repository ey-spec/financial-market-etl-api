from dataclasses import dataclass

import pandas as pd

PRICE_COLUMNS = ("open", "high", "low", "close", "adjusted_close")
# adjusted_close is not here: Twelve Data never supplies it, so null there is normal, not "missing"
FLAGGED_COLUMNS = ("open", "high", "low", "volume")


@dataclass(frozen=True)
class CleaningResult:
    rows: pd.DataFrame
    duplicates_removed: int
    rows_rejected: int


def clean_bars(frame: pd.DataFrame) -> CleaningResult:
    """Dedupe on (symbol, trade_date), reject invalid rows, flag missing values.

    Expects the parsed columns plus `fetched_at` and `is_preliminary`.
    Counts are totals for the frame, so the service calls this once per symbol.
    """
    # Latest fetch wins; a stable sort keeps the original order for equal timestamps
    deduped = frame.sort_values("fetched_at", kind="stable").drop_duplicates(["symbol", "trade_date"], keep="last")
    duplicates_removed = len(frame) - len(deduped)

    invalid = _invalid_mask(deduped)
    rows = deduped.loc[~invalid].copy()
    rows["volume"] = rows["volume"].astype("Int64")
    rows["has_missing_values"] = rows[list(FLAGGED_COLUMNS)].isna().any(axis=1)
    rows = rows.drop(columns="fetched_at").sort_values(["symbol", "trade_date"]).reset_index(drop=True)

    return CleaningResult(rows=rows, duplicates_removed=duplicates_removed, rows_rejected=int(invalid.sum()))


def _invalid_mask(frame: pd.DataFrame) -> pd.Series:
    # Comparisons against NaN are False, so optional columns that are null are never rejected here
    missing_close = frame["close"].isna()
    non_positive_price = (frame[list(PRICE_COLUMNS)] <= 0).any(axis=1)
    negative_volume = (frame["volume"] < 0).fillna(False).astype(bool)
    non_integer_volume = (frame["volume"].notna() & ((frame["volume"] % 1) != 0)).astype(bool)
    high_below_low = frame["high"] < frame["low"]
    return missing_close | non_positive_price | negative_volume | non_integer_volume | high_below_low