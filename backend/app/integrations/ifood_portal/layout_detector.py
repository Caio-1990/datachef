"""Detecção de layout pelas colunas (Story 3.3)."""

from __future__ import annotations

from dataclasses import dataclass

from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.integrations.ifood_portal.error_codes import IfoodPortalLayoutErrorCode
from app.integrations.ifood_portal.layout_registry import (
    LayoutDefinition,
    get_layout_for_import_type,
    list_layouts,
)
from app.models.ifood_portal_enums import IfoodPortalImportType


@dataclass(frozen=True)
class HeaderMatch:
    original: str
    normalized: str
    column_key: str | None


@dataclass
class LayoutDetectionResult:
    layout: LayoutDefinition | None
    matched_sheet: str | None
    header_row_index: int | None  # 1-based excel row
    original_headers: list[str]
    normalized_headers: list[str]
    column_index_by_key: dict[str, int]  # key → 0-based col index
    missing_required: list[str]
    unknown_headers: list[str]
    error_code: IfoodPortalLayoutErrorCode | None = None
    error_message: str | None = None


def _sheet_name_matches(actual: str, preferred: str) -> bool:
    return normalize_header(actual) == normalize_header(preferred)


def _required_missing(layout: LayoutDefinition, normalized_headers: set[str]) -> list[str]:
    missing: list[str] = []
    for col in layout.required_columns:
        aliases = layout.normalized_aliases_for(col)
        if not aliases.intersection(normalized_headers):
            missing.append(col.canonical_names[0])
    return missing


def _score_layout(layout: LayoutDefinition, normalized_headers: set[str]) -> tuple[int, int]:
    """Retorna (required_matched, required_total)."""
    total = len(layout.required_columns)
    matched = total - len(_required_missing(layout, normalized_headers))
    return matched, total


def _build_column_index(
    layout: LayoutDefinition, original_headers: list[str]
) -> dict[str, int]:
    index: dict[str, int] = {}
    for col_idx, original in enumerate(original_headers):
        norm = normalize_header(original)
        for col in layout.columns:
            if norm in layout.normalized_aliases_for(col) and col.key not in index:
                index[col.key] = col_idx
                break
    return index


def evaluate_headers_against_layout(
    layout: LayoutDefinition,
    original_headers: list[str],
) -> tuple[list[str], dict[str, int], list[str]]:
    normalized = [normalize_header(h) for h in original_headers]
    missing = _required_missing(layout, set(normalized))
    column_index = _build_column_index(layout, original_headers)
    known: set[str] = set()
    for col in layout.columns:
        known |= layout.normalized_aliases_for(col)
    unknown = [original_headers[i] for i, n in enumerate(normalized) if n and n not in known]
    return missing, column_index, unknown


def detect_best_layout(
    original_headers: list[str],
) -> tuple[LayoutDefinition | None, list[str], int, int]:
    """Escolhe o layout com todas as obrigatórias presentes; empate → mais matches opcionais."""
    normalized_set = {normalize_header(h) for h in original_headers if normalize_header(h)}
    if not normalized_set:
        return None, [], 0, 0

    full_matches: list[tuple[LayoutDefinition, int]] = []
    best_partial: tuple[LayoutDefinition, int, int] | None = None

    for layout in list_layouts():
        matched, total = _score_layout(layout, normalized_set)
        if matched == total and total > 0:
            optional_hits = sum(
                1
                for col in layout.optional_columns
                if layout.normalized_aliases_for(col).intersection(normalized_set)
            )
            full_matches.append((layout, optional_hits))
        if best_partial is None or matched > best_partial[1]:
            best_partial = (layout, matched, total)

    if full_matches:
        full_matches.sort(key=lambda x: (-x[1], x[0].version))
        layout = full_matches[0][0]
        matched, total = _score_layout(layout, normalized_set)
        return layout, _required_missing(layout, normalized_set), matched, total

    if best_partial is not None:
        missing = _required_missing(best_partial[0], normalized_set)
        return best_partial[0], missing, best_partial[1], best_partial[2]
    return None, [], 0, 0


