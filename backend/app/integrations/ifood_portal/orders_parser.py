"""Parser de pedidos orders_v1 (Story 4.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openpyxl.utils.exceptions import InvalidFileException

from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.integrations.ifood_portal.error_codes import IfoodPortalOrdersErrorCode
from app.integrations.ifood_portal.layout_detector import (
    detect_layout_for_declared_type,
)
from app.integrations.ifood_portal.layout_registry import get_layout
from app.integrations.ifood_portal.workbook_loader import load_ifood_portal_workbook
from app.integrations.ifood_portal.orders_mapper import (
    MappedOrderProps,
    MapRowError,
    critical_conflict,
    map_order_row,
)
from app.models.ifood_portal_enums import IfoodPortalImportType


@dataclass
class ParsedOrderCandidate:
    source_row_number: int
    props: MappedOrderProps
    store_id: str


@dataclass
class RowIssue:
    source_row_number: int
    error: MapRowError
    severity: str = "error"  # error | warning


@dataclass
class OrdersParseResult:
    orders: list[ParsedOrderCandidate] = field(default_factory=list)
    issues: list[RowIssue] = field(default_factory=list)
    data_row_count: int = 0  # linhas não vazias (sem cabeçalho)
    duplicate_rows: int = 0
    rejected_rows: int = 0
    error_code: IfoodPortalOrdersErrorCode | None = None
    error_message: str | None = None


def _row_empty(row: tuple[object | None, ...]) -> bool:
    return all(c is None or str(c).strip() == "" for c in row)


def parse_orders_workbook(
    path: Path,
    *,
    store_by_external_id: dict[str, str],
    store_timezone_by_id: dict[str, str],
    default_timezone: str = "America/Sao_Paulo",
) -> OrdersParseResult:
    """
    Lê o workbook e devolve candidatos deduplicados por (store_id, uuid).
    store_by_external_id: external_store_id → store_id (somente mapped).
    """
    layout = get_layout("orders_v1")
    if layout is None:
        return OrdersParseResult(
            error_code=IfoodPortalOrdersErrorCode.LAYOUT_VERSION_UNSUPPORTED,
            error_message="Layout orders_v1 nao registrado.",
        )

    try:
        wb = load_ifood_portal_workbook(path, data_only=True)
    except FileNotFoundError:
        return OrdersParseResult(
            error_code=IfoodPortalOrdersErrorCode.STORAGE_FILE_NOT_FOUND,
            error_message="Arquivo armazenado nao encontrado.",
        )
    except InvalidFileException:
        return OrdersParseResult(
            error_code=IfoodPortalOrdersErrorCode.WORKBOOK_READ_ERROR,
            error_message="Nao foi possivel abrir o workbook.",
        )
    except Exception:  # noqa: BLE001
        return OrdersParseResult(
            error_code=IfoodPortalOrdersErrorCode.WORKBOOK_READ_ERROR,
            error_message="Erro ao ler o workbook.",
        )

    result = OrdersParseResult()
    # chave (store_id, uuid) → candidato
    by_key: dict[tuple[str, str], ParsedOrderCandidate] = {}

    try:
        preferred = {normalize_header(n) for n in layout.preferred_sheet_names}
        sheet_names = list(wb.sheetnames)
        sheet_names.sort(key=lambda n: 0 if normalize_header(n) in preferred else 1)

        parsed_any_sheet = False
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
                        declared_type=IfoodPortalImportType.ORDERS,
                        original_headers=headers,
                        sheet_name=sheet_name,
                        header_row_index=excel_row_idx,
                    )
                    if detection.error_code is not None or detection.layout is None:
                        break
                    header_row_index = excel_row_idx
                    col_map = detection.column_index_by_key
                    parsed_any_sheet = True
                    continue

                if _row_empty(row_t):
                    continue

                result.data_row_count += 1
                # timezone: ainda não sabemos store; usa default, ajusta após map
                props, err = map_order_row(
                    row_t, col_map=col_map, timezone_name=default_timezone
                )
                if err is not None or props is None:
                    result.rejected_rows += 1
                    result.issues.append(
                        RowIssue(
                            source_row_number=excel_row_idx,
                            error=err
                            or MapRowError(
                                IfoodPortalOrdersErrorCode.ORDER_ROW_PARSE_ERROR,
                                "Linha invalida.",
                            ),
                        )
                    )
                    continue

                store_id = store_by_external_id.get(props.external_store_id)
                if store_id is None:
                    result.rejected_rows += 1
                    result.issues.append(
                        RowIssue(
                            source_row_number=excel_row_idx,
                            error=MapRowError(
                                IfoodPortalOrdersErrorCode.ORDER_STORE_NOT_MAPPED,
                                "Loja externa nao mapeada nesta importacao.",
                                field_name="external_store_id",
                                preview=props.external_store_id[:80],
                            ),
                        )
                    )
                    continue

                # Re-parse datetime com timezone da store se diferente
                tz = store_timezone_by_id.get(store_id, default_timezone)
                if tz != default_timezone:
                    props2, err2 = map_order_row(
                        row_t, col_map=col_map, timezone_name=tz
                    )
                    if props2 is not None and err2 is None:
                        props = props2

                key = (store_id, props.ifood_order_uuid)
                candidate = ParsedOrderCandidate(
                    source_row_number=excel_row_idx,
                    props=props,
                    store_id=store_id,
                )
                existing = by_key.get(key)
                if existing is None:
                    by_key[key] = candidate
                    continue

                if critical_conflict(existing.props, props):
                    result.rejected_rows += 1
                    result.issues.append(
                        RowIssue(
                            source_row_number=excel_row_idx,
                            error=MapRowError(
                                IfoodPortalOrdersErrorCode.ORDER_CONFLICT,
                                "UUID repetido com dados criticos divergentes.",
                                field_name="ifood_order_uuid",
                                preview=props.ifood_order_uuid[:80],
                            ),
                        )
                    )
                    continue

                # Duplicata compatível: última ocorrência vence
                result.duplicate_rows += 1
                result.issues.append(
                    RowIssue(
                        source_row_number=existing.source_row_number,
                        error=MapRowError(
                            IfoodPortalOrdersErrorCode.ORDER_DUPLICATE_IN_FILE,
                            "UUID duplicado no arquivo; mantida ultima ocorrencia.",
                            field_name="ifood_order_uuid",
                            preview=props.ifood_order_uuid[:80],
                        ),
                        severity="warning",
                    )
                )
                by_key[key] = candidate

            if parsed_any_sheet:
                break

        if not parsed_any_sheet and result.error_code is None:
            return OrdersParseResult(
                error_code=IfoodPortalOrdersErrorCode.WORKBOOK_READ_ERROR,
                error_message="Cabecalho de pedidos nao encontrado.",
            )

        result.orders = list(by_key.values())
        return result
    finally:
        wb.close()
