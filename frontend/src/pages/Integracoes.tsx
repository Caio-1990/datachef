import { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useApiService } from "@/services/api";
import type {
  ConnectorsResponse,
  IntegrationCredentialsPayload,
  IntegrationTestResponse,
  IntegrationsHealth,
} from "@/types/api";
import { formatDateTime, translateOrderStatus } from "@/utils/formatters";
import { showError, showSuccess } from "@/utils/toast";
import { CheckCircle2, XCircle } from "lucide-react";

type TestResultState = {
  success: boolean;
  message: string;
};

export default function IntegracoesPage() {
  const api = useApiService();
  const [health, setHealth] = useState<IntegrationsHealth | null>(null);
  const [connectors, setConnectors] = useState<ConnectorsResponse | null>(null);
  const [isConfigOpen, setIsConfigOpen] = useState(false);
  const [selectedConnectorSlug, setSelectedConnectorSlug] = useState<string>("");
  const [selectedConnectorName, setSelectedConnectorName] = useState<string>("");
  const [credentialLabel, setCredentialLabel] = useState("");
  const [credentialValue, setCredentialValue] = useState("");
  /** Campos compartilhados Accon / Goomer (Open Delivery OAuth2 + Merchant ID). */
  const [odClientId, setOdClientId] = useState("");
  const [odClientSecret, setOdClientSecret] = useState("");
  const [odMerchantId, setOdMerchantId] = useState("");
  const [isSavingCredentials, setIsSavingCredentials] = useState(false);
  const [isTestingBySlug, setIsTestingBySlug] = useState<Record<string, boolean>>({});
  const [isSaiposSyncing, setIsSaiposSyncing] = useState(false);
  const [credentialsSavedBySlug, setCredentialsSavedBySlug] = useState<Record<string, boolean>>({});
  const [testResultBySlug, setTestResultBySlug] = useState<Record<string, TestResultState>>({});

  const loadIntegrations = async () => {
    const [healthResponse, connectorsResponse] = await Promise.all([
      api.fetchIntegrationsHealth(),
      api.fetchConnectors(),
    ]);
    setHealth(healthResponse);
    setConnectors(connectorsResponse);
  };

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      try {
        await loadIntegrations();
      } catch (error) {
        if (mounted) {
          showError(error instanceof Error ? error.message : "Falha ao carregar integrações.");
        }
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api]);

  const cards = useMemo(
    () =>
      (connectors?.connectors ?? []).map((connector) => {
        const healthData = health?.integrations.find((item) => item.connector_slug === connector.slug);
        return {
          slug: connector.slug,
          name: ["ACCO", "ACCON", "Accon", "Acco"].includes(connector.name) ? "Accon" : connector.name,
          status: healthData?.status ?? connector.tenant_status,
          lastSync: healthData?.last_sync_at ?? connector.last_sync_at,
          ordersLast24h: healthData?.orders_last_24h ?? 0,
        };
      }),
    [connectors, health],
  );

  const openConfigModal = (slug: string, name: string) => {
    setSelectedConnectorSlug(slug);
    setSelectedConnectorName(["ACCO", "ACCON", "Accon", "Acco"].includes(name) ? "Accon" : name);
    setCredentialLabel("");
    setCredentialValue("");
    setOdClientId("");
    setOdClientSecret("");
    setOdMerchantId("");
    setIsConfigOpen(true);
  };

  const handleSaveCredentials = async () => {
    if (!selectedConnectorSlug) {
      showError("Conector inválido.");
      return;
    }
    const isOpenDeliveryConnector = selectedConnectorSlug === "acco" || selectedConnectorSlug === "goomer";
    const isFoodDelivery = selectedConnectorSlug === "food_delivery";
    const isSaipos = selectedConnectorSlug === "saipos";
    const isTokenOnlyConnector = isFoodDelivery || isSaipos;
    if (isOpenDeliveryConnector) {
      if (!odClientId.trim() || !odClientSecret.trim() || !odMerchantId.trim()) {
        showError("Preencha Client ID, Client Secret e Merchant ID.");
        return;
      }
    } else if (isTokenOnlyConnector && !credentialValue.trim()) {
      showError(isSaipos ? "Preencha o token JWT Saipos para salvar." : "Preencha o Foody Token para salvar.");
      return;
    } else if (!isTokenOnlyConnector && (!credentialValue.trim() || !credentialLabel.trim())) {
      showError("Preencha label e API Key para salvar.");
      return;
    }

    setIsSavingCredentials(true);
    try {
      const payload: IntegrationCredentialsPayload[] = isOpenDeliveryConnector
        ? selectedConnectorSlug === "acco"
          ? [
              {
                credential_type: "oauth2",
                value: odClientId.trim(),
                label: "Accon Client ID",
              },
              {
                credential_type: "oauth2",
                value: odClientSecret.trim(),
                label: "Accon Client Secret",
              },
              {
                credential_type: "api_key",
                value: odMerchantId.trim(),
                label: "Accon Merchant ID",
              },
            ]
          : [
              {
                credential_type: "oauth2",
                value: odClientId.trim(),
                label: "Goomer Client ID",
              },
              {
                credential_type: "oauth2",
                value: odClientSecret.trim(),
                label: "Goomer Client Secret",
              },
              {
                credential_type: "api_key",
                value: odMerchantId.trim(),
                label: "Goomer Merchant ID",
              },
            ]
        : [
            {
              credential_type: "api_key",
              value: credentialValue.trim(),
              label:
                selectedConnectorSlug === "food_delivery"
                  ? "Foody Token"
                  : selectedConnectorSlug === "saipos"
                    ? "Saipos JWT"
                    : credentialLabel.trim(),
            },
          ];

      await api.saveConnectorCredentials(selectedConnectorSlug, payload);
      setCredentialsSavedBySlug((current) => ({ ...current, [selectedConnectorSlug]: true }));
      showSuccess("Credenciais salvas com sucesso.");
      setIsConfigOpen(false);
      await loadIntegrations();
    } catch (error) {
      showError(error instanceof Error ? error.message : "Falha ao salvar credenciais.");
    } finally {
      setIsSavingCredentials(false);
    }
  };

  const handleTestConnection = async (slug: string) => {
    setIsTestingBySlug((current) => ({ ...current, [slug]: true }));
    try {
      const response: IntegrationTestResponse = await api.testConnector(slug);
      setTestResultBySlug((current) => ({
        ...current,
        [slug]: { success: response.success, message: response.message },
      }));
      if (response.success) {
        showSuccess("Conexão validada com sucesso.");
      } else {
        showError(response.message);
      }
      await loadIntegrations();
    } catch (error) {
      const message = error instanceof Error ? error.message : "Falha ao testar conexão.";
      setTestResultBySlug((current) => ({
        ...current,
        [slug]: { success: false, message },
      }));
      showError(message);
    } finally {
      setIsTestingBySlug((current) => ({ ...current, [slug]: false }));
    }
  };

  const handleSaiposSyncNow = async () => {
    setIsSaiposSyncing(true);
    try {
      const res = await api.syncSaiposNow();
      if (res.success) {
        showSuccess(res.message);
      } else {
        showError(res.message);
      }
      await loadIntegrations();
    } catch (error) {
      showError(error instanceof Error ? error.message : "Não foi possível sincronizar com a Saipos.");
    } finally {
      setIsSaiposSyncing(false);
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Integracoes</h1>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {cards.map((item) => (
          <Card key={item.slug} className="border-none shadow-sm">
            <CardHeader>
              <CardTitle>{item.name}</CardTitle>
              <CardDescription>Status: {translateOrderStatus(item.status)}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-slate-600">
              <p>Ultima sincronizacao: {formatDateTime(item.lastSync)}</p>
              <p>Pedidos ultimas 24h: {item.ordersLast24h}</p>
              {item.slug === "saipos" ? (
                <p className="text-xs text-slate-500">
                  Coleta automática diária (~05h30). Use &quot;Sincronizar agora&quot; para atualizar os canais iFood,
                  Goomer e Outros.
                </p>
              ) : null}
              <div className="pt-3 flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className="bg-white border-slate-200"
                  onClick={() => openConfigModal(item.slug, item.name)}
                >
                  Configurar
                </Button>
                {item.slug === "saipos" ? (
                  <Button
                    variant="secondary"
                    className="border-slate-200 bg-white"
                    onClick={() => void handleSaiposSyncNow()}
                    disabled={isSaiposSyncing}
                  >
                    {isSaiposSyncing ? "Sincronizando..." : "Sincronizar agora"}
                  </Button>
                ) : null}
                {credentialsSavedBySlug[item.slug] || item.status !== "pending" ? (
                  <Button
                    className="bg-orange-500 hover:bg-orange-600 text-white"
                    onClick={() => void handleTestConnection(item.slug)}
                    disabled={Boolean(isTestingBySlug[item.slug])}
                  >
                    {isTestingBySlug[item.slug] ? "Testando..." : "Testar conexão"}
                  </Button>
                ) : null}
              </div>
              {testResultBySlug[item.slug] ? (
                <div
                  className={`mt-2 flex items-start gap-2 rounded-md border p-2 ${
                    testResultBySlug[item.slug].success
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-rose-200 bg-rose-50 text-rose-700"
                  }`}
                >
                  {testResultBySlug[item.slug].success ? (
                    <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 mt-0.5 shrink-0" />
                  )}
                  <span className="text-xs">{testResultBySlug[item.slug].message}</span>
                </div>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>

      <Dialog open={isConfigOpen} onOpenChange={setIsConfigOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Configurar credenciais</DialogTitle>
            <DialogDescription>
              {selectedConnectorSlug === "acco"
                ? `${selectedConnectorName || "Accon"} — credenciais OAuth2 (Open Delivery).`
                : selectedConnectorSlug === "goomer"
                  ? `${selectedConnectorName || "Goomer"} — credenciais OAuth2 (Open Delivery).`
                  : selectedConnectorSlug === "food_delivery"
                    ? `${selectedConnectorName || "Food Delivery"} — informe apenas o token da Foody Delivery API.`
                    : selectedConnectorSlug === "saipos"
                      ? `${selectedConnectorName || "Saipos"} — informe o token JWT da API Saipos (data.saipos.io).`
                      : `${selectedConnectorName || "Conector"} — informe a API Key para integração.`}
            </DialogDescription>
          </DialogHeader>
          <form
            autoComplete="off"
            onSubmit={(event) => {
              event.preventDefault();
              void handleSaveCredentials();
            }}
          >
            <div className="space-y-4">
              {selectedConnectorSlug === "acco" || selectedConnectorSlug === "goomer" ? (
                <>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-slate-700" htmlFor="od-client-id">
                      Client ID
                    </label>
                    <Input
                      id="od-client-id"
                      type="text"
                      autoComplete="off"
                      value={odClientId}
                      onChange={(event) => setOdClientId(event.target.value)}
                      placeholder={
                        selectedConnectorSlug === "acco"
                          ? "Client ID fornecido pela Accon (Open Delivery)"
                          : "Client ID fornecido pela Goomer (Open Delivery)"
                      }
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-slate-700" htmlFor="od-client-secret">
                      Client Secret
                    </label>
                    <Input
                      id="od-client-secret"
                      type="password"
                      autoComplete="new-password"
                      value={odClientSecret}
                      onChange={(event) => setOdClientSecret(event.target.value)}
                      placeholder="Client Secret (OAuth2)"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-slate-700" htmlFor="od-merchant-id">
                      Merchant ID
                    </label>
                    <Input
                      id="od-merchant-id"
                      type="text"
                      autoComplete="off"
                      value={odMerchantId}
                      onChange={(event) => setOdMerchantId(event.target.value)}
                      placeholder="Merchant ID do estabelecimento"
                    />
                  </div>
                </>
              ) : selectedConnectorSlug === "food_delivery" || selectedConnectorSlug === "saipos" ? (
                <div className="space-y-2">
                  <label className="text-sm font-medium text-slate-700" htmlFor="credential-value">
                    {selectedConnectorSlug === "saipos" ? "Token JWT" : "Token de API"}
                  </label>
                  <Input
                    id="credential-value"
                    type="password"
                    autoComplete="new-password"
                    value={credentialValue}
                    onChange={(event) => setCredentialValue(event.target.value)}
                    placeholder={selectedConnectorSlug === "saipos" ? "Cole o JWT (pode incluir Bearer; quebras de linha sao removidas)" : "Foody Token"}
                  />
                </div>
              ) : (
                <>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-slate-700" htmlFor="credential-label">
                      Label da credencial
                    </label>
                    <Input
                      id="credential-label"
                      autoComplete="off"
                      value={credentialLabel}
                      onChange={(event) => setCredentialLabel(event.target.value)}
                      placeholder="Ex.: API Key Principal"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-slate-700" htmlFor="credential-value">
                      API Key
                    </label>
                    <Input
                      id="credential-value"
                      type="password"
                      autoComplete="new-password"
                      value={credentialValue}
                      onChange={(event) => setCredentialValue(event.target.value)}
                      placeholder="Digite sua chave de API"
                    />
                  </div>
                </>
              )}
            </div>
            <DialogFooter className="mt-4">
              <Button type="button" variant="outline" onClick={() => setIsConfigOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" className="bg-orange-500 hover:bg-orange-600 text-white" disabled={isSavingCredentials}>
                {isSavingCredentials ? "Salvando..." : "Salvar"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
