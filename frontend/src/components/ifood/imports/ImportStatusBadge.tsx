import { Badge } from "@/components/ui/badge";
import { translateIfoodPortalStatus } from "@/utils/ifoodPortalLabels";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Link2,
  Loader2,
  Ban,
  XCircle,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

const STATUS_META: Record<
  string,
  { icon: LucideIcon; className: string }
> = {
  pending: {
    icon: Clock,
    className: "border-slate-300 bg-slate-50 text-slate-700",
  },
  uploaded: {
    icon: CheckCircle2,
    className: "border-sky-300 bg-sky-50 text-sky-800",
  },
  validating: {
    icon: Loader2,
    className: "border-amber-300 bg-amber-50 text-amber-900",
  },
  awaiting_store_mapping: {
    icon: Link2,
    className: "border-orange-300 bg-orange-50 text-orange-900",
  },
  processing: {
    icon: Loader2,
    className: "border-blue-300 bg-blue-50 text-blue-900",
  },
  completed: {
    icon: CheckCircle2,
    className: "border-emerald-300 bg-emerald-50 text-emerald-900",
  },
  completed_with_errors: {
    icon: AlertCircle,
    className: "border-amber-400 bg-amber-50 text-amber-950",
  },
  failed: {
    icon: XCircle,
    className: "border-red-300 bg-red-50 text-red-900",
  },
  cancelled: {
    icon: Ban,
    className: "border-slate-400 bg-slate-100 text-slate-700",
  },
};

type ImportStatusBadgeProps = {
  status: string;
};

export function ImportStatusBadge({ status }: ImportStatusBadgeProps) {
  const meta = STATUS_META[status] ?? {
    icon: AlertCircle,
    className: "border-slate-300 bg-slate-50 text-slate-700",
  };
  const Icon = meta.icon;
  const spin = status === "validating" || status === "processing";
  const label = translateIfoodPortalStatus(status);

  return (
    <Badge
      variant="outline"
      className={`gap-1.5 font-medium ${meta.className}`}
      title={label}
    >
      <Icon className={`h-3.5 w-3.5 shrink-0 ${spin ? "animate-spin" : ""}`} aria-hidden />
      <span>{label}</span>
    </Badge>
  );
}
