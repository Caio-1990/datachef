"""Varredura segura de lojas e período (Story 3.3) — sem interpretar negócio."""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from openpyxl.utils.exceptions import InvalidFileException

from app.integrations.ifood_portal.column_normalizer import cell_to_str, normalize_header
from app.integrations.ifood_portal.error_codes import IfoodPortalLayoutErrorCode
from app.integrations.ifood_portal.layout_detector import (
    LayoutDetectionResult,
    detect_layout_for_declared_type,
)
from app.integrations.ifood_portal.layout_registry import (
    LayoutDefinition,
    get_layout_for_import_type,
)
from app.integrations.ifood_portal.workbook_loader import load_ifood_portal_workbook
from app.models.ifood_portal_enums import IfoodPortalImportType

_COMPETENCE_RE = re.compile(r"^(\d{4})-(\d{2})$")
_DT_BR = re.compile(
    r"^(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?$"
)
_DT_ISO = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2})(?::(\d{2}))?)?"
)


@dataclass
class DetectedStoreAgg:
    external_store_id: str
    external_store_name: str | None = None
    source_row_count: int = 0


@dataclass
class WorkbookScanResult:
    detection: LayoutDetectionResult | None = None
    stores: dict[str, DetectedStoreAgg] = field(default_factory=dict)
    total_rows: int = 0  # sem cabeçalho
    period_start: date | None = None
    period_end: date | None = None
    error_code: IfoodPortalLayoutErrorCode | None = None
    error_message: str | None = None


