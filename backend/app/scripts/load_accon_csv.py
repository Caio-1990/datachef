"""
Importa pedidos historicos Accon (CSV) para a tabela `orders`.

Uso (a partir do diretorio `backend/`):
  python app/scripts/load_accon_csv.py --csv caminho/para/pedidos.csv

CSV: separador `;`, decimal com virgula, encoding latin-1.
Idempotente: upsert por (tenant_id, source, external_id).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import logging
import re
import sys
import unicodedata
import uuid
from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.db.session import SessionLocal
from app.models.order import OrderORM
from app.models.order_enums import CanonicalOrderStatus, OrderSource
from app.models.order_item import OrderItemORM
from app.models.order_status_history import OrderStatusHistoryORM
from app.models.tenant import TenantORM

logger = logging.getLogger(__name__)

BR_TZ = ZoneInfo("America/Sao_Paulo")

# Mesmo namespace do seed_demo_data para IDs deterministicos por chave de negocio
NAMESPACE_ORDERS = uuid.UUID("9364d2b5-8b0a-41f1-bf8e-5d8a6e3661f3")
NAMESPACE_ORDER_ITEMS = uuid.UUID("f1a11279-f0a2-4d66-8c49-f2295c5899a3")
NAMESPACE_STATUS_HISTORY = uuid.UUID("d133b932-e5ff-4de5-972f-b1d4d991de9e")

DEFAULT_TENANT_ID = "t-platform-001"
SOURCE = OrderSource.ACCON

# Status export Accon -> canonico
STATUS_MAP_RAW: dict[str, CanonicalOrderStatus] = {
    "concluído": CanonicalOrderStatus.DELIVERED,
    "concluido": CanonicalOrderStatus.DELIVERED,
    "em preparo": CanonicalOrderStatus.PREPARING,
    "cancelado": CanonicalOrderStatus.CANCELLED,
    "em entrega": CanonicalOrderStatus.DISPATCHED,
    "pronto para coleta": CanonicalOrderStatus.DISPATCHED,
    "aceitar pedidos": CanonicalOrderStatus.PENDING,
}


def _normalize_status_key(value: str) -> str:
    s = unicodedata.normalize("NFKD", value.strip().lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.split())


def map_accon_status(raw: str | None) -> CanonicalOrderStatus:
    if not raw or not str(raw).strip():
        logger.warning("Status vazio; usando pending.")
        return CanonicalOrderStatus.PENDING
    key = _normalize_status_key(str(raw))
    status = STATUS_MAP_RAW.get(key)
    if status is None:
        logger.warning("Status desconhecido %r; usando pending.", raw)
        return CanonicalOrderStatus.PENDING
    return status


def _normalize_header(name: str) -> str:
    s = unicodedata.normalize("NFKD", name.strip())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.strip().lower()


def _resolve_columns(headers: list[str]) -> dict[str, int]:
    """Mapeia nomes logicos -> indice da coluna."""
    normalized = {_normalize_header(h): i for i, h in enumerate(headers)}
    aliases: dict[str, tuple[str, ...]] = {
        "id": ("id", "pedido", "codigo", "codigo pedido", "external_id", "pedido id", "numero"),
        "data": ("data", "created_at", "data pedido", "datahora"),
        "total": ("total", "valor total"),
        "descontos": ("descontos", "desconto"),
        "subtotal": ("subtotal",),
        "status": ("status", "situacao", "situação"),
        "produtos": ("produtos", "itens", "items"),
        "canal": ("canal", "channel"),
        "entregas": ("entregas", "taxa entrega", "entrega"),
    }
    out: dict[str, int] = {}
    for logical, opts in aliases.items():
        for opt in opts:
            if opt in normalized:
                out[logical] = normalized[opt]
                break
    return out


def parse_br_decimal(text: str | None) -> Decimal:
    if text is None:
        return Decimal("0")
    t = str(text).strip()
    if not t:
        return Decimal("0")
    # Formato BR: 1.234,56
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+,\d+", t):
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    return Decimal(t).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_created_at(text: str | None) -> datetime:
    if not text or not str(text).strip():
        raise ValueError("data vazia")
    raw = str(text).strip()
    fmts = ("%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y")
    dt_naive = None
    for fmt in fmts:
        try:
            dt_naive = datetime.strptime(raw, fmt)
            break
        except ValueError:
            continue
    if dt_naive is None:
        raise ValueError(f"data invalida: {raw!r}")
    dt_local = dt_naive.replace(tzinfo=BR_TZ)
    return dt_local.astimezone(UTC)


def split_produtos(text: str | None) -> list[str]:
    if not text or not str(text).strip():
        return []
    raw = str(text).strip()
    parts = re.split(r"\s*\|\s*", raw)
    lines = [p.strip() for p in parts if p and p.strip()]
    return lines


def build_items_json(*, canal: str | None, subtotal: Decimal | None, lines: list[str]) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    if canal and str(canal).strip():
        meta["canal"] = str(canal).strip()
    if subtotal is not None:
        meta["subtotal_ref"] = str(subtotal)
    return {"metadata": meta, "lines": lines}


def lines_to_order_items_payload(lines: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for line in lines:
        out.append(
            {
                "item_external_id": None,
                "item_name": line[:255],
                "quantity": Decimal("1"),
                "unit_price": Decimal("0"),
                "total_price": Decimal("0"),
            }
        )
    return out


async def load_accon_csv(*, csv_path: Path, tenant_id: str) -> int:
    if not csv_path.is_file():
        raise FileNotFoundError(csv_path)

    async with SessionLocal() as session:
        tenant_ok = await session.execute(select(TenantORM.id).where(TenantORM.id == tenant_id))
        if tenant_ok.scalar_one_or_none() is None:
            raise ValueError(f"Tenant '{tenant_id}' nao encontrado.")

        with csv_path.open("r", encoding="latin-1", newline="") as f:
            reader = csv.DictReader(f, delimiter=";")
            if not reader.fieldnames:
                raise ValueError("CSV sem cabecalho.")
            colmap = _resolve_columns(list(reader.fieldnames))

            required = ("id", "data", "total", "status")
            missing = [k for k in required if k not in colmap]
            if missing:
                raise ValueError(
                    f"Colunas obrigatorias ausentes: {missing}. Cabecalhos: {reader.fieldnames}"
                )

            processed = 0
            row_no = 0
            now = datetime.now(UTC)
            headers = list(reader.fieldnames)

            for row in reader:
                row_no += 1
                try:
                    ext_id = str(row[headers[colmap["id"]]]).strip()
                    if not ext_id:
                        raise ValueError("id vazio")

                    gross = parse_br_decimal(row[headers[colmap["total"]]])
                    store_disc = parse_br_decimal(
                        row[headers[colmap["descontos"]]] if "descontos" in colmap else ""
                    )
                    subtotal_val: Decimal | None = None
                    if "subtotal" in colmap:
                        st = row.get(headers[colmap["subtotal"]])
                        if st is not None and str(st).strip():
                            subtotal_val = parse_br_decimal(st)

                    status = map_accon_status(row[headers[colmap["status"]]])
                    canal_val = None
                    if "canal" in colmap:
                        canal_val = row.get(headers[colmap["canal"]])

                    prod_field = row[headers[colmap["produtos"]]] if "produtos" in colmap else ""
                    lines = split_produtos(prod_field)
                    items_json = build_items_json(canal=canal_val, subtotal=subtotal_val, lines=lines)

                    commission = Decimal("0")
                    platform_disc = Decimal("0")
                    net_value = (gross - store_disc).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                    created_at = parse_created_at(row[headers[colmap["data"]]])

                    order_id = str(uuid.uuid5(NAMESPACE_ORDERS, f"{tenant_id}|{SOURCE.value}|{ext_id}"))

                    order_payload = {
                        "id": order_id,
                        "tenant_id": tenant_id,
                        "external_id": ext_id,
                        "source": SOURCE,
                        "status": status,
                        "gross_value": gross,
                        "commission_value": commission,
                        "net_value": net_value,
                        "platform_discount": platform_disc,
                        "store_discount": store_disc,
                        "items": items_json,
                        "created_at": created_at,
                        "updated_at": now,
                    }

                    upsert_stmt = insert(OrderORM).values(**order_payload)
                    upsert_stmt = upsert_stmt.on_conflict_do_update(
                        index_elements=["tenant_id", "source", "external_id"],
                        set_={
                            "status": order_payload["status"],
                            "gross_value": order_payload["gross_value"],
                            "commission_value": order_payload["commission_value"],
                            "net_value": order_payload["net_value"],
                            "platform_discount": order_payload["platform_discount"],
                            "store_discount": order_payload["store_discount"],
                            "items": order_payload["items"],
                            "created_at": order_payload["created_at"],
                            "updated_at": order_payload["updated_at"],
                        },
                    )
                    await session.execute(upsert_stmt)

                    await session.execute(delete(OrderItemORM).where(OrderItemORM.order_id == order_id))
                    item_dicts = lines_to_order_items_payload(lines)
                    if item_dicts:
                        item_rows = []
                        for idx, item in enumerate(item_dicts, start=1):
                            item_rows.append(
                                {
                                    "id": str(
                                        uuid.uuid5(NAMESPACE_ORDER_ITEMS, f"{order_id}|item|{idx}")
                                    ),
                                    "order_id": order_id,
                                    "item_external_id": item["item_external_id"],
                                    "item_name": item["item_name"],
                                    "quantity": item["quantity"],
                                    "unit_price": item["unit_price"],
                                    "total_price": item["total_price"],
                                    "created_at": created_at,
                                }
                            )
                        await session.execute(insert(OrderItemORM).values(item_rows))

                    await session.execute(
                        delete(OrderStatusHistoryORM).where(OrderStatusHistoryORM.order_id == order_id)
                    )
                    history_row = {
                        "id": str(uuid.uuid5(NAMESPACE_STATUS_HISTORY, f"{order_id}|status|csv")),
                        "order_id": order_id,
                        "from_status": None,
                        "to_status": status,
                        "changed_at": now,
                        "source_event": {
                            "loader": "load_accon_csv",
                            "external_id": ext_id,
                            "raw_status": row[headers[colmap["status"]]],
                        },
                    }
                    await session.execute(insert(OrderStatusHistoryORM).values(history_row))

                    processed += 1
                    if processed % 100 == 0:
                        logger.info("Processados %s registros (ultima linha CSV ~%s).", processed, row_no)

                except Exception as exc:
                    logger.exception("Linha %s ignorada: %s", row_no, exc)
                    continue

            await session.commit()

    return processed


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Importa CSV Accon para orders.")
    p.add_argument("--csv", type=Path, required=True, help="Arquivo CSV (latin-1, separador ;)")
    p.add_argument("--tenant-id", default=DEFAULT_TENANT_ID, help="Tenant alvo")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO)
    count = asyncio.run(load_accon_csv(csv_path=args.csv.resolve(), tenant_id=args.tenant_id))
    print(f"Total de registros importados (upsert): {count}.")


if __name__ == "__main__":
    main()
