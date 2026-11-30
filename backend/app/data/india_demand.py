"""Stage 6: Causally Consistent Indian Temporal Demand, Sales & F0-F3 Customer Event Generator."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.data.india_config import DATASET_VERSION, ScaleConfig, det_uuid, get_scale_config, get_seed
from app.models.customer_signal import CustomerEvent, RestockRequest
from app.models.inventory import InventorySnapshot, StoreProduct
from app.models.platform_v3 import PriceRecord
from app.models.product import Product
from app.models.store import Store
from app.models.sales import Sale

STORE_TYPE_SCALE = {
    "supermarket": 1.45,
    "mini_supermarket": 1.18,
    "kirana": 0.85,
    "general_provisions": 0.90,
    "fruit_vegetable": 1.10,
    "dairy_bakery": 1.15,
    "convenience": 0.95,
    "specialty_grocery": 0.80,
}

CATEGORY_PATTERN_BASE = {
    "Dairy": 4.2,
    "Bakery": 3.6,
    "Vegetables": 4.0,
    "Fruits": 2.8,
    "Flour & Cooking Essentials": 2.4,
    "Rice & Grains": 2.0,
    "Pulses & Lentils": 2.1,
    "Cooking Oils": 1.8,
    "Snacks": 2.5,
    "Beverages": 2.6,
    "Packaged Foods": 2.2,
    "Personal Care": 1.4,
    "Household Cleaning": 1.3,
    "Spices": 1.1,
    "Other": 0.7,
}


def _festival_and_seasonal_mult(d: date, category: str) -> float:
    """Realistic Indian seasonal & festival demand multipliers."""
    m = d.month
    mult = 1.0
    # Festive peak (Oct-Nov Diwali / Dussehra window)
    if (m == 10 and d.day >= 15) or (m == 11 and d.day <= 15):
        if category in ("Snacks", "Dairy", "Cooking Oils", "Rice & Grains", "Packaged Foods"):
            mult *= 1.35
    # Summer peak (Apr-Jun)
    if m in (4, 5, 6) and category in ("Beverages", "Fruits"):
        mult *= 1.28
    # Monsoon (Jul-Sep) slight bump on hot beverages & packaged foods
    if m in (7, 8, 9) and category in ("Beverages", "Packaged Foods", "Spices"):
        mult *= 1.12
    return mult


def _latent_demand(
    rng: np.random.Generator,
    d: date,
    day_idx: int,
    store_type: str,
    category: str,
    pattern: str,
    is_promo: bool,
) -> int:
    # Strictly Saturday (5) & Sunday (6) as weekend; Friday (4) is weekday
    dow = d.weekday()
    if dow in (5, 6):
        weekend_mult = 1.35 if store_type in ("supermarket", "mini_supermarket") else 1.18
    else:
        weekend_mult = 1.0

    # Mild monthly salary-week cycle (days 1-7)
    salary_week_mult = 1.14 if d.day <= 7 else 1.0
    store_mult = STORE_TYPE_SCALE.get(store_type, 1.0)
    fest_mult = _festival_and_seasonal_mult(d, category)
    promo_mult = 1.30 if is_promo else 1.0

    base = CATEGORY_PATTERN_BASE.get(category, 1.8)
    if pattern == "seasonal":
        base *= 1.0 + 0.25 * math.sin(2.0 * math.pi * day_idx / 180.0)
    elif pattern == "intermittent":
        if float(rng.random()) < 0.55:
            return 0
    elif pattern == "slow":
        if float(rng.random()) < 0.68:
            return 0

    lam = max(0.2, base * store_mult * weekend_mult * salary_week_mult * fest_mult * promo_mult)
    return int(rng.poisson(lam))


async def _flush(session: AsyncSession, model, rows: list[dict], batch_size: int) -> int:
    if not rows:
        return 0
    for i in range(0, len(rows), batch_size):
        await session.execute(pg_insert(model).values(rows[i : i + batch_size]).on_conflict_do_nothing())
    count = len(rows)
    rows.clear()
    return count


async def generate_demand(session: AsyncSession, cfg: ScaleConfig, seed: int) -> dict:
    rng = np.random.default_rng(seed + 505)
    today = date.today()
    start_date = today - timedelta(days=cfg.history_days)

    # Check if demand for this dataset_version already exists (safe idempotent skip)
    existing_sales = (
        await session.execute(
            select(func.count(Sale.id)).where(Sale.dataset_version == DATASET_VERSION)
        )
    ).scalar_one()
    if existing_sales > 0:
        return {
            "sales": 0,
            "snapshots": 0,
            "customer_events": 0,
            "restock_requests": 0,
            "skipped_existing": int(existing_sales),
        }

    # Load active Indian store listings (cap per store if needed to keep generation bounded & fast)
    rows = (
        await session.execute(
            select(
                StoreProduct.store_id,
                StoreProduct.product_id,
                Store.store_type,
                Product.category,
                Product.demand_pattern,
                PriceRecord.selling_price,
            )
            .join(Store, StoreProduct.store_id == Store.id)
            .join(Product, StoreProduct.product_id == Product.id)
            .outerjoin(
                PriceRecord,
                (PriceRecord.store_id == StoreProduct.store_id) & (PriceRecord.product_id == StoreProduct.product_id),
            )
            .where(Store.dataset_version == DATASET_VERSION)
        )
    ).all()
    if not rows:
        raise RuntimeError("No Indian store listings found. Run india_catalogue first.")

    # Select up to 4 representative SKUs per store for dense 90-180d temporal series (~560*4*180 <= ~200k sales)
    by_store: dict = {}
    for r in rows:
        by_store.setdefault(r[0], []).append(r)

    tracked_series = []
    for sid, items in by_store.items():
        n_pick = min(len(items), 4 if cfg.scale == "large" else 5)
        idxs = rng.choice(len(items), size=n_pick, replace=False)
        for i in idxs:
            tracked_series.append(items[int(i)])

    sales_buf, snap_buf, ev_buf, rr_buf = [], [], [], []
    totals = {"sales": 0, "snapshots": 0, "customer_events": 0, "restock_requests": 0}

    for sid, pid, stype, cat, pattern, price in tracked_series:
        unit_price = float(price or 85.0)
        stock = int(rng.integers(25, 65))
        reorder_pt = 12 if pattern == "fast" else 6
        pending_restock_day: int | None = None

        for day_idx in range(cfg.history_days):
            cur_date = start_date + timedelta(days=day_idx)
            if pending_restock_day is not None and day_idx >= pending_restock_day:
                stock += int(rng.integers(30, 65))
                pending_restock_day = None

            is_promo = (day_idx % 21) in (5, 6)
            latent = _latent_demand(rng, cur_date, day_idx, stype, cat, pattern, is_promo)
            sold = min(latent, stock)
            unmet = max(0, latent - stock)
            stock -= sold
            is_oos = stock == 0

            # Causal replenishment triggered when below reorder point
            if stock <= reorder_pt and pending_restock_day is None:
                pending_restock_day = day_idx + int(rng.integers(1, 4))

            if sold > 0:
                tx_id = det_uuid("tx", sid, cur_date.isoformat())
                eff_price = round(unit_price * (0.90 if is_promo else 1.0), 2)
                sales_buf.append({
                    "id": det_uuid("sale", sid, pid, cur_date.isoformat()),
                    "store_id": sid,
                    "product_id": pid,
                    "sale_date": cur_date,
                    "units_sold": sold,
                    "revenue": Decimal(f"{sold * eff_price:.2f}"),
                    "price": Decimal(f"{eff_price:.2f}"),
                    "is_promo": is_promo,
                    "is_synthetic": True,
                    "transaction_id": tx_id,
                    "dataset_version": DATASET_VERSION,
                })

            snap_buf.append({
                "id": det_uuid("inv_snap", sid, pid, cur_date.isoformat()),
                "store_id": sid,
                "product_id": pid,
                "snapshot_date": cur_date,
                "closing_stock": stock,
                "stock_out_flag": is_oos,
                "is_synthetic": True,
            })

            # F1 general activity (views / searches) — never counted as sales
            n_f1 = int(rng.integers(0, max(2, cfg.events_per_day_per_store)))
            for e_i in range(n_f1):
                etype = "view" if e_i % 2 == 0 else "search"
                ev_buf.append({
                    "id": det_uuid("ev", sid, pid, cur_date.isoformat(), etype, e_i),
                    "store_id": sid,
                    "product_id": pid,
                    "user_id": None,
                    "session_id": f"ind_sess_{str(sid)[:6]}_{day_idx}_{e_i}",
                    "event_type": etype,
                    "event_date": cur_date,
                    "is_bot_suspected": False,
                    "is_deduplicated": True,
                    "is_synthetic": True,
                })

            # F2 & F3 causal unmet-demand signals when stockout or unmet demand occurs
            if is_oos or unmet > 0:
                ev_buf.append({
                    "id": det_uuid("ev", sid, pid, cur_date.isoformat(), "oos_search", 0),
                    "store_id": sid,
                    "product_id": pid,
                    "user_id": None,
                    "session_id": f"ind_oos_{str(sid)[:6]}_{day_idx}",
                    "event_type": "oos_search",
                    "event_date": cur_date,
                    "is_bot_suspected": False,
                    "is_deduplicated": True,
                    "is_synthetic": True,
                })
                if float(rng.random()) < 0.45:
                    ev_buf.append({
                        "id": det_uuid("ev", sid, pid, cur_date.isoformat(), "notify_me", 0),
                        "store_id": sid,
                        "product_id": pid,
                        "user_id": None,
                        "session_id": f"ind_not_{str(sid)[:6]}_{day_idx}",
                        "event_type": "notify_me",
                        "event_date": cur_date,
                        "is_bot_suspected": False,
                        "is_deduplicated": True,
                        "is_synthetic": True,
                    })
                    rr_buf.append({
                        "id": det_uuid("rr", sid, pid, cur_date.isoformat()),
                        "store_id": sid,
                        "product_id": pid,
                        "user_id": None,
                        "session_id": f"ind_not_{str(sid)[:6]}_{day_idx}",
                        "status": "fulfilled" if pending_restock_day is not None else "open",
                        "is_synthetic": True,
                    })
                if float(rng.random()) < 0.25:
                    ev_buf.append({
                        "id": det_uuid("ev", sid, pid, cur_date.isoformat(), "unavailable_pickup", 0),
                        "store_id": sid,
                        "product_id": pid,
                        "user_id": None,
                        "session_id": f"ind_upk_{str(sid)[:6]}_{day_idx}",
                        "event_type": "unavailable_pickup",
                        "event_date": cur_date,
                        "is_bot_suspected": False,
                        "is_deduplicated": True,
                        "is_synthetic": True,
                    })

            if len(sales_buf) >= cfg.batch_size:
                totals["sales"] += await _flush(session, Sale, sales_buf, cfg.batch_size)
            if len(snap_buf) >= cfg.batch_size:
                totals["snapshots"] += await _flush(session, InventorySnapshot, snap_buf, cfg.batch_size)
            if len(ev_buf) >= cfg.batch_size:
                totals["customer_events"] += await _flush(session, CustomerEvent, ev_buf, cfg.batch_size)
            if len(rr_buf) >= cfg.batch_size:
                totals["restock_requests"] += await _flush(session, RestockRequest, rr_buf, cfg.batch_size)

    totals["sales"] += await _flush(session, Sale, sales_buf, cfg.batch_size)
    totals["snapshots"] += await _flush(session, InventorySnapshot, snap_buf, cfg.batch_size)
    totals["customer_events"] += await _flush(session, CustomerEvent, ev_buf, cfg.batch_size)
    totals["restock_requests"] += await _flush(session, RestockRequest, rr_buf, cfg.batch_size)
    await session.commit()
    return totals


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Temporal Demand & F0-F3 Events")
    parser.add_argument("--scale", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    seed = get_seed(args.seed)
    async with AsyncSessionLocal() as session:
        summary = await generate_demand(session, cfg, seed)
    print(json.dumps({"stage": "india_demand", "scale": cfg.scale, "seed": seed, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
