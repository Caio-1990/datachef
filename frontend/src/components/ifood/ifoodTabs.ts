/** Definição das abas do módulo iFood Portal (Épico 2). */

export type IfoodTabId =
  | "visao-geral"
  | "financeiro"
  | "operacao"
  | "cancelamentos"
  | "entregas"
  | "promocoes"
  | "importacoes";

export type IfoodTabDefinition = {
  id: IfoodTabId;
  label: string;
  path: string;
  title: string;
  description: string;
};

export const IFOOD_TABS: IfoodTabDefinition[] = [
  {
    id: "visao-geral",
    label: "Visão Geral",
    path: "/ifood/visao-geral",
    title: "Visão Geral iFood",
    description:
      "Visão executiva consolidada: operação, financeiro e cancelamentos no filtro mensal.",
  },
  {
    id: "financeiro",
    label: "Financeiro",
    path: "/ifood/financeiro",
    title: "Financeiro",
    description: "Conciliação e lançamentos financeiros do Portal iFood.",
  },
  {
    id: "operacao",
    label: "Operação",
    path: "/ifood/operacao",
    title: "Operação",
    description: "Pedidos e operação básica do Portal iFood.",
  },
  {
    id: "cancelamentos",
    label: "Cancelamentos",
    path: "/ifood/cancelamentos",
    title: "Cancelamentos",
    description: "Cancelamentos importados do Portal (distinto da visão global de cancelamentos).",
  },
  {
    id: "entregas",
    label: "Entregas",
    path: "/ifood/entregas",
    title: "Entregas iFood",
    description:
      "Tempos, distâncias, atrasos e taxas de entrega do relatório de pedidos importado.",
  },
  {
    id: "promocoes",
    label: "Promoções",
    path: "/ifood/promocoes",
    title: "Promoções",
    description: "Impacto de promoções e incentivos do canal iFood.",
  },
  {
    id: "importacoes",
    label: "Importações",
    path: "/ifood/importacoes",
    title: "Importações iFood",
    description: "Envie planilhas do Portal, acompanhe o processamento e resolva vínculos de lojas.",
  },
];

export function getIfoodTabByPath(pathname: string): IfoodTabDefinition | undefined {
  return IFOOD_TABS.find((tab) => tab.path === pathname);
}
