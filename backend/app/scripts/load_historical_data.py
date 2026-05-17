"""
Carga historica por canal e periodo (CLI).

Uso (a partir do diretorio `backend/`):
  python app/scripts/load_historical_data.py --source food_delivery --start-date 2025-01-01 --end-date 2026-05-16 --tenant-id t-platform-001

  # Janelas menores (evita timeout na API / resposta grande):
  python app/scripts/load_historical_data.py --source food_delivery --start-date 2025-01-01 --end-date 2026-05-16 --tenant-id t-platform-001 --chunk-days 7

Food Delivery (Foody):
  - Janelas de N dias (padrao 7) em America/Sao_Paulo; paginacao quando get_orders retorna 500 itens.
  - Limite API Foody: 100 req/min — 0,5s entre paginas; 1s entre janelas; HTTP 429 → 60s e retenta.
  - Idempotente: upsert por (tenant_id, foody_uid) — seguro reexecutar apos truncate parcial.
  - Timestamps: DeliveryService interpreta ISO da API (offset ou naive BRT) e grava timestamptz em UTC.
"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import logging
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from zoneinfo import ZoneInfo

from app.core.settings import get_settings
from app.db.session import SessionLocal
from app.integrations.food_delivery.client import FoodDeliveryApiError, FoodDeliveryClient
from app.integrations.food_delivery.constants import FOODY_LABEL_TOKEN
from app.models.integration_enums import ConnectorSlug, IntegrationCredentialType
from app.services.delivery_service import DeliveryService
from app.services.integration_service import IntegrationService

BR_TZ = ZoneInfo("America/Sao_Paulo")
logger = logging.getLogger(__name__)


def _parse_date(value: str) -> date:
    return date.fromisoformat(value.strip())


def _today_brt() -> date:
    return datetime.now(BR_TZ).date()


def _day_ranges(start: date, end: date, chunk_days: int) -> list[tuple[date, date]]:
    """Particiona [start, end] em segmentos de ate chunk_days dias (calendario local)."""
    if start > end:
        raise ValueError("start-date deve ser <= end-date")
    if chunk_days < 1:
        raise ValueError("chunk-days deve ser >= 1")
    ranges: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        seg_end = min(cursor + timedelta(days=chunk_days - 1), end)
        ranges.append((cursor, seg_end))
        cursor = seg_end + timedelta(days=1)
    return ranges


def _month_ranges(start: date, end: date) -> list[tuple[date, date]]:
    """Meses calendario que intersectam [start, end] (legado; preferir _day_ranges)."""
    if start > end:
        raise ValueError("start-date deve ser <= end-date")
    ranges: list[tuple[date, date]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        _, last_dom = calendar.monthrange(y, m)
        first = date(y, m, 1)
        last = date(y, m, last_dom)
        seg_a = max(first, start)
        seg_b = min(last, end)
        if seg_a <= seg_b:
            ranges.append((seg_a, seg_b))
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1
    return ranges


def _br_start_of_day(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=BR_TZ)


def _br_end_of_day(d: date) -> datetime:
    return datetime.combine(d, time(23, 59, 59), tzinfo=BR_TZ)


def _parse_foody_order_date(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BR_TZ)
    return dt.astimezone(BR_TZ)


async def _resolve_foody_token(*, tenant_id: str) -> str:
    async with SessionLocal() as session:
        integration = IntegrationService(session)
        connector = await integration.repository.get_connector_by_slug(ConnectorSlug.FOOD_DELIVERY.value)
        if connector is None:
            raise FoodDeliveryApiError(404, "Conector Food Delivery nao encontrado.")
        await integration.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
        rows = await integration.repository.list_credentials_for_connector(
            tenant_id=tenant_id,
            connector_id=connector.id,
        )
        by_label = {row.label: integration._decrypt(row.encrypted_value) for row in rows}
        token = by_label.get(FOODY_LABEL_TOKEN)
        if token:
            return token
        for row in rows:
            if row.credential_type == IntegrationCredentialType.API_KEY:
                decrypted = integration._decrypt(row.encrypted_value)
                if decrypted:
                    return decrypted
    raise FoodDeliveryApiError(400, "Credencial Foody Token nao configurada.")


async def _get_orders_with_retry(
    *,
    client: FoodDeliveryClient,
    token: str,
    start_dt: datetime,
    end_dt: datetime,
) -> list[dict[str, Any]]:
    while True:
        try:
            return await client.get_orders(token=token, start_date=start_dt, end_date=end_dt)
        except FoodDeliveryApiError as exc:
            if exc.status_code == 429:
                logger.warning("Foody HTTP 429 — aguardando 60s antes de retentar a mesma janela.")
                await asyncio.sleep(60.0)
                continue
            raise


async def load_chunk_food_delivery(
    *,
    client: FoodDeliveryClient,
    tenant_id: str,
    token: str,
    chunk_start: date,
    chunk_end: date,
) -> tuple[int, int]:
    """
    Carrega um segmento [chunk_start, chunk_end] com paginacao Foody (500 = possivel continuar).
    Retorna (total_linhas_api, total_upserts_nao_nulos).
    """
    end_dt = _br_end_of_day(chunk_end)
    current_start = _br_start_of_day(chunk_start)
    total_api_rows = 0
    total_upserted = 0
    page = 1
    max_pages = 10_000

    while page <= max_pages:
        if current_start > end_dt:
            break
        orders = await _get_orders_with_retry(
            client=client, token=token, start_dt=current_start, end_dt=end_dt
        )
        if not orders:
            break
        dict_orders = [o for o in orders if isinstance(o, dict)]
        total_api_rows += len(dict_orders)

        async with SessionLocal() as session:
            svc = DeliveryService(session)
            _, persisted = await svc.upsert_foody_deliveries_batch(tenant_id=tenant_id, payloads=dict_orders)
            total_upserted += persisted

        if len(orders) < 500:
            break

        last = orders[-1]
        if not isinstance(last, dict):
            logger.warning("Paginacao: ultimo item da pagina nao e dict; interrompendo chunk.")
            break
        last_dt = _parse_foody_order_date(last.get("date"))
        if last_dt is None:
            logger.warning("Paginacao: ultimo pedido sem date parseavel (%r); interrompendo chunk.", last.get("date"))
            break
        next_start = last_dt + timedelta(seconds=1)
        if next_start <= current_start:
            logger.warning("Paginacao: cursor nao avancou (%s -> %s); interrompendo chunk.", current_start, next_start)
            break
        current_start = next_start
        page += 1
        logger.info("  -> pagina %s, cursor: %s", page, current_start.isoformat())
        await asyncio.sleep(0.5)

    if page > max_pages:
        logger.warning(
            "Paginacao: limite de paginas (%s) atingido para %s -> %s.",
            max_pages,
            chunk_start,
            chunk_end,
        )

    return total_api_rows, total_upserted


async def load_food_delivery_historical(
    *,
    tenant_id: str,
    start: date,
    end: date,
    chunk_days: int,
    pause_between_chunks_seconds: float,
) -> None:
    settings = get_settings()
    timeout = max(settings.food_delivery_request_timeout_seconds, 90)
    client = FoodDeliveryClient(
        base_url=settings.food_delivery_api_base_url,
        timeout_seconds=timeout,
    )
    token = await _resolve_foody_token(tenant_id=tenant_id)
    chunks = _day_ranges(start, end, chunk_days)
    total_chunks = len(chunks)
    if total_chunks == 0:
        logger.info("Nenhum segmento no intervalo informado.")
        return

    grand_api = 0
    grand_upserted = 0

    for idx, (seg_start, seg_end) in enumerate(chunks, start=1):
        label_a = seg_start.isoformat()
        label_b = seg_end.isoformat()
        api_n, upserted = await load_chunk_food_delivery(
            client=client,
            tenant_id=tenant_id,
            token=token,
            chunk_start=seg_start,
            chunk_end=seg_end,
        )
        grand_api += api_n
        grand_upserted += upserted
        logger.info(
            "[chunk %s/%s] %s -> %s: %s linhas API, %s persistidas (acum. API=%s, DB=%s)",
            idx,
            total_chunks,
            label_a,
            label_b,
            api_n,
            upserted,
            grand_api,
            grand_upserted,
        )

        if idx < total_chunks:
            await asyncio.sleep(pause_between_chunks_seconds)

    logger.info(
        "Carga Food Delivery concluida: %s chunks, %s linhas API, %s upserts no periodo %s .. %s.",
        total_chunks,
        grand_api,
        grand_upserted,
        start.isoformat(),
        end.isoformat(),
    )


async def load_accon_historical(*, tenant_id: str, start: date, end: date) -> None:
    del tenant_id, start, end
    logger.warning(
        "Accon: carga historica por script ainda nao implementada — aguardando confirmacao do endpoint de listagem por periodo na documentacao Accon."
    )


async def load_ifood_historical(*, tenant_id: str, start: date, end: date) -> None:
    del tenant_id, start, end
    raise NotImplementedError("Carga historica iFood: pendente de especificacao/API no script.")


async def load_goomer_historical(*, tenant_id: str, start: date, end: date) -> None:
    del tenant_id, start, end
    raise NotImplementedError("Carga historica Goomer: pendente de especificacao/API no script.")


async def main_async(args: argparse.Namespace) -> None:
    start = _parse_date(args.start_date)
    end = _parse_date(args.end_date)
    source = args.source.strip().lower()

    if source == "food_delivery":
        await load_food_delivery_historical(
            tenant_id=args.tenant_id,
            start=start,
            end=end,
            chunk_days=args.chunk_days,
            pause_between_chunks_seconds=args.pause_seconds,
        )
        return
    if source in ("accon", "acco"):
        await load_accon_historical(tenant_id=args.tenant_id, start=start, end=end)
        return
    if source == "ifood":
        await load_ifood_historical(tenant_id=args.tenant_id, start=start, end=end)
        return
    if source == "goomer":
        await load_goomer_historical(tenant_id=args.tenant_id, start=start, end=end)
        return
    raise SystemExit(f"Fonte desconhecida: {args.source!r}. Use food_delivery, accon, ifood ou goomer.")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Carga historica por canal (CLI).")
    p.add_argument("--source", required=True, help="food_delivery | accon | ifood | goomer")
    p.add_argument("--start-date", required=True, help="YYYY-MM-DD (inicio do periodo, calendario BRT)")
    p.add_argument(
        "--end-date",
        default=None,
        help="YYYY-MM-DD (fim do periodo, calendario BRT; padrao: hoje em America/Sao_Paulo)",
    )
    p.add_argument("--tenant-id", required=True, help="UUID do tenant")
    p.add_argument(
        "--chunk-days",
        type=int,
        default=7,
        help="Tamanho de cada janela de busca na API (dias corridos). Padrao: 7.",
    )
    p.add_argument(
        "--pause-seconds",
        type=float,
        default=1.0,
        help="Pausa entre janelas (segundos). Padrao: 1.0 (respeita limite 100 req/min Foody).",
    )
    args = p.parse_args()
    if args.end_date is None:
        args.end_date = _today_brt().isoformat()
    return args


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = _parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
