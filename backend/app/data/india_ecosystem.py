"""Orchestrator: Generate the complete Indian Synthetic Retail Ecosystem & record provenance."""
from __future__ import annotations

import argparse
import asyncio
import json

from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.database import AsyncSessionLocal
from app.data.india_catalogue import generate_catalogue
from app.data.india_config import (
    DATASET_VERSION,
    GENERATOR_VERSION,
    SYNTHETIC_SOURCE,
    config_snapshot_json,
    det_uuid,
    get_scale_config,
    get_seed,
)
from app.data.india_demand import generate_demand
from app.data.india_geography import generate_geography
from app.data.india_inventory import generate_inventory
from app.data.india_stores import generate_stores
from app.data.india_transactions import generate_transactions
from app.models.geography import SyntheticDatasetRun


async def run_ecosystem(scale: str | None = None, seed: int | None = None) -> dict:
    cfg = get_scale_config(scale)
    resolved_seed = get_seed(seed)

    async with AsyncSessionLocal() as session:
        geo = await generate_geography(session, cfg)
        stores = await generate_stores(session, cfg, resolved_seed)
        cat = await generate_catalogue(session, cfg, resolved_seed)
        inv = await generate_inventory(session, cfg, resolved_seed)
        tx = await generate_transactions(session, cfg, resolved_seed)
        demand = await generate_demand(session, cfg, resolved_seed)

        summary = {
            "scale": cfg.scale,
            "seed": resolved_seed,
            "dataset_version": DATASET_VERSION,
            "generator_version": GENERATOR_VERSION,
            "geography": geo,
            "stores": stores,
            "catalogue": cat,
            "inventory": inv,
            "transactions": tx,
            "demand": demand,
        }
        dataset_id = f"{DATASET_VERSION}-{cfg.scale}-s{resolved_seed}"
        await session.execute(
            pg_insert(SyntheticDatasetRun)
            .values(
                id=det_uuid("dataset_run", dataset_id),
                dataset_id=dataset_id,
                generator_version=GENERATOR_VERSION,
                dataset_version=DATASET_VERSION,
                scale=cfg.scale,
                random_seed=resolved_seed,
                config_json=config_snapshot_json(cfg, resolved_seed),
                summary_json=json.dumps(summary),
                synthetic_source=SYNTHETIC_SOURCE,
            )
            .on_conflict_do_nothing()
        )
        await session.commit()
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Synthetic Retail Ecosystem")
    parser.add_argument("--scale", default=None, help="small | medium | large")
    parser.add_argument("--seed", type=int, default=None, help="Deterministic random seed")
    args = parser.parse_args()
    res = asyncio.run(run_ecosystem(scale=args.scale, seed=args.seed))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
