"""Registry centralizado de layouts versionados iFood Portal (Story 3.3).

Nomes de colunas e aliases ficam aqui — não espalhar no service/detector.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.models.ifood_portal_enums import IfoodPortalImportType


@dataclass(frozen=True)
class ColumnDef:
    """Definição de uma coluna lógica."""

    key: str
    canonical_names: tuple[str, ...]
    aliases: tuple[str, ...] = ()
    required: bool = False
    conceptual_type: str = "string"
    role: str | None = None  # store_id | store_name | period | optional


@dataclass(frozen=True)
class LayoutDefinition:
    import_type: IfoodPortalImportType
    version: str
    preferred_sheet_names: tuple[str, ...]
    columns: tuple[ColumnDef, ...]
    identification_notes: str = ""

    @property
    def required_columns(self) -> tuple[ColumnDef, ...]:
        return tuple(c for c in self.columns if c.required)

    @property
    def optional_columns(self) -> tuple[ColumnDef, ...]:
        return tuple(c for c in self.columns if not c.required)

    def normalized_aliases_for(self, column: ColumnDef) -> frozenset[str]:
        names = (*column.canonical_names, *column.aliases)
        return frozenset(normalize_header(n) for n in names if n)

    def all_normalized_required(self) -> dict[str, ColumnDef]:
        """Mapa normalized_alias → ColumnDef (apenas obrigatórias)."""
        mapping: dict[str, ColumnDef] = {}
        for col in self.required_columns:
            for alias in self.normalized_aliases_for(col):
                mapping[alias] = col
        return mapping

    def column_by_role(self, role: str) -> ColumnDef | None:
        for col in self.columns:
            if col.role == role:
                return col
        return None


def _orders_v1() -> LayoutDefinition:
    return LayoutDefinition(
        import_type=IfoodPortalImportType.ORDERS,
        version="orders_v1",
        preferred_sheet_names=("Página 1", "Pagina 1", "Sheet1"),
        identification_notes=(
            "Identificacao por conjunto minimo de colunas "
            "(UUID/short, loja, data/hora, status, valores principais). "
            "Campos logisticos/canal/pagamento sao opcionais no layout minimo. "
            "total_rows exclui o cabecalho."
        ),
        columns=(
            ColumnDef(
                key="ifood_order_uuid",
                canonical_names=("ID COMPLETO DO PEDIDO",),
                required=True,
                conceptual_type="uuid",
            ),
            ColumnDef(
                key="ifood_order_short_id",
                canonical_names=("ID CURTO DO PEDIDO",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="external_store_id",
                canonical_names=("ID DA LOJA",),
                required=True,
                conceptual_type="string",
                role="store_id",
            ),
            ColumnDef(
                key="store_name_raw",
                canonical_names=("NOME DA LOJA",),
                required=False,
                conceptual_type="string",
                role="store_name",
            ),
            ColumnDef(
                key="ordered_at",
                canonical_names=("DATA E HORA DO PEDIDO",),
                required=True,
                conceptual_type="datetime",
                role="period",
            ),
            ColumnDef(
                key="status_final",
                canonical_names=("STATUS FINAL DO PEDIDO",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="items_value",
                canonical_names=("VALOR DOS ITENS (R$)",),
                aliases=("VALOR DOS ITENS",),
                required=True,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="total_paid_by_customer",
                canonical_names=("TOTAL PAGO PELO CLIENTE (R$)",),
                aliases=("TOTAL PAGO PELO CLIENTE",),
                required=True,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="payment_method",
                canonical_names=("FORMA DE PAGAMENTO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="delivery_type",
                canonical_names=("TIPO DE ENTREGA",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="logistics_product",
                canonical_names=("PRODUTO LOGISTICO",),
                aliases=("PRODUTO LOGÍSTICO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="sales_channel",
                canonical_names=("CANAL DE VENDA",),
                required=False,
                conceptual_type="string",
            ),
            # Opcionais úteis (não exigidos no layout mínimo)
            ColumnDef(
                key="net_value",
                canonical_names=("VALOR LIQUIDO (R$)",),
                aliases=("VALOR LÍQUIDO (R$)", "VALOR LIQUIDO"),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="delivery_fee_customer",
                canonical_names=("TAXA DE ENTREGA PAGA PELO CLIENTE (R$)",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="fees_and_commissions",
                canonical_names=("TAXAS E COMISSÕES (R$)", "TAXAS E COMISSOES (R$)"),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="cancellation_reason",
                canonical_names=("MOTIVO DO CANCELAMENTO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="service_fee",
                canonical_names=("TAXA DE SERVIÇO (R$)", "TAXA DE SERVICO (R$)"),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="promo_incentive_ifood",
                canonical_names=("INCENTIVO PROMOCIONAL DO IFOOD (R$)",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="promo_incentive_store",
                canonical_names=("INCENTIVO PROMOCIONAL DA LOJA (R$)",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="promo_incentive_network",
                canonical_names=("INCENTIVO PROMOCIONAL DA REDE (R$)",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="cancelled_items_value",
                canonical_names=("VALOR DOS ITENS CANCELADOS",),
                aliases=("VALOR DOS ITENS CANCELADOS (R$)",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="shift",
                canonical_names=("TURNO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="is_scheduled",
                canonical_names=("PEDIDO AGENDADO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="cancellation_type",
                canonical_names=("TIPO DE CANCELAMENTO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="cancellation_origin",
                canonical_names=("ORIGEM DO CANCELAMENTO",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="prep_time_min",
                canonical_names=("TEMPO DE PREPARO DO PEDIDO (MIN)",),
                required=False,
                conceptual_type="duration_min",
            ),
            ColumnDef(
                key="promised_delivery_min",
                canonical_names=("TEMPO PROMETIDO DE ENTREGA (MIN)",),
                required=False,
                conceptual_type="duration_min",
            ),
            ColumnDef(
                key="actual_delivery_min",
                canonical_names=("TEMPO DA ENTREGA REALIZADA (MIN)",),
                required=False,
                conceptual_type="duration_min",
            ),
            ColumnDef(
                key="delivery_delay_min",
                canonical_names=("TEMPO DE ATRASO DA ENTREGA (MIN)",),
                aliases=("TEMPO DE ATRASO (MIN)",),
                required=False,
                conceptual_type="duration_min",
            ),
            ColumnDef(
                key="distance_km",
                canonical_names=("DISTÂNCIA PERCORRIDA ATÉ O CLIENTE (KM)",),
                aliases=(
                    "DISTANCIA PERCORRIDA ATE O CLIENTE (KM)",
                    "DISTÂNCIA PERCORRIDA ATE O CLIENTE (KM)",
                ),
                required=False,
                conceptual_type="decimal",
            ),
            # PII / sensível — presentes no dicionário mas NÃO mapeados no parser MVP.
            # customer_requested_new_eta, customer_response_new_eta,
            # customer_reported_issue, store_post_delivery_offer,
            # customer_post_delivery_response
        ),
    )


def _financial_v1() -> LayoutDefinition:
    return LayoutDefinition(
        import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION,
        version="financial_reconciliation_v1",
        preferred_sheet_names=("Relatório de Conciliação", "Relatorio de Conciliacao"),
        identification_notes=(
            "Mapeamento de loja usa loja_id_curto "
            "(mesmo formato tipico de ID DA LOJA em pedidos). "
            "loja_id (UUID) e opcional no layout minimo — preservado quando presente. "
            "Competencia YYYY-MM preenche period_start/end do mes; "
            "valores financeiros nao sao interpretados nesta story. "
            "total_rows exclui o cabecalho."
        ),
        columns=(
            ColumnDef(
                key="competence",
                canonical_names=("competencia",),
                aliases=("competência",),
                required=True,
                conceptual_type="period",
                role="period",
            ),
            ColumnDef(
                key="generating_fact",
                canonical_names=("fato_gerador",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="entry_type",
                canonical_names=("tipo_lancamento",),
                aliases=("tipo_lançamento",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="entry_description",
                canonical_names=("descricao_lancamento",),
                aliases=("descrição_lançamento", "descricao_lançamento"),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="amount",
                canonical_names=("valor",),
                required=True,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="external_store_id_uuid",
                canonical_names=("loja_id",),
                required=False,
                conceptual_type="uuid",
            ),
            ColumnDef(
                key="external_store_id_short",
                canonical_names=("loja_id_curto",),
                required=True,
                conceptual_type="string",
                role="store_id",
            ),
            ColumnDef(
                key="ifood_order_uuid",
                canonical_names=("pedido_associado_ifood",),
                required=False,
                conceptual_type="uuid",
            ),
            ColumnDef(
                key="ifood_order_short_id",
                canonical_names=("pedido_associado_ifood_curto",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="apuration_start",
                canonical_names=("data_apuracao_inicio",),
                aliases=("data_apuração_inicio",),
                required=False,
                conceptual_type="date",
            ),
            ColumnDef(
                key="apuration_end",
                canonical_names=("data_apuracao_fim",),
                aliases=("data_apuração_fim",),
                required=False,
                conceptual_type="date",
            ),
            ColumnDef(
                key="expected_payout_date",
                canonical_names=("data_repasse_esperada",),
                required=False,
                conceptual_type="date",
            ),
            ColumnDef(
                key="billing_at",
                canonical_names=("data_faturamento",),
                required=False,
                conceptual_type="datetime",
            ),
            ColumnDef(
                key="calculation_base",
                canonical_names=("base_calculo",),
                aliases=("base_cálculo",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="fee_percent",
                canonical_names=("percentual_taxa",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="transaction_amount",
                canonical_names=("valor_transacao",),
                aliases=("valor_transação",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="basket_final_value",
                canonical_names=("valor_cesta_final",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="cancellation_reason",
                canonical_names=("motivo_cancelamento",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="occurrence_description",
                canonical_names=("descricao_ocorrencia",),
                aliases=("descrição_ocorrência",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="associated_order_created_at",
                canonical_names=("data_criacao_pedido_associado",),
                aliases=("data_criação_pedido_associado",),
                required=False,
                conceptual_type="datetime",
            ),
            ColumnDef(
                key="transaction_owner",
                canonical_names=("responsavel_transacao",),
                aliases=("responsável_transação",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="sales_channel",
                canonical_names=("canal_vendas",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="impacts_payout",
                canonical_names=("impacto_no_repasse",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="balance_id",
                canonical_names=("id_saldo",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="payment_method",
                canonical_names=("metodo_pagamento",),
                aliases=("método_pagamento",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="payment_brand",
                canonical_names=("bandeira_pagamento",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="store_cnpj",
                canonical_names=("cnpj",),
                required=False,
                conceptual_type="string",
            ),
            # pedido_detalhes: 100% vazio na amostra — não persistir (ruído).
        ),
    )


def _cancellations_v1() -> LayoutDefinition:
    return LayoutDefinition(
        import_type=IfoodPortalImportType.CANCELLATIONS,
        version="cancellations_v1",
        preferred_sheet_names=("Relatório de cancelamentos", "Relatorio de cancelamentos"),
        identification_notes=(
            "Somente ID curto do pedido — matching em ifood_portal_orders "
            "(exact → time_window ±5min → unresolved). "
            "Coluna Status do pedido: CANCELADO / CANCELAMENTO PARCIAL "
            "(aliases TOTAL/PARCIAL) → cancellation_type total/partial; "
            "valores desconhecidos → unknown + warning (sem rejeitar). "
            "Itens cancelados = texto sanitizado (sem tabela filha). "
            "total_rows exclui o cabeçalho."
        ),
        columns=(
            ColumnDef(
                key="brand_name",
                canonical_names=("Nome da marca",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="store_name_raw",
                canonical_names=("Nome da loja",),
                required=False,
                conceptual_type="string",
                role="store_name",
            ),
            ColumnDef(
                key="external_store_id",
                canonical_names=("Id da loja",),
                aliases=("ID da loja", "ID DA LOJA"),
                required=True,
                conceptual_type="string",
                role="store_id",
            ),
            ColumnDef(
                key="ifood_order_short_id",
                canonical_names=("Id do pedido",),
                aliases=("ID do pedido", "ID DO PEDIDO"),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="ordered_at",
                canonical_names=("Data e hora do pedido",),
                aliases=("DATA E HORA DO PEDIDO",),
                required=True,
                conceptual_type="datetime",
                role="period",
            ),
            ColumnDef(
                key="status",
                canonical_names=("Status do pedido",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="reason",
                canonical_names=("Motivo do cancelamento",),
                required=True,
                conceptual_type="string",
            ),
            ColumnDef(
                key="cancellation_total_with_delivery",
                canonical_names=("Valor total do cancelamento com entrega (R$)",),
                aliases=("Valor total do cancelamento com entrega",),
                required=True,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="order_value",
                canonical_names=("Valor do pedido (R$)",),
                aliases=("Valor do pedido",),
                required=False,
                conceptual_type="decimal",
            ),
            ColumnDef(
                key="origin",
                canonical_names=("Origem do cancelamento",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="cancelled_items",
                canonical_names=("Itens cancelados",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="shift",
                canonical_names=("Turno",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="hour_group",
                canonical_names=("Grupo de hora do pedido (2-2Hrs)",),
                aliases=("Grupo de hora do pedido",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="impacted_super",
                canonical_names=("Impactou o super?",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="negotiation_attempted",
                canonical_names=("Teve tentativa de negociação?",),
                aliases=("Teve tentativa de negociacao?",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="contestable",
                canonical_names=("Cancelamento é contestável?",),
                aliases=("Cancelamento e contestavel?",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="contest_deadline",
                canonical_names=("Data limite para contestação",),
                aliases=("Data limite para contestacao",),
                required=False,
                conceptual_type="date",
            ),
            ColumnDef(
                key="store_requested_contest",
                canonical_names=("Loja solicitou contestação?",),
                aliases=("Loja solicitou contestacao?",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="contest_block_reason",
                canonical_names=("Motivo da impossibilidade de contestar",),
                required=False,
                conceptual_type="string",
            ),
            ColumnDef(
                key="contest_status",
                canonical_names=("Status da contestação",),
                aliases=("Status da contestacao",),
                required=False,
                conceptual_type="string",
            ),
            # city/state: operacionais; não críticos para matching — omitidos no MVP.
        ),
    )


_LAYOUTS: dict[str, LayoutDefinition] = {}


def _register(layout: LayoutDefinition) -> None:
    _LAYOUTS[layout.version] = layout


_register(_orders_v1())
_register(_financial_v1())
_register(_cancellations_v1())


def list_layouts() -> list[LayoutDefinition]:
    return list(_LAYOUTS.values())


def get_layout(version: str) -> LayoutDefinition | None:
    return _LAYOUTS.get(version)


def get_layout_for_import_type(import_type: IfoodPortalImportType | str) -> LayoutDefinition | None:
    itype = (
        import_type
        if isinstance(import_type, IfoodPortalImportType)
        else IfoodPortalImportType(import_type)
    )
    for layout in _LAYOUTS.values():
        if layout.import_type == itype:
            return layout
    return None


def build_alias_index(layout: LayoutDefinition) -> dict[str, ColumnDef]:
    """Todos os aliases normalizados → ColumnDef (obrigatórias + opcionais)."""
    index: dict[str, ColumnDef] = {}
    for col in layout.columns:
        for alias in layout.normalized_aliases_for(col):
            index[alias] = col
    return index
