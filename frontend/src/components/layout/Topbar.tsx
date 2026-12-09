import { useEffect, useRef, useState } from "react";
import { useIsFetching, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Clock, Menu, RefreshCw, Search } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { ThemeSelector } from "@/components/layout/ThemeSelector";
import { useSymbols } from "@/hooks/useSymbols";
import { useReadyStatus } from "@/hooks/useSystemHealth";
import { formatRelativeAge } from "@/utils/date";

interface TopbarProps {
  onMenuOpen: () => void;
}

export function Topbar({ onMenuOpen }: TopbarProps) {
  const queryClient = useQueryClient();
  const isFetching = useIsFetching();
  const readyQuery = useReadyStatus();
  const navigate = useNavigate();

  const [searchTerm, setSearchTerm] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);

  const symbolsQuery = useSymbols({
    search: searchTerm.trim() || undefined,
    limit: 6,
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        inputRef.current?.focus();
      }
      if (event.key === "Escape") {
        setSearchFocused(false);
        inputRef.current?.blur();
      }
    };
    const onClickOutside = (event: MouseEvent) => {
      if (searchBoxRef.current && !searchBoxRef.current.contains(event.target as Node)) {
        setSearchFocused(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onClickOutside);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onClickOutside);
    };
  }, []);

  const isConnected = readyQuery.isSuccess && readyQuery.data?.database === "connected";
  const isLoadingReady = readyQuery.isLoading;

  const handleManualRefresh = () => {
    void queryClient.invalidateQueries();
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = searchTerm.trim();
    if (!cleaned) return;
    const matches = symbolsQuery.data?.items ?? [];
    const exact = matches.find((m) => m.symbol.toUpperCase() === cleaned.toUpperCase());
    setSearchFocused(false);
    if (exact) {
      navigate(`/symbols/${encodeURIComponent(exact.symbol)}`);
    } else if (matches.length === 1) {
      navigate(`/symbols/${encodeURIComponent(matches[0].symbol)}`);
    } else {
      navigate("/explorer");
    }
  };

  const matchingSymbols = symbolsQuery.data?.items ?? [];
  const showSuggestions = searchFocused && searchTerm.trim().length > 0 && matchingSymbols.length > 0;

  return (
    <header
      className="sticky top-0 z-20 flex min-h-14 flex-wrap items-center justify-between gap-3 border-b border-border/60 px-4 py-2 backdrop-blur-md sm:px-6"
      style={{ backgroundColor: "var(--header-background)" }}
    >
      {/* Left: Mobile Menu + Global Symbol Search */}
      <div className="flex flex-1 items-center gap-3">
        <button
          type="button"
          onClick={onMenuOpen}
          className="rounded-lg border border-border bg-surface p-2 text-foreground hover:bg-accent lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" />
        </button>

        <div ref={searchBoxRef} className="relative w-full max-w-[360px]">
          <form onSubmit={handleSearchSubmit} className="relative flex items-center">
            <Search className="pointer-events-none absolute left-3 h-4 w-4 text-[var(--text-muted)]" />
            <input
              ref={inputRef}
              type="search"
              value={searchTerm}
              onFocus={() => setSearchFocused(true)}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setSearchFocused(true);
              }}
              placeholder="Search for symbols (e.g. AAPL, MSFT)..."
              aria-label="Search symbols"
              className="h-9 w-full rounded-lg border border-border/80 bg-[#0C1830]/75 pl-9 pr-16 text-xs text-white placeholder:text-[var(--text-muted)] focus:border-primary/70 focus:outline-none focus:ring-1 focus:ring-primary/50"
            />
            <kbd className="pointer-events-none absolute right-2.5 hidden rounded border border-border/90 bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-secondary)] sm:inline-block">
              Ctrl + K
            </kbd>
          </form>

          {showSuggestions && (
            <div className="absolute left-0 right-0 z-40 mt-1.5 overflow-hidden rounded-xl border border-border bg-popover p-1 shadow-2xl shadow-black/60">
              {matchingSymbols.map((item) => (
                <button
                  key={item.symbol}
                  type="button"
                  onClick={() => {
                    setSearchFocused(false);
                    setSearchTerm("");
                    navigate(`/symbols/${encodeURIComponent(item.symbol)}`);
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition-colors hover:bg-accent/70"
                >
                  <div>
                    <span className="font-mono font-semibold text-primary">{item.symbol}</span>
                    {item.name && <span className="ml-2 text-muted-foreground">{item.name}</span>}
                  </div>
                  <span className="font-mono text-[10px] text-muted-foreground">{item.exchange}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right: ETL Freshness, Connected Pill, Refresh, Theme Selector, Avatar */}
      <div className="flex flex-wrap items-center gap-2.5 text-xs">
        <div className="hidden items-center gap-4 pr-1 text-[11px] text-[var(--text-secondary)] xl:flex">
          <div className="flex items-center gap-1.5">
            <span
              className={`h-2 w-2 rounded-full ${isConnected ? "bg-[#22D06B]" : "bg-[#FF3B4E]"}`}
              aria-hidden="true"
            />
            <span>
              Last ETL run:{" "}
              <strong className="font-medium text-foreground">
                {readyQuery.data?.as_of ? formatRelativeAge(readyQuery.data.as_of) : "—"}
              </strong>
            </span>
          </div>

          <span className="h-3.5 w-px bg-border/80" aria-hidden="true" />

          <span>
            Last UI refresh:{" "}
            <strong className="font-medium text-foreground">
              {readyQuery.dataUpdatedAt ? formatRelativeAge(readyQuery.dataUpdatedAt) : "—"}
            </strong>
          </span>
        </div>

        {/* Semantic Connected Pill */}
        {isLoadingReady ? (
          <span className="inline-flex h-7 items-center gap-1.5 rounded-full border border-sky-500/40 bg-sky-500/15 px-3 text-[11px] font-medium text-sky-300">
            <Clock className="h-3.5 w-3.5 animate-pulse" />
            <span>Connecting</span>
          </span>
        ) : isConnected ? (
          <span className="inline-flex h-7 items-center gap-1.5 rounded-full border border-[#1B7A58] bg-[#0B3B2E] px-3 text-[11px] font-semibold text-[#2EE6A8]">
            <CheckCircle2 className="h-3.5 w-3.5 text-[#2EE6A8]" />
            <span>Connected</span>
          </span>
        ) : (
          <span className="inline-flex h-7 items-center gap-1.5 rounded-full border border-[#C42B3F] bg-[#3A0E18] px-3 text-[11px] font-semibold text-[#FF3B4E]">
            <AlertCircle className="h-3.5 w-3.5 text-[#FF3B4E]" />
            <span>Unavailable</span>
          </span>
        )}

        {/* Square Refresh Button */}
        <button
          type="button"
          onClick={handleManualRefresh}
          disabled={isFetching > 0}
          aria-label="Refresh dashboard data"
          title="Refresh dashboard data"
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-surface text-foreground transition-colors hover:border-primary/60 hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${isFetching > 0 ? "animate-spin text-primary" : ""}`} />
        </button>

        {/* Theme Selector */}
        <ThemeSelector />

        {/* User Avatar */}
        <div
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-border bg-surface-secondary text-xs font-semibold text-white"
          title="MarketOps Analyst"
          aria-label="Analyst profile"
        >
          A
        </div>
      </div>
    </header>
  );
}