def _parse_datetime_cell(value: object | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = cell_to_str(value)
    if text is None:
        return None
    m = _DT_BR.match(text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mm = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        try:
            return datetime(y, mo, d, hh, mm, ss)
        except ValueError:
            return None
    m = _DT_ISO.match(text)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mm = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        try:
            return datetime(y, mo, d, hh, mm, ss)
        except ValueError:
            return None
    return None


def _parse_competence(value: object | None) -> tuple[date, date] | None:
    text = cell_to_str(value)
    if text is None:
        return None
    text = text.replace("/", "-")[:7]
    m = _COMPETENCE_RE.match(text)
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    if month < 1 or month > 12:
        return None
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def _expand_period(
    current_min: date | None, current_max: date | None, d: date
) -> tuple[date, date]:
    if current_min is None or d < current_min:
        current_min = d
    if current_max is None or d > current_max:
        current_max = d
    return current_min, current_max


def _sheet_preferred(name: str, preferred: tuple[str, ...]) -> bool:
    n = normalize_header(name)
    return any(n == normalize_header(p) for p in preferred)


def _row_is_empty(row: tuple[object | None, ...] | None) -> bool:
    if row is None:
        return True
    return all(c is None or str(c).strip() == "" for c in row)


def _try_headers_from_row(row: tuple[object | None, ...]) -> list[str] | None:
    headers = [str(c).strip() if c is not None else "" for c in row]
    if any(normalize_header(h) for h in headers):
        return headers
    return None


def _ordered_sheet_names(sheetnames: list[str], preferred: tuple[str, ...]) -> list[str]:
    preferred_found = [n for n in sheetnames if _sheet_preferred(n, preferred)]
    rest = [n for n in sheetnames if n not in preferred_found]
    return preferred_found + rest


def scan_workbook(
    path: Path,
    *,
    declared_type: IfoodPortalImportType | str,
) -> WorkbookScanResult:
    """Abre XLSX do Portal; uma passagem por aba candidata."""
    declared = (
        declared_type
        if isinstance(declared_type, IfoodPortalImportType)
        else IfoodPortalImportType(declared_type)
    )
    expected_layout = get_layout_for_import_type(declared)
    preferred = expected_layout.preferred_sheet_names if expected_layout else ()

    try:
        wb = load_ifood_portal_workbook(path, data_only=True)
    except FileNotFoundError:
        return WorkbookScanResult(
            error_code=IfoodPortalLayoutErrorCode.STORAGE_FILE_NOT_FOUND,
            error_message="Arquivo armazenado nao encontrado.",
        )
    except InvalidFileException:
        return WorkbookScanResult(
            error_code=IfoodPortalLayoutErrorCode.WORKBOOK_READ_ERROR,
            error_message="Nao foi possivel abrir o workbook.",
        )
    except Exception:  # noqa: BLE001
        return WorkbookScanResult(
            error_code=IfoodPortalLayoutErrorCode.WORKBOOK_READ_ERROR,
            error_message="Erro ao ler o workbook.",
        )

    try:
        if not wb.sheetnames:
            return WorkbookScanResult(
                error_code=IfoodPortalLayoutErrorCode.WORKSHEET_NOT_FOUND,
                error_message="Workbook sem abas.",
            )

        last_error: WorkbookScanResult | None = None
        for sheet_name in _ordered_sheet_names(list(wb.sheetnames), preferred):
            result = _scan_sheet(wb[sheet_name], sheet_name=sheet_name, declared=declared)
            if result.error_code is None:
                return result
            # Preferir erros de layout/tipo a "aba vazia" quando há várias abas
            if last_error is None or result.error_code in (
                IfoodPortalLayoutErrorCode.IMPORT_TYPE_MISMATCH,
                IfoodPortalLayoutErrorCode.REQUIRED_COLUMNS_MISSING,
                IfoodPortalLayoutErrorCode.LAYOUT_NOT_RECOGNIZED,
            ):
                last_error = result
            # Se mismatch/missing em aba preferida, não tentar outras
            if _sheet_preferred(sheet_name, preferred) and result.error_code in (
                IfoodPortalLayoutErrorCode.IMPORT_TYPE_MISMATCH,
                IfoodPortalLayoutErrorCode.REQUIRED_COLUMNS_MISSING,
            ):
                return result

        return last_error or WorkbookScanResult(
            error_code=IfoodPortalLayoutErrorCode.EMPTY_WORKSHEET,
            error_message="Nenhuma aba com cabecalho utilizavel.",
        )
    finally:
        wb.close()


def _scan_sheet(ws, *, sheet_name: str, declared: IfoodPortalImportType) -> WorkbookScanResult:
    header_row_index: int | None = None
    headers: list[str] | None = None
    detection: LayoutDetectionResult | None = None
    layout: LayoutDefinition | None = None
    col_map: dict[str, int] = {}
    store_col: int | None = None
    store_name_col: int | None = None
    period_col: int | None = None

    stores: dict[str, DetectedStoreAgg] = {}
    total_rows = 0
    period_start: date | None = None
    period_end: date | None = None
    any_date = False

    for excel_row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        row_t = tuple(row) if row is not None else ()

        if headers is None:
            if excel_row_idx > 10:
                return WorkbookScanResult(
                    error_code=IfoodPortalLayoutErrorCode.EMPTY_WORKSHEET,
                    error_message="Aba sem cabecalho utilizavel.",
                )
            maybe = _try_headers_from_row(row_t)
            if maybe is None:
                continue
            header_row_index = excel_row_idx
            headers = maybe
            detection = detect_layout_for_declared_type(
                declared_type=declared,
                original_headers=headers,
                sheet_name=sheet_name,
                header_row_index=header_row_index,
            )
            if detection.error_code is not None or detection.layout is None:
                return WorkbookScanResult(
                    detection=detection,
                    error_code=detection.error_code,
                    error_message=detection.error_message,
                )
            layout = detection.layout
            col_map = detection.column_index_by_key
            store_col = col_map.get("external_store_id") or col_map.get("external_store_id_short")
            store_name_col = col_map.get("store_name_raw")
            if layout.import_type == IfoodPortalImportType.FINANCIAL_RECONCILIATION:
                period_col = col_map.get("competence")
            else:
                period_col = col_map.get("ordered_at")
            if store_col is None:
                return WorkbookScanResult(
                    detection=detection,
                    error_code=IfoodPortalLayoutErrorCode.STORE_ID_NOT_DETECTED,
                    error_message="Coluna de loja nao encontrada no layout.",
                )
            continue

        if _row_is_empty(row_t):
            continue

        total_rows += 1
        assert store_col is not None and layout is not None and detection is not None

        store_id = cell_to_str(row_t[store_col] if store_col < len(row_t) else None)
        if store_id:
            name = None
            if store_name_col is not None and store_name_col < len(row_t):
                name = cell_to_str(row_t[store_name_col])
            agg = stores.get(store_id)
            if agg is None:
                stores[store_id] = DetectedStoreAgg(
                    external_store_id=store_id,
                    external_store_name=name,
                    source_row_count=1,
                )
            else:
                agg.source_row_count += 1
                if name and not agg.external_store_name:
                    agg.external_store_name = name

        if period_col is not None and period_col < len(row_t):
            cell = row_t[period_col]
            if layout.import_type == IfoodPortalImportType.FINANCIAL_RECONCILIATION:
                span = _parse_competence(cell)
                if span:
                    any_date = True
                    period_start, period_end = _expand_period(period_start, period_end, span[0])
                    period_start, period_end = _expand_period(period_start, period_end, span[1])
            else:
                dt = _parse_datetime_cell(cell)
                if dt:
                    any_date = True
                    period_start, period_end = _expand_period(period_start, period_end, dt.date())

    if headers is None or detection is None:
        return WorkbookScanResult(
            error_code=IfoodPortalLayoutErrorCode.EMPTY_WORKSHEET,
            error_message="Aba sem cabecalho utilizavel.",
        )
    if total_rows == 0:
        return WorkbookScanResult(
            detection=detection,
            error_code=IfoodPortalLayoutErrorCode.EMPTY_WORKSHEET,
            error_message="Planilha sem linhas de dados.",
        )
    if not stores:
        return WorkbookScanResult(
            detection=detection,
            total_rows=total_rows,
            error_code=IfoodPortalLayoutErrorCode.STORE_ID_NOT_DETECTED,
            error_message="Nenhuma loja detectada nas linhas.",
        )
    if not any_date or period_start is None or period_end is None:
        return WorkbookScanResult(
            detection=detection,
            stores=stores,
            total_rows=total_rows,
            error_code=IfoodPortalLayoutErrorCode.PERIOD_NOT_DETECTED,
            error_message="Periodo nao detectado nas linhas.",
        )

    return WorkbookScanResult(
        detection=detection,
        stores=stores,
        total_rows=total_rows,
        period_start=period_start,
        period_end=period_end,
    )