def detect_layout_for_declared_type(
    *,
    declared_type: IfoodPortalImportType | str,
    original_headers: list[str],
    sheet_name: str,
    header_row_index: int,
) -> LayoutDetectionResult:
    """Compara tipo declarado com layout detectado pelas colunas."""
    declared = (
        declared_type
        if isinstance(declared_type, IfoodPortalImportType)
        else IfoodPortalImportType(declared_type)
    )
    normalized = [normalize_header(h) for h in original_headers]
    if not any(normalized):
        return LayoutDetectionResult(
            layout=None,
            matched_sheet=sheet_name,
            header_row_index=header_row_index,
            original_headers=original_headers,
            normalized_headers=normalized,
            column_index_by_key={},
            missing_required=[],
            unknown_headers=[],
            error_code=IfoodPortalLayoutErrorCode.INVALID_HEADER,
            error_message="Cabecalho vazio ou invalido.",
        )

    detected, _missing_detected, matched, total = detect_best_layout(original_headers)
    expected = get_layout_for_import_type(declared)

    if detected is None or matched == 0:
        return LayoutDetectionResult(
            layout=None,
            matched_sheet=sheet_name,
            header_row_index=header_row_index,
            original_headers=original_headers,
            normalized_headers=normalized,
            column_index_by_key={},
            missing_required=[],
            unknown_headers=[],
            error_code=IfoodPortalLayoutErrorCode.LAYOUT_NOT_RECOGNIZED,
            error_message="Nenhum layout v1 reconhecido pelas colunas do arquivo.",
        )

    # Layout completo detectado mas tipo diverge do escolhido pelo usuário.
    if matched == total and detected.import_type != declared:
        return LayoutDetectionResult(
            layout=detected,
            matched_sheet=sheet_name,
            header_row_index=header_row_index,
            original_headers=original_headers,
            normalized_headers=normalized,
            column_index_by_key=_build_column_index(detected, original_headers),
            missing_required=[],
            unknown_headers=[],
            error_code=IfoodPortalLayoutErrorCode.IMPORT_TYPE_MISMATCH,
            error_message=(
                f"Tipo informado ({declared.value}) diverge do layout detectado "
                f"({detected.import_type.value} / {detected.version})."
            ),
        )

    # Usa o layout esperado do tipo declarado quando possível.
    layout = expected if expected is not None else detected
    missing, column_index, unknown = evaluate_headers_against_layout(layout, original_headers)

    if missing:
        return LayoutDetectionResult(
            layout=layout,
            matched_sheet=sheet_name,
            header_row_index=header_row_index,
            original_headers=original_headers,
            normalized_headers=normalized,
            column_index_by_key=column_index,
            missing_required=missing,
            unknown_headers=unknown,
            error_code=IfoodPortalLayoutErrorCode.REQUIRED_COLUMNS_MISSING,
            error_message=(
                "Colunas obrigatorias ausentes: " + ", ".join(missing[:20])
                + ("…" if len(missing) > 20 else "")
            ),
        )

    return LayoutDetectionResult(
        layout=layout,
        matched_sheet=sheet_name,
        header_row_index=header_row_index,
        original_headers=original_headers,
        normalized_headers=normalized,
        column_index_by_key=column_index,
        missing_required=[],
        unknown_headers=unknown,
        error_code=None,
        error_message=None,
    )


def pick_worksheet_and_headers(
    sheet_rows: dict[str, list[tuple[object | None, ...]]],
    preferred_names: tuple[str, ...],
) -> tuple[str | None, list[str], int | None, IfoodPortalLayoutErrorCode | None, str | None]:
    """
    sheet_rows: nome da aba → primeiras linhas (tuplas de células).
    Retorna (sheet, headers, header_row_1based, error_code, message).
    """
    if not sheet_rows:
        return None, [], None, IfoodPortalLayoutErrorCode.WORKSHEET_NOT_FOUND, "Workbook sem abas."

    ordered_names = list(sheet_rows.keys())
    candidates: list[str] = []
    for pref in preferred_names:
        for name in ordered_names:
            if _sheet_name_matches(name, pref) and name not in candidates:
                candidates.append(name)
    for name in ordered_names:
        if name not in candidates:
            candidates.append(name)

    for name in candidates:
        rows = sheet_rows[name]
        if not rows:
            continue
        for idx, row in enumerate(rows):
            headers = [str(c).strip() if c is not None else "" for c in row]
            if any(normalize_header(h) for h in headers):
                return name, headers, idx + 1, None, None

    return (
        ordered_names[0],
        [],
        None,
        IfoodPortalLayoutErrorCode.EMPTY_WORKSHEET,
        "Aba sem cabecalho utilizavel.",
    )
