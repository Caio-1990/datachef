import { IFOOD_TABS } from "@/components/ifood/ifoodTabs";

type IfoodModuleHeaderProps = {
  title: string;
  description: string;
};

export function IfoodModuleHeader({ title, description }: IfoodModuleHeaderProps) {
  return (
    <div className="space-y-1">
      <p className="text-xs font-medium uppercase tracking-wide text-orange-600">iFood Portal</p>
      <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
      <p className="text-sm text-slate-500">{description}</p>
    </div>
  );
}

export function IfoodModuleIntro() {
  return (
    <p className="text-sm text-slate-500">
      Módulo analítico complementar ao canal iFood. Pedidos canônicos continuam via Saipos; aqui entram
      apenas dados de planilhas do Portal quando disponíveis.
    </p>
  );
}

export { IFOOD_TABS };
