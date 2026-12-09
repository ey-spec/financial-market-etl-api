import { AlertTriangle, CheckCircle2, Clock, HelpCircle, PlayCircle, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";

interface StatusBadgeProps {
  status: string | null | undefined;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const normalized = (status ?? "unavailable").toLowerCase();

  switch (normalized) {
    case "pass":
    case "success":
    case "connected":
    case "ready":
    case "active":
    case "ok":
      return (
        <Badge variant="success" className={className}>
          <CheckCircle2 className="h-3 w-3" />
          <span className="capitalize">{normalized}</span>
        </Badge>
      );
    case "warn":
    case "warning":
    case "no_new_data":
    case "deferred":
    case "preliminary":
      return (
        <Badge variant="warn" className={className}>
          <AlertTriangle className="h-3 w-3" />
          <span className="capitalize">{normalized.replaceAll("_", " ")}</span>
        </Badge>
      );
    case "fail":
    case "failed":
    case "quarantined":
    case "unavailable":
    case "disconnected":
      return (
        <Badge variant="danger" className={className}>
          <XCircle className="h-3 w-3" />
          <span className="capitalize">{normalized.replaceAll("_", " ")}</span>
        </Badge>
      );
    case "running":
      return (
        <Badge variant="info" className={className}>
          <PlayCircle className="h-3 w-3 animate-pulse" />
          <span>Running</span>
        </Badge>
      );
    case "queued":
    case "pending":
      return (
        <Badge variant="info" className={className}>
          <Clock className="h-3 w-3" />
          <span className="capitalize">{normalized}</span>
        </Badge>
      );
    case "skipped":
      return (
        <Badge variant="muted" className={className}>
          <HelpCircle className="h-3 w-3" />
          <span>Skipped</span>
        </Badge>
      );
    default:
      return (
        <Badge variant="default" className={className}>
          <span className="capitalize">{normalized.replaceAll("_", " ")}</span>
        </Badge>
      );
  }
}
