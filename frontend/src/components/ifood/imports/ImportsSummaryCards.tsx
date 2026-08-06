import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { translateIfoodPortalStatus } from "@/utils/ifoodPortalLabels";
import { AlertTriangle, CheckCircle2, Loader2, Link2, XCircle } from "lucide-react";

const SUMMARY_CARDS: {
  key: string;
  icon: typeof Loader2;
  accent: string;
}[] = [
  { key: "processing", icon: Loader2, accent: "text-blue-600" },
  { key: "awaiting_store_mapping", icon: Link2, accent: "text-orange-600" },
  { key: "completed", icon: CheckCircle2, accent: "text-emerald-600" },
  { key: "completed_with_errors", icon: AlertTriangle, accent: "text-amber-600" },
  { key: "failed", icon: XCircle, accent: "text-red-600" },
];

type ImportsSummaryCardsProps = {
  byStatus: Record<string, number> | undefined;
  isLoading: boolean;
  isError: boolean;
};

export function ImportsSummaryCards({ byStatus, isLoading, isError }: ImportsSummaryCardsProps) {
  if (isError) {
    return (
      <p className="text-sm text-slate-500" role="status">
        Não foi possível carregar o resumo de importações.
      </p>
    );
  }

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
      {SUMMARY_CARDS.map(({ key, icon: Icon, accent }) => {
        const count = byStatus?.[key];
        return (
          <Card key={key} className="border-none shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium text-slate-600">
                {translateIfoodPortalStatus(key)}
              </CardTitle>
              <Icon className={`h-4 w-4 ${accent}`} aria-hidden />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-8 w-12" />
              ) : (
                <p className="text-2xl font-bold text-slate-900">
                  {count == null ? "—" : count}
                </p>
              )}
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
