import { useQuery } from "@tanstack/react-query";
import {
  symbolsApi,
  type ListSymbolsParams,
  type SymbolPricesParams,
} from "@/services/api/symbols.api";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function useSymbols(params?: ListSymbolsParams) {
  return useQuery({
    queryKey: ["symbols", params],
    queryFn: ({ signal }) => symbolsApi.listSymbols(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useExchanges() {
  return useQuery({
    queryKey: ["symbols", "exchanges"],
    queryFn: ({ signal }) => symbolsApi.listExchanges(signal),
  });
}

export function useSymbolDetail(symbol: string | undefined) {
  return useQuery({
    queryKey: ["symbols", "detail", symbol],
    queryFn: ({ signal }) => symbolsApi.getSymbolDetail(symbol as string, signal),
    enabled: Boolean(symbol),
  });
}

export function useSymbolPrices(symbol: string | undefined, params?: SymbolPricesParams) {
  return useQuery({
    queryKey: ["symbols", "prices", symbol, params],
    queryFn: ({ signal }) => symbolsApi.getSymbolPrices(symbol as string, params, signal),
    enabled: Boolean(symbol),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}
