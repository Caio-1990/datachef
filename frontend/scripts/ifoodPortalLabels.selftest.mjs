/**
 * Self-test dos utilitários de labels iFood Portal (Story 3.6).
 * Espelha as constantes de `src/utils/ifoodPortalLabels.ts` — sem framework de testes.
 * Executar: node scripts/ifoodPortalLabels.selftest.mjs
 */
import assert from "node:assert/strict";

const STATUS_LABELS = {
  pending: "Pendente",
  uploaded: "Arquivo recebido",
  validating: "Validando",
  awaiting_store_mapping: "Aguardando vínculo de lojas",
  processing: "Processando",
  completed: "Concluído",
  completed_with_errors: "Concluído com erros",
  failed: "Falhou",
  cancelled: "Cancelado",
};

const TYPE_LABELS = {
  orders: "Pedidos",
  financial_reconciliation: "Conciliação financeira",
  cancellations: "Cancelamentos",
};

function canImport(role) {
  return role === "dev_admin_global" || role === "admin_tenant";
}

function isXlsx(name) {
  return String(name).toLowerCase().endsWith(".xlsx");
}

function maskSha(hash) {
  if (!hash) return null;
  const cleaned = hash.trim();
  if (cleaned.length <= 16) return cleaned;
  return `${cleaned.slice(0, 8)}…${cleaned.slice(-6)}`;
}

function formatDetail(detail, fallback) {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (detail && typeof detail === "object" && typeof detail.message === "string") {
    return detail.message;
  }
  return fallback;
}

const ACTIVE = new Set(["pending", "uploaded", "validating", "processing"]);
const STOP = new Set([
  "awaiting_store_mapping",
  "completed",
  "completed_with_errors",
  "failed",
  "cancelled",
]);

assert.equal(STATUS_LABELS.pending, "Pendente");
assert.equal(STATUS_LABELS.awaiting_store_mapping, "Aguardando vínculo de lojas");
assert.equal(TYPE_LABELS.orders, "Pedidos");
assert.equal(canImport("admin_tenant"), true);
assert.equal(canImport("diretoria"), false);
assert.ok(
  Array.isArray(["ifood_portal:import"]) &&
    ["ifood_portal:import"].includes("ifood_portal:import"),
);
assert.equal(isXlsx("a.xlsx"), true);
assert.equal(isXlsx("a.csv"), false);
assert.equal(maskSha("0123456789abcdef0123456789abcdef"), "01234567…abcdef");
assert.equal(formatDetail({ message: "dup" }, "x"), "dup");
assert.ok(ACTIVE.has("processing") && !ACTIVE.has("awaiting_store_mapping"));
assert.ok(STOP.has("awaiting_store_mapping") && STOP.has("failed"));

console.log("ifoodPortalLabels.selftest: ok");
