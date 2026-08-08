"""Parser de conciliação financeira (Story 5.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openpyxl.utils.exceptions import InvalidFileException

from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.integrations.ifood_portal.error_codes import IfoodPortalFinancialErrorCode
from app.integrations.ifood_portal.financial_mapper import (
    MapFinancialError,
    MappedFinancialProps,
    compute_financial_fingerprint,
    map_financial_row,
)
from app.integrations.ifood_portal.layout_detector import detect_layout_for_declared_type
from app.integrations.ifood_portal.layout_registry import get_layout
from app.integrations.ifood_portal.workbook_loader import load_ifood_portal_workbook
from app.models.ifood_portal_enums import IfoodPortalImportType


@dataclass
class ParsedFinancialCandidate:
    source_row_number: int
    props: MappedFinancialProps
    store_id: str


@dataclass
class FinancialRowIssue:
    source_row_number: int
    error: MapFinancialError
    severity: str = "error"  # error | warning


@dataclass
class FinancialParseResult:
    entries: list[ParsedFinancialCandidate] = field(default_factory=list)
    issues: list[FinancialRowIssue] = field(default_factory=list)
    data_row_count: int = 0
    duplicate_rows: int = 0  # informativo — linhas com fingerprint repetido (todas persistidas)
    rejected_rows: int = 0
    error_code: IfoodPortalFinancialErrorCode | None = None
    error_message: str | None = None


def _row_empty(row: tuple[object | None, ...]) -> bool:
    return all(c is None or str(c).strip() == "" for c in row)


def parse_financial_workbook(
    path: Path,
    *,
    tenant_id: str,
    store_by_external_id: dict[str, str],
    store_timezone_by_id: dict[str, str],
    default_timezone: str = "America/Sao_Paulo",
) -> FinancialParseResult:
    """
    Lê workbook financeiro. Não elimina linhas por fingerprint igual.
    store_by_external_id: loja_id_curto → store_id.
    """
    layout = get_layout("financial_reconciliation_v1")
    if layout is None:
        return FinancialParseResult(
            error_code=IfoodPortalFinancialErrorCode.LAYOUT_VERSION_UNSUPPORTED,
            error_message="Layout financial_reconciliation_v1 nao registrado.",
        )

    try:
        wb = load_ifood_portal_workbook(path, data_only=True)
    except FileNotFoundError:
        return FinancialParseResult(
            error_code=IfoodPortalFinancialErrorCode.STORAGE_FILE_NOT_FOUND,
            error_message="Arquivo armazenado nao encontrado.",
        )
    except InvalidFileException:
        return FinancialParseResult(
            error_code=IfoodPortalFinancialErrorCode.WORKBOOK_READ_ERROR,
            error_message="Nao foi possivel abrir o workbook.",
        )
    except Exception:  # noqa: BLE001
        return FinancialParseResult(
            error_code=IfoodPortalFinancialErrorCode.WORKBOOK_READ_ERROR,
            error_message="Erro ao ler o workbook.",
        )

    result = FinancialParseResult()
    seen_fingerprints: dict[str, int] = {}

    try:
        preferred = {normalize_header(n) for n in layout.preferred_sheet_names}
        sheet_names = list(wb.sheetnames)
        sheet_names.sort(key=lambda n: 0 if normalize_header(n) in preferred else 1)

        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            header_row_index: int | None = None
            col_map: dict[str, int] = {}

            for excel_row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                row_t = tuple(row) if row is not None else ()
                if header_row_index is None:
                    if excel_row_idx > 10:
                        break
                    headers = [str(c).strip() if c is not None else "" for c in row_t]
                    if not any(normalize_header(h) for h in headers):
                        continue
                    detection = detect_layout_for_declared_type(
                        declared_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION,
                        original_headers=headers,
                        sheet_name=sheet_name,
                        header_row_index=excel_row_idx,
                    )
                    if detection.error_code is not None or detection.layout is None:
                        break
                    header_row_index = excel_row_idx
                    col_map = detection.column_index_by_key
                    continue

                if _row_empty(row_t):
                    continue

                result.data_row_count += 1
                props, err = map_financial_row(
                    row_t, col_map=col_map, timezone_name=default_timezone
                )
                if err is not None or props is None:
                    result.rejected_rows += 1
                    result.issues.append(
                        FinancialRowIssue(
                            source_row_number=excel_row_idx,
                            error=err
                            or MapFinancialError(
                                IfoodPortalFinancialErrorCode.FINANCIAL_ROW_PARSE_ERROR,
                                "Linha invalida.",
                            ),
                        )
                    )
                    continue

                store_id = store_by_external_id.get(props.external_store_id)
                if store_id is None:
                    result.rejected_rows += 1
                    result.issues.append(
                        FinancialRowIssue(
                            source_row_number=excel_row_idx,
                            error=MapFinancialError(
                                IfoodPortalFinancialErrorCode.FINANCIAL_STORE_NOT_MAPPED,
                                "Loja externa nao mapeada nesta importacao.",
                                field_name="external_store_id_short",
                                preview=props.external_store_id[:80],
                            ),
                        )
                    )
                    continue

                tz = store_timezone_by_id.get(store_id, default_timezone)
                if tz != default_timezone:
                    props2, err2 = map_financial_row(
                        row_t, col_map=col_map, timezone_name=tz
                    )
                    if props2 is not None and err2 is None:
                        props = props2

                props.financial_fingerprint = compute_financial_fingerprint(
                    tenant_id=tenant_id,
                    store_id=store_id,
                    competence=props.competence,
                    ifood_order_uuid=props.ifood_order_uuid,
                    trigger_event=props.trigger_event,
                    entry_type=props.entry_type,
                    entry_description=props.entry_description,
                    amount=props.amount,
                    accrual_period_start=props.accrual_period_start,
                    accrual_period_end=props.accrual_period_end,
                    expected_payout_date=props.expected_payout_date,
                    billing_at=props.billing_at,
                )

                fp = props.financial_fingerprint
                if fp in seen_fingerprints:
                    result.duplicate_rows += 1
                    result.issues.append(
                        FinancialRowIssue(
                            source_row_number=excel_row_idx,
                            error=MapFinancialError(
                                IfoodPortalFinancialErrorCode.FINANCIAL_POSSIBLE_DUPLICATE,
                                "Fingerprint financeiro repetido no arquivo; linha preservada.",
                                field_name="financial_fingerprint",
                                preview=fp[:16] + "…",
                            ),
                            severity="warning",
                        )
                    )
                else:
                    seen_fingerprints[fp] = excel_row_idx

                result.entries.append(
                    ParsedFinancialCandidate(
                        source_row_number=excel_row_idx,
                        props=props,
                        store_id=store_id,
                    )
                )
    finally:
        wb.close()

    return result
