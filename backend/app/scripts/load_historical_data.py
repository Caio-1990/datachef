"""
Carga historica por canal e periodo (CLI).

Uso (a partir do diretorio `backend/`):
  python app/scripts/load_historical_data.py --source food_delivery --start-date 2025-01-01 --end-date 2026-05-03 --tenant-id t-platform-001

Food Delivery (Foody):
  - Janelas mensais em America/Sao_Paulo; dentro de cada mes, paginacao quando get_orders retorna 500 itens:
    avanca startDate para depois do campo date do ultimo pedido (+1s), ate retornar <500 ou lista vazia.
  - Limite API Foody: 100 req/min — pausa de 0,5s entre paginas do mesmo mes; 1s entre meses; em HTTP 429 aguarda 60s e retenta a mesma requisicao.
  - Idempotente: reutiliza DeliveryService.upsert_foody_delivery (chave foody_uid por tenant).

Accon / iFood / Goomer: ver funcoes dedicadas (Accon sem HTTP ate confirmar endpoint de listagem).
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

# Rodar como `python app/scripts/load_historical_data.py` a partir de `backend/`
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


def _month_ranges(start: date, end: date) -> list[tuple[date, date]]:
    """Meses calendario (inicio/fim em date local) que intersectam [start, end]."""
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


async def _get_orders_month_with_retry(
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
                logger.warning("Foody HTTP 429 — aguardando 60s antes de retentar a mesma janela mensal.")
                await asyncio.sleep(60.0)
                continue
            raise


async def load_month_food_delivery(
    *,
    client: FoodDeliveryClient,
    tenant_id: str,
    token: str,
    month_start: date,
    month_end: date,
) -> tuple[int, int]:
    """
    Carrega um mes com paginacao Foody (500 = possivel continuar).
    Retorna (total_linhas_api, total_upserts_nao_nulos).
    """
    end_dt = _br_end_of_day(month_end)
    current_start = _br_start_of_day(month_start)
    total_api_rows = 0
    total_upserted = 0
    page = 1
    max_pages = 10_000

    while page <= max_pages:
        if current_start > end_dt:
            break
        orders = await _get_orders_month_with_retry(
            client=client, token=token, start_dt=current_start, end_dt=end_dt
        )
        if not orders:
            break
        total_api_rows += len(orders)
        for order in orders:
            if not isinstance(order, dict):
                continue
            async with SessionLocal() as session:
                svc = DeliveryService(session)
                row = await svc.upsert_foody_delivery(tenant_id=tenant_id, payload=order)
                if row is not None:
                    total_upserted += 1

        if len(orders) < 500:
            break

        last = orders[-1]
        if not isinstance(last, dict):
            logger.warning("Paginacao: ultimo item da pagina nao e dict; interrompendo mes.")
            break
        last_dt = _parse_foody_order_date(last.get("date"))
        if last_dt is None:
            logger.warning("Paginacao: ultimo pedido sem date parseavel (%r); interrompendo mes.", last.get("date"))
            break
        next_start = last_dt + timedelta(seconds=1)
        if next_start <= current_start:
            logger.warning("Paginacao: cursor nao avancou (%s -> %s); interrompendo mes.", current_start, next_start)
            break
        current_start = next_start
        page += 1
        logger.info("  -> pagina %s, cursor: %s", page, current_start.isoformat())
        await asyncio.sleep(0.5)

    if page > max_pages:
        logger.warning("Paginacao: limite de paginas (%s) atingido para %s -> %s.", max_pages, month_start, month_end)

    return total_api_rows, total_upserted


async def load_food_delivery_historical(
    *,
    tenant_id: str,
    start: date,
    end: date,
) -> None:
    settings = get_settings()
    timeout = max(settings.food_delivery_request_timeout_seconds, 90)
    client = FoodDeliveryClient(
        base_url=settings.food_delivery_api_base_url,
        timeout_seconds=timeout,
    )
    token = await _resolve_foody_token(tenant_id=tenant_id)
    months = _month_ranges(start, end)
    total_months = len(months)
    if total_months == 0:
        logger.info("Nenhum mes no intervalo informado.")
        return

    for idx, (seg_start, seg_end) in enumerate(months, start=1):
        label_a = seg_start.isoformat()
        label_b = seg_end.isoformat()
        api_n, upserted = await load_month_food_delivery(
            client=client,
            tenant_id=tenant_id,
            token=token,
            month_start=seg_start,
            month_end=seg_end,
        )
        if upserted != api_n:
            logger.info(
                "[mes %s/%s] Buscando %s -> %s... OK (%s linhas API, %s persistidas)",
                idx,
                total_months,
                label_a,
                label_b,
                api_n,
                upserted,
            )
        else:
            logger.info(
                "[mes %s/%s] Buscando %s -> %s... OK (%s entregas)",
                idx,
                total_months,
                label_a,
                label_b,
                upserted,
            )

        if idx < total_months:
            await asyncio.sleep(1.0)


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
        await load_food_delivery_historical(tenant_id=args.tenant_id, start=start, end=end)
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
    p.add_argument("--start-date", required=True, help="YYYY-MM-DD (inicio do periodo)")
    p.add_argument("--end-date", required=True, help="YYYY-MM-DD (fim do periodo)")
    p.add_argument("--tenant-id", required=True, help="UUID do tenant")
    return p.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = _parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
