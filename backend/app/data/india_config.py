"""Configuration, scale presets, and deterministic UUID provenance for the Indian Synthetic Retail Ecosystem."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass

GENERATOR_VERSION = "1.0.0"
DATASET_VERSION = "india-ecosystem-v1"
SYNTHETIC_SOURCE = "stockali-india-ecosystem"
STOCKALI_INDIA_NS = uuid.UUID("7a4e6c90-4f1a-4b2d-9c83-1029384756ab")


@dataclass(frozen=True)
class ScaleConfig:
    scale: str
    max_states: int
    max_localities: int
    target_stores: int
    target_products: int
    listings_per_store: tuple[int, int]
    batches_per_listing: tuple[int, int]
    target_customers: int
    history_days: int
    target_shopping_lists: int
    target_pickups: int
    events_per_day_per_store: int
    batch_size: int = 1500


SCALE_PRESETS: dict[str, ScaleConfig] = {
    "small": ScaleConfig(
        scale="small",
        max_states=3,
        max_localities=24,
        target_stores=50,
        target_products=150,
        listings_per_store=(20, 30),
        batches_per_listing=(1, 2),
        target_customers=250,
        history_days=90,
        target_shopping_lists=300,
        target_pickups=200,
        events_per_day_per_store=3,
        batch_size=1000,
    ),
    "medium": ScaleConfig(
        scale="medium",
        max_states=8,
        max_localities=200,
        target_stores=280,
        target_products=500,
        listings_per_store=(28, 40),
        batches_per_listing=(1, 2),
        target_customers=1500,
        history_days=120,
        target_shopping_lists=2500,
        target_pickups=2000,
        events_per_day_per_store=4,
        batch_size=2000,
    ),
    "large": ScaleConfig(
        scale="large",
        max_states=8,
        max_localities=180,
        target_stores=560,
        target_products=1100,
        listings_per_store=(38, 52),
        batches_per_listing=(1, 2),
        target_customers=5500,
        history_days=180,
        target_shopping_lists=10500,
        target_pickups=10000,
        events_per_day_per_store=3,
        batch_size=1500,
    ),
}


def get_scale_config(scale: str | None = None) -> ScaleConfig:
    chosen = (scale or os.getenv("STOCKALI_INDIA_SCALE", "medium")).strip().lower()
    if chosen not in SCALE_PRESETS:
        raise ValueError(f"Unsupported scale '{chosen}'. Choose from {sorted(SCALE_PRESETS)}")
    return SCALE_PRESETS[chosen]


def get_seed(seed: int | None = None) -> int:
    if seed is not None:
        return int(seed)
    return int(os.getenv("STOCKALI_INDIA_SEED", "42"))


def det_uuid(*parts: object) -> uuid.UUID:
    """Deterministic UUIDv5 from natural key parts so reruns are idempotent."""
    key = "|".join(str(p) for p in parts)
    return uuid.uuid5(STOCKALI_INDIA_NS, key)


def config_snapshot_json(cfg: ScaleConfig, seed: int) -> str:
    payload = asdict(cfg)
    payload["seed"] = seed
    payload["generator_version"] = GENERATOR_VERSION
    payload["dataset_version"] = DATASET_VERSION
    return json.dumps(payload, sort_keys=True)
