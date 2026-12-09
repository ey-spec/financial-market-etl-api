from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

import psycopg

from app.core.config import BackendSettings
from app.core.exceptions import NotFoundError, ValidationError
from app.repositories.prices_repository import PricesRepository
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.schemas.market_data import MarketDataResponse, SymbolPricesResponse
from app.schemas.overview import MarketTrendPoint, MarketTrendResponse, MarketTrendSeries
from app.services._mappers import to_daily_price_item

_ALLOWED_SORT_FIELDS = frozenset(
    {
        "trade_date",
        "symbol",
        "open",
        "high",
        "low",
        "close",
        "adjusted_close",
        "volume",
        "daily_return",
        "cumulative_return",
        "ma_short",
        "ma_long",
        "vol_avg_short",
        "vol_avg_long",
        "volatility_long",
        "rolling_high_long",
        "rolling_low_long",
    }
)


def _csv_safe(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return f"'{text}"
    return text


class MarketDataService:
    """Business logic for symbol price series, explorer queries, normalized trends, and CSV export."""

    def __init__(
        self,
        *,
        conn: psycopg.Connection[Any],
        symbols_repo: SymbolsRepository,
        prices_repo: PricesRepository,
        system_repo: SystemRepository,
        settings: BackendSettings,
    ) -> None:
        self._conn = conn
        self._symbols_repo = symbols_repo
        self._prices_repo = prices_repo
        self._system_repo = system_repo
        self._settings = settings

    def _resolve_and_validate_range(
        self,
        start_date: date | None,
        end_date: date | None,
        *,
        default_days: int | None = None,
    ) -> tuple[date, date]:
        stats = self._prices_repo.get_overview_stats(self._conn)
        anchor_end = end_date or stats.latest_trading_date or date.today()
        span = default_days if default_days is not None else self._settings.default_price_range_days
        resolved_start = start_date or (anchor_end - timedelta(days=span))
        resolved_end = anchor_end

        if resolved_start > resolved_end:
            raise ValidationError(
                f"start_date ({resolved_start.isoformat()}) must not be after end_date ({resolved_end.isoformat()})",
                details=[{"field": "start_date", "message": "start_date must be <= end_date"}],
            )
        if (resolved_end - resolved_start).days > self._settings.max_price_range_days:
            raise ValidationError(
                f"Date range exceeds maximum allowed window of {self._settings.max_price_range_days} days",
                details=[{"field": "end_date", "message": "Date range exceeds configured maximum"}],
            )
        return resolved_start, resolved_end

    def get_symbol_prices(
        self,
        *,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        include_preliminary: bool = False,
        sort_order: str = "asc",
        limit: int = 1000,
        offset: int = 0,
    ) -> SymbolPricesResponse:
        if sort_order not in ("asc", "desc"):
            raise ValidationError("sort_order must be 'asc' or 'desc'")
        sym_record = self._symbols_repo.get_symbol(self._conn, symbol)
        if sym_record is None:
            raise NotFoundError(f"Symbol '{symbol}' was not found", code="symbol_not_found")

        resolved_start, resolved_end = self._resolve_and_validate_range(start_date, end_date)
        rows, total = self._prices_repo.get_symbol_prices(
            self._conn,
            symbol=sym_record.symbol,
            start_date=resolved_start,
            end_date=resolved_end,
            include_preliminary=include_preliminary,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return SymbolPricesResponse(
            symbol=sym_record.symbol,
            start_date=resolved_start,
            end_date=resolved_end,
            include_preliminary=include_preliminary,
            short_window=self._settings.metric_window_short,
            long_window=self._settings.metric_window_long,
            items=[to_daily_price_item(r) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
            as_of=as_of,
        )

    def query_market_data(
        self,
        *,
        symbols: Sequence[str] | None = None,
        exchange: str | None = None,
        search: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        include_preliminary: bool = False,
        sort_by: str = "trade_date",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> MarketDataResponse:
        if start_date is not None and end_date is not None and start_date > end_date:
            raise ValidationError(
                f"start_date ({start_date.isoformat()}) must not be after end_date ({end_date.isoformat()})",
                details=[{"field": "start_date", "message": "start_date must be <= end_date"}],
            )
        if sort_by not in _ALLOWED_SORT_FIELDS:
            raise ValidationError(
                f"Invalid sort_by field '{sort_by}'",
                details=[{"field": "sort_by", "allowed": sorted(_ALLOWED_SORT_FIELDS)}],
            )
        if sort_order not in ("asc", "desc"):
            raise ValidationError("sort_order must be 'asc' or 'desc'")

        rows, total = self._prices_repo.query_market_data(
            self._conn,
            symbols=symbols,
            exchange=exchange,
            search=search,
            start_date=start_date,
            end_date=end_date,
            include_preliminary=include_preliminary,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return MarketDataResponse(
            items=[to_daily_price_item(r) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
            short_window=self._settings.metric_window_short,
            long_window=self._settings.metric_window_long,
            as_of=as_of,
        )

    def export_market_data_csv(
        self,
        *,
        symbols: Sequence[str] | None = None,
        exchange: str | None = None,
        search: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        include_preliminary: bool = False,
        sort_by: str = "trade_date",
        sort_order: str = "desc",
    ) -> str:
        result = self.query_market_data(
            symbols=symbols,
            exchange=exchange,
            search=search,
            start_date=start_date,
            end_date=end_date,
            include_preliminary=include_preliminary,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=self._settings.max_export_rows,
            offset=0,
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "symbol",
                "exchange",
                "currency",
                "trade_date",
                "open",
                "high",
                "low",
                "close",
                "adjusted_close",
                "volume",
                "daily_return",
                "cumulative_return",
                "ma_short",
                "ma_long",
                "vol_avg_short",
                "vol_avg_long",
                "volatility_long",
                "rolling_high_long",
                "rolling_low_long",
                "has_missing_values",
                "is_preliminary",
            ]
        )
        for item in result.items:
            writer.writerow(
                [
                    _csv_safe(item.symbol),
                    _csv_safe(item.exchange),
                    _csv_safe(item.currency),
                    item.trade_date.isoformat(),
                    item.open if item.open is not None else "",
                    item.high if item.high is not None else "",
                    item.low if item.low is not None else "",
                    item.close,
                    item.adjusted_close if item.adjusted_close is not None else "",
                    item.volume if item.volume is not None else "",
                    item.daily_return if item.daily_return is not None else "",
                    item.cumulative_return if item.cumulative_return is not None else "",
                    item.ma_short if item.ma_short is not None else "",
                    item.ma_long if item.ma_long is not None else "",
                    item.vol_avg_short if item.vol_avg_short is not None else "",
                    item.vol_avg_long if item.vol_avg_long is not None else "",
                    item.volatility_long if item.volatility_long is not None else "",
                    item.rolling_high_long if item.rolling_high_long is not None else "",
                    item.rolling_low_long if item.rolling_low_long is not None else "",
                    item.has_missing_values,
                    item.is_preliminary,
                ]
            )
        return buffer.getvalue()

    def get_normalized_market_trend(
        self,
        *,
        symbols: Sequence[str] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        include_preliminary: bool = False,
    ) -> MarketTrendResponse:
        resolved_start, resolved_end = self._resolve_and_validate_range(start_date, end_date, default_days=90)

        target_symbols = [s.strip().upper() for s in (symbols or []) if s.strip()]
        if not target_symbols:
            active_symbols, _ = self._symbols_repo.list_symbols(
                self._conn,
                is_active=True,
                limit=5,
                offset=0,
            )
            target_symbols = [s.symbol for s in active_symbols]

        points = self._prices_repo.get_multi_symbol_closes(
            self._conn,
            symbols=target_symbols,
            start_date=resolved_start,
            end_date=resolved_end,
            include_preliminary=include_preliminary,
        )

        grouped: dict[str, list[Any]] = defaultdict(list)
        for pt in points:
            grouped[pt.symbol].append(pt)

        series_list: list[MarketTrendSeries] = []
        for sym in target_symbols:
            sym_pts = grouped.get(sym, [])
            if not sym_pts:
                series_list.append(MarketTrendSeries(symbol=sym, base_date=None, base_close=None, points=[]))
                continue
            base_pt = sym_pts[0]
            base_close = base_pt.close
            normalized_points = [
                MarketTrendPoint(
                    trade_date=p.trade_date,
                    close=p.close,
                    normalized_return=round((p.close / base_close) - 1.0, 8) if base_close > 0 else 0.0,
                    is_preliminary=p.is_preliminary,
                )
                for p in sym_pts
            ]
            series_list.append(
                MarketTrendSeries(
                    symbol=sym,
                    base_date=base_pt.trade_date,
                    base_close=base_close,
                    points=normalized_points,
                )
            )

        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return MarketTrendResponse(
            start_date=resolved_start,
            end_date=resolved_end,
            include_preliminary=include_preliminary,
            series=series_list,
            as_of=as_of,
        )
