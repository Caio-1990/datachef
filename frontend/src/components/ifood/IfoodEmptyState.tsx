import { Card, CardContent } from "@/components/ui/card";
import { FileSpreadsheet } from "lucide-react";

type IfoodEmptyStateProps = {
  title?: string;
  message?: string;
};

export function IfoodEmptyState({
  title = "Sem dados do Portal ainda",
  message = "Os indicadores desta área serão preenchidos após importações de planilhas do iFood Partner Portal. Nenhuma métrica simulada é exibida.",
}: IfoodEmptyStateProps) {
  return (
    <Card className="border-none shadow-sm">
      <CardContent className="flex flex-col items-center justify-center gap-3 py-16 text-center">
        <div className="rounded-full bg-slate-100 p-3 text-slate-500">
          <FileSpreadsheet className="h-6 w-6" />
        </div>
        <h2 className="text-base font-semibold text-slate-800">{title}</h2>
        <p className="max-w-md text-sm text-slate-500">{message}</p>
      </CardContent>
    </Card>
  );
}
