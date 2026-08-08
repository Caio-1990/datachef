"""Diagnóstico sanitizado H1 — tipos de cancelamento (não versionar saída com PII)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

from app.integrations.ifood_portal.cancellations_mapper import normalize_cancellation_type
from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.integrations.ifood_portal.layout_registry import (
    build_alias_index,
    get_layout_for_import_type,
)
from app.models.ifood_portal_cancellation import IfoodPortalCancellationType
from app.models.ifood_portal_enums import IfoodPortalImportType

SAMPLES = Path(__file__).resolve().parents[2] / "local-samples" / "ifood" / "cancelamento.xlsx"


def main() -> None:
    wb = load_workbook(SAMPLES, data_only=True)
    ws = wb.active
    headers = [c.value for c in ws[1]]
    layout = get_layout_for_import_type(IfoodPortalImportType.CANCELLATIONS)
    assert layout is not None
    idx = build_alias_index(layout)

    print("HEADERS_MAPPED")
    for i, h in enumerate(headers):
        nh = normalize_header(str(h) if h is not None else "")
        col = idx.get(nh)
        print(f"  [{i}] key={col.key if col else None}")

    print("STATUS_COLUMN_VALUES")
    status_i = None
    for i, h in enumerate(headers):
        nh = normalize_header(str(h) if h is not None else "")
        col = idx.get(nh)
        if col and col.key == "status":
            status_i = i
            break
    assert status_i is not None
    c: Counter[str] = Counter()
    for row in ws.iter_rows(min_row=2, values_only=True):
        v = row[status_i]
        text = "" if v is None else str(v).strip()
        c[text] += 1
    for val, n in c.most_common():
        if not val:
            print(f"  value=<empty> n={n} accepted=False mapped=None")
            continue
        mapped, is_total, is_partial = normalize_cancellation_type(val)
        accepted = mapped != IfoodPortalCancellationType.UNKNOWN
        print(
            f"  value={val!r} n={n} accepted={accepted} "
            f"mapped={mapped} is_total={is_total} is_partial={is_partial}"
        )
    wb.close()


if __name__ == "__main__":
    main()
