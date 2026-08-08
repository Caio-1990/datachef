# 🔒 Segurança - DataChef

Este documento descreve as medidas de segurança implementadas no projeto DataChef, políticas de reporte de vulnerabilidades e roadmap de melhorias.

---

## 📊 Status Atual de Segurança

### ✅ Proteções Implementadas (Produção)

#### 1. Security Headers HTTP
**Implementação:** `backend/app/middleware/security.py`  
**Deploy:** Maio 2026  
**Proteção contra:**
- XSS (Cross-Site Scripting)
- Clickjacking
- MIME sniffing
- Man-in-the-Middle (HTTPS obrigatório)

**Headers ativos:**
```http
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

---

#### 2. Cookie de Autenticação Seguro
**Implementação:** `backend/app/api/routes/auth.py`  
**Deploy:** Maio 2026  
**Proteção contra:**
- XSS (cookie não acessível via JavaScript)
- CSRF (Cross-Site Request Forgery)
- Man-in-the-Middle (apenas HTTPS)

**Configuração:**
```python
httponly=True      # Não acessível via JS
secure=True        # Apenas HTTPS
samesite="strict"  # Proteção CSRF
path="/api/auth/refresh"  # Escopo restrito
```

---

#### 3. Proteção contra Brute Force
**Implementação:** `backend/app/services/login_lockout_service.py`  
**Deploy:** Maio 2026  
**Proteção contra:**
- Ataques de força bruta em login
- Enumeração de usuários

**Política de Lockout:**
- **5 tentativas falhas:** Bloqueio de 5 minutos
- **10 tentativas falhas:** Bloqueio de 30 minutos
- **Auto-reset:** Após expiração do bloqueio
- **Limpeza:** Login bem-sucedido zera contador

**Rate Limiting adicional (SlowAPI):**
- 10 tentativas/minuto por IP no endpoint `/api/auth/login`
- 200 requisições/minuto global

**⚠️ Limitação atual:**
O estado do lockout fica na memória do processo. Em ambiente multi-réplica (Docker Swarm com >1 réplica), considerar migração para Redis compartilhado.

---

#### 4. Scan Automático de Dependências
**Implementação:** `.github/workflows/security-scan.yml`  
**Deploy:** Maio 2026  
**Frequência:**
- A cada push/PR em `main`, `master`, `develop`
- Toda segunda-feira às 9h UTC (agendado)
- Manualmente via GitHub Actions

**Ferramentas:**
- **Python:** `pip-audit` (verifica CVEs em `requirements.txt`)
- **Node.js:** `npm audit` (verifica vulnerabilidades em `package.json`)

**Política:**
- ❌ **Bloqueia CI** se houver vulnerabilidades HIGH ou CRITICAL
- ⚠️ **Avisa** sobre vulnerabilidades MODERATE ou LOW
- 📊 **Gera relatórios** em JSON (disponíveis por 30 dias)

---

## 🏗️ Arquitetura de Segurança Multi-Tenant

### Isolamento de Dados
- ✅ `tenant_id` obrigatório em todas as queries
- ✅ JWT contém `tenant_id` validado server-side
- ✅ FK + unique constraint `(tenant_id, email)` em usuários
- ✅ Filtros automáticos em repositórios (`user.tenant_id`)

### Autorização (RBAC)

**Perfis implementados (código):**
- `dev_admin_global` — acesso total (integrações, tenants, todas as rotas do painel)
- `admin_tenant` — gestão de usuários do tenant; sem integrações
- `diretoria` / `gerencia` — dashboard, pedidos, logística, todas as análises; sem configurações/integrações
- `operacional` — apenas pedidos e performance (análises)

**Navegação (UI):** matriz fixa por `role_id` em `permission_service.py`; exposta em `GET /api/permissions/me`. Documento: `_bmad-output/planning-artifacts/access-control-matrix.md`.

**API (endpoints):** `require_permission()` — granular (`USER_MANAGE`, `SYSTEM_ADMIN`, `TENANT_CREATE`, etc.).

**Senhas (maio/2026):**
- Política forte validada em `password_policy.py` (8+, maiúscula, minúscula, número, especial)
- `must_change_password` força troca em `/trocar-senha` antes do painel
- `POST /api/auth/change-password` para conclusão da troca

**Validação:**
- ✅ `require_permission()` — endpoints de negócio e administração
- ✅ `require_roles()` - Por perfil
- ✅ Integrações restritas a `dev_admin_global`

---

## 🔐 Autenticação

### Fluxo
1. **Login:** POST `/api/auth/login` → retorna `access_token` + `refresh_token` (cookie)
2. **Refresh:** POST `/api/auth/refresh` → novo `access_token`
3. **Logout:** POST `/api/auth/logout` → revoga `refresh_token`

### Tokens
- **Access Token:** JWT HS256, TTL 15 minutos
- **Refresh Token:** JWT HS256, TTL 7 dias, armazenado em cookie HttpOnly

### Senhas
- **Hash:** bcrypt (custo 12)
- **Política atual:** Mínimo 8 caracteres
- **Roadmap:** Adicionar complexidade (maiúsculas, números, símbolos)

---

## 📋 Auditoria

### Eventos Registrados
**Implementação:** `backend/app/services/audit_service.py`

- ✅ Login (sucesso/falha)
- ✅ Logout
- ✅ Refresh token
- ✅ Criação/edição de tenant
- ✅ Criação/edição de usuário

**Dados capturados:**
- `tenant_id`, `user_id`, `action`, `resource`, `resource_id`
- `ip_address`, `user_agent`
- `result` (success/failure)
- `detail` (JSON com contexto adicional)
- `correlation_id` (rastreamento de requisições)

**⚠️ Retenção:** Não definida formalmente (próximo passo: 90 dias)

---

## 🚨 Reportando Vulnerabilidades

Se você descobrir uma vulnerabilidade de segurança, **NÃO abra uma issue pública**.

**Contato:**
- Email: [SEU_EMAIL_AQUI]
- Prazo de resposta: 48 horas úteis
- Prazo de correção: 7-14 dias (dependendo da criticidade)

**Classificação de Severidade:**
- **CRITICAL:** Exploração remota, acesso não autorizado total
- **HIGH:** Escalação de privilégios, vazamento de dados sensíveis
- **MEDIUM:** Bypass de controles, exposição de informações
- **LOW:** Melhorias recomendadas, hardening

---

## 🗺️ Roadmap de Segurança

### ✅ Concluído (Q2 2026)
- [x] Security headers HTTP
- [x] Cookie seguro (HttpOnly, Secure, SameSite)
- [x] Lockout de login (brute force)
- [x] Scan automático de dependências (CI/CD)

### 🎯 Curto Prazo (Q2-Q3 2026)
- [ ] Testes automatizados de RBAC (403 por role)
- [ ] Política de retenção de logs (90 dias)
- [ ] Rotação periódica de JWT secret
- [ ] MFA/2FA para `dev_admin_global`
- [ ] Política de senha complexa
- [ ] Redis compartilhado para lockout (multi-réplica)

### 📅 Médio Prazo (Q3-Q4 2026)
- [ ] Rate limiting por tenant
- [ ] SIEM básico (centralização de logs)
- [ ] Criptografia de dados sensíveis em repouso
- [ ] Backup testado e documentado (DR)
- [ ] Impersonação segura (global age em nome do tenant)

### 🚀 Longo Prazo (2027)
- [ ] WAF (Web Application Firewall)
- [ ] Pentest profissional
- [ ] SOC2-lite compliance
- [ ] Bug bounty program

---

## 🛡️ Boas Práticas para Desenvolvedores

### Ao desenvolver novos endpoints:
1. ✅ **Sempre** validar `tenant_id` do JWT contra recursos acessados
2. ✅ Usar `require_permission()` ou `require_roles()` para autorização
3. ✅ Validar payloads com Pydantic schemas
4. ✅ **Nunca** logar senhas, tokens ou PII em logs
5. ✅ Usar ORM (SQLAlchemy) para prevenir SQL Injection
6. ✅ Sanitizar inputs de usuário (especialmente se usar raw SQL)

### Ao adicionar dependências:
1. ✅ Rodar `pip-audit` (Python) ou `npm audit` (Node) localmente
2. ✅ Verificar se há CVEs conhecidas
3. ✅ Preferir bibliotecas mantidas ativamente
4. ✅ Fixar versões no `requirements.txt` / `package.json`

### Ao fazer deploy:
1. ✅ Nunca commitar secrets (usar `.env` + `.gitignore`)
2. ✅ Rotacionar secrets se expostos acidentalmente
3. ✅ Revisar logs após deploy (erros 500, stack traces)
4. ✅ Testar em ambiente de staging antes de produção

---

## 📚 Recursos e Referências

- [Dependency / supply-chain policy](./docs/security/dependency-policy.md)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [FastAPI Security Best Practices](https://fastapi.tiangolo.com/tutorial/security/)
- [CWE Top 25 Most Dangerous Weaknesses](https://cwe.mitre.org/top25/)

---

## 📝 Histórico de Atualizações

| Data | Versão | Mudanças |
|------|--------|----------|
| 2026-05-17 | 1.0 | Versão inicial - Quick wins implementados |
| 2026-08-08 | 1.1 | P1 supply-chain: Actions SHA, tags imutáveis, gitleaks, Cursor rules, npm lock único |

---

**Última atualização:** 8 de agosto de 2026  
**Responsável:** Caio (Dev Lead)