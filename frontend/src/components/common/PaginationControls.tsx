import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";

interface PaginationControlsProps {
  total: number;
  limit: number;
  offset: number;
  onPageChange: (nextOffset: number) => void;
}

export function PaginationControls({ total, limit, offset, onPageChange }: PaginationControlsProps) {
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));
  const startRow = total === 0 ? 0 : offset + 1;
  const endRow = Math.min(offset + limit, total);

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 bg-surface-secondary/30 px-4 py-2.5 text-xs text-muted-foreground">
      <span className="tabular-nums">
        Showing <strong className="text-foreground">{startRow}</strong>–<strong className="text-foreground">{endRow}</strong> of{" "}
        <strong className="text-foreground">{total.toLocaleString()}</strong> rows
      </span>
      <div className="flex items-center gap-2">
        <span className="tabular-nums">
          Page {currentPage} of {totalPages}
        </span>
        <Button
          variant="outline"
          size="sm"
          disabled={offset === 0}
          onClick={() => onPageChange(Math.max(0, offset - limit))}
        >
          <ChevronLeft className="h-3.5 w-3.5" />
          Prev
        </Button>
        <Button
          variant="outline"
          size="sm"
          disabled={offset + limit >= total}
          onClick={() => onPageChange(offset + limit)}
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );
}
