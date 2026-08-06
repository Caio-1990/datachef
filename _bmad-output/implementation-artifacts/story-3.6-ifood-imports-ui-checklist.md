# Story 3.6 — Checklist manual (UI importações iFood)

Frontend sem Vitest/Jest/Playwright. Validar manualmente após login:

1. [ ] Página `/ifood/importacoes` renderiza título **Importações iFood**
2. [ ] Estado vazio sem dados fake
3. [ ] Listagem após upload real
4. [ ] Status em português (badge + texto)
5. [ ] Diretoria/Gerência: leitura OK, sem botão Nova importação
6. [ ] Admin/Dev: botão Nova importação visível
7. [ ] Leitor: upload oculto; API 403 se forçada
8. [ ] Seleção de tipo (Pedidos / Conciliação / Cancelamentos)
9. [ ] Validação: arquivo obrigatório, `.xlsx`, tamanho máx. 50 MB
10. [ ] Envio `multipart/form-data`
11. [ ] Sucesso abre detalhe e inicia polling se status ativo
12. [ ] Erro 409 duplicidade (mensagem amigável)
13. [ ] Erro 413 arquivo grande
14. [ ] Polling em `processing` (~4s)
15. [ ] Polling para em terminal
16. [ ] `awaiting_store_mapping` para polling e mostra lojas
17. [ ] Lojas detectadas listadas
18. [ ] Map para store ativa
19. [ ] Unmap remove só vínculo da importação
20. [ ] Vínculo inativo + confirmação de reativação
21. [ ] Continuar habilitado só sem pendências → 202
22. [ ] Start em `uploaded` sem job
23. [ ] Detalhes sem storage path / stack / PII
24. [ ] Erros com severidade/código/linha/campo/mensagem
25. [ ] Loading lista/detalhe/botões
26. [ ] 403/404/422 tratados
27. [ ] Nenhum dado fake na tela
28. [ ] Sem dashboards/KPIs nesta story

Selftest labels: `node frontend/scripts/ifoodPortalLabels.selftest.mjs`
