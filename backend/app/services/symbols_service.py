from __future__ import annotations

from typing import Any

import psycopg

from app.core.exceptions import NotFoundError
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.schemas.symbol import ExchangeListResponse, SymbolDetailResponse, SymbolListResponse
from app.services._mappers import to_symbol_item


class SymbolService:
    """Business logic for retrieving configured and discovered market symbols."""

    def __init__(
        self,
        *,
        conn: psycopg.Connection[Any],
        symbols_repo: SymbolsRepository,
        system_repo: SystemRepository,
    ) -> None:
        self._conn = conn
        self._symbols_repo = symbols_repo
        self._system_repo = system_repo

    def list_symbols(
        self,
        *,
        exchange: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> SymbolListResponse:
        rows, total = self._symbols_repo.list_symbols(
            self._conn,
            exchange=exchange,
            is_active=is_active,
            search=search,
            limit=limit,
            offset=offset,
        )
        exchanges = self._symbols_repo.list_exchanges(self._conn)
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return SymbolListResponse(
            items=[to_symbol_item(r) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
            exchanges=exchanges,
            as_of=as_of,
        )

    def get_symbol_detail(self, symbol: str) -> SymbolDetailResponse:
        rec = self._symbols_repo.get_symbol(self._conn, symbol)
        if rec is None:
            raise NotFoundError(f"Symbol '{symbol}' was not found", code="symbol_not_found")
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return SymbolDetailResponse(symbol=to_symbol_item(rec), as_of=as_of)

    def list_exchanges(self) -> ExchangeListResponse:
        return ExchangeListResponse(exchanges=self._symbols_repo.list_exchanges(self._conn))
