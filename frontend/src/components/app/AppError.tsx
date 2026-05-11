import { Button } from "@/components/ui/button";

type AppErrorProps = {
  title?: string;
  message: string;
  onRetry?: () => void;
};

export function AppError({ title = "Algo deu errado", message, onRetry }: AppErrorProps) {
  return (
    <div className="min-h-screen w-full flex items-center justify-center bg-slate-50 p-6">
      <div className="w-full max-w-md rounded-2xl border border-red-100 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
        <p className="mt-2 text-sm text-slate-600">{message}</p>
        {onRetry ? (
          <Button onClick={onRetry} className="mt-4 bg-orange-500 hover:bg-orange-600">
            Tentar novamente
          </Button>
        ) : null}
      </div>
    </div>
  );
}
