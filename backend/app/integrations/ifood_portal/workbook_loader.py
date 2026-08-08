"""Carregamento seguro de workbooks iFood Portal (Story 9.1).

Exports do Portal frequentemente quebram o modo ``read_only`` do openpyxl
(apenas 1 célula visível). Preferimos ``read_only=False`` para correção.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet


def load_ifood_portal_workbook(path: Path | str, *, data_only: bool = True) -> Workbook:
    """Abre XLSX do Portal de forma compatível com as amostras reais."""
    return load_workbook(filename=str(path), read_only=False, data_only=data_only)


def iter_sheet_rows(ws: Worksheet):
    """Itera linhas (values_only) de forma uniforme."""
    yield from ws.iter_rows(values_only=True)
