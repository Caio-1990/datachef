# Story 5.2 — Checklist manual (Financeiro iFood)

1. [ ] `/ifood/financeiro` carrega com aviso de conciliação bancária
2. [ ] Estado vazio sem dados fake
3. [ ] Cards com entradas, líquido, custos, % custo
4. [ ] Filtro competência mensal + store (incluindo inativa marcada)
5. [ ] Gráfico composição
6. [ ] Evolução por competência
7. [ ] Barras de custos
8. [ ] Tabela paginada
9. [ ] Seção não classificados
10. [ ] Loading / erro / 403
11. [ ] Operacional sem rota financeira
12. [ ] Responsivo

## Fórmulas (referência)

- Resultado líquido = Σ amount (sinal original)
- Custos canal = Σ |amount| em {store_promotion, ifood_fee, transaction_fee, service_fee, logistics, advertising, retention, cancellation}
- % custo = custos_abs / entradas financeiras positivas (null se 0)
- Sem repasse bancário
