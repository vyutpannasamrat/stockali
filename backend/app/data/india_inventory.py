"""Stage 4: Deterministic Inventory Batches, Stock Movements & Reconciled StoreProduct Stock."""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.data.india_config import DATASET_VERSION, ScaleConfig, det_uuid, get_scale_config, get_seed
from app.models.inventory import StoreProduct
from app.models.platform_v3 import InventoryBatch, StockMovement
from app.models.product import Product
from app.models.store import Store

PERISHABLE_EXPIRY_DAYS = {
    "Dairy": 7,
    "Bakery": 5,
    "Fruits": 6,
    "Vegetables": 5,
}


async def generate_inventory(session: AsyncSession, cfg: ScaleConfig, seed: int) -> dict:
    rng = np.random.default_rng(seed + 303)
    today = date.today()

    listings = (
        await session.execute(
            select(StoreProduct, Product.category, Product.demand_pattern)
            .join(Store, StoreProduct.store_id == Store.id)
            .join(Product, StoreProduct.product_id == Product.id)
            .where(Store.dataset_version == DATASET_VERSION)
        )
    ).all()
    if not listings:
        raise RuntimeError("No Indian store listings found. Run india_catalogue first.")

    batch_rows, move_rows = [], []
    stock_updates: list[tuple[object, int]] = []
    min_b, max_b = cfg.batches_per_listing

    for sp, cat, pattern in listings:
        n_batches = int(rng.integers(min_b, max_b + 1))
        total_sellable = 0
        shelf_days = PERISHABLE_EXPIRY_DAYS.get(cat, 180)

        for b_idx in range(n_batches):
            received = today - timedelta(days=int(rng.integers(1, max(3, min(shelf_days, 20)))))
            expiry = received + timedelta(days=shelf_days)
            qty = int(rng.integers(15, 55)) if pattern == "fast" else int(rng.integers(6, 30))

            # ~5% small near-expiry or damaged/expired batch realism while keeping sellable >= 0
            if b_idx == n_batches - 1 and float(rng.random()) < 0.04 and shelf_days <= 14:
                status = "near_expiry"
                expiry = today + timedelta(days=1)
                total_sellable += qty
            else:
                status = "sellable"
                total_sellable += qty

            batch_id = det_uuid("inv_batch", sp.store_id, sp.product_id, b_idx)
            batch_rows.append({
                "id": batch_id,
                "store_id": sp.store_id,
                "product_id": sp.product_id,
                "batch_code": f"INB-{str(sp.store_id)[:6].upper()}-{b_idx + 1}",
                "quantity": qty,
                "received_date": received,
                "expiry_date": expiry,
                "best_before_date": expiry - timedelta(days=1) if shelf_days > 2 else expiry,
                "status": status,
                "is_synthetic": True,
            })
            move_rows.append({
                "id": det_uuid("stock_mv", batch_id, "received"),
                "store_id": sp.store_id,
                "product_id": sp.product_id,
                "batch_id": batch_id,
                "movement_type": "received",
                "quantity_delta": qty,
                "reason": "[SYNTHETIC] Opening batch receipt",
                "created_by": "india-ecosystem-seed",
            })

        stock_updates.append((sp.id, total_sellable))

    for model, data in ((InventoryBatch, batch_rows), (StockMovement, move_rows)):
        for i in range(0, len(data), cfg.batch_size):
            await session.execute(pg_insert(model).values(data[i : i + cfg.batch_size]).on_conflict_do_nothing())

    # Reconcile StoreProduct.current_stock in a single set-based SQL statement from sellable/near_expiry batches
    await session.execute(
        text(
            """
            UPDATE store_products sp
            SET current_stock = ib.tot, updated_at = now()
            FROM (
                SELECT store_id, product_id, COALESCE(SUM(quantity), 0)::integer AS tot
                FROM inventory_batches
                WHERE status IN ('sellable', 'near_expiry')
                GROUP BY store_id, product_id
            ) ib
            WHERE sp.store_id = ib.store_id
              AND sp.product_id = ib.product_id
              AND sp.current_stock = 0
              AND sp.reserved_stock = 0
            """
        )
    )
    await session.commit()

    return {"batches": len(batch_rows), "movements": len(move_rows), "listings_reconciled": len(stock_updates)}


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Inventory Batches")
    parser.add_argument("--scale", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    seed = get_seed(args.seed)
    async with AsyncSessionLocal() as session:
        summary = await generate_inventory(session, cfg, seed)
    print(json.dumps({"stage": "india_inventory", "scale": cfg.scale, "seed": seed, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
