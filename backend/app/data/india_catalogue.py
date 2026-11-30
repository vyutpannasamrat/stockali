"""Stage 3: Deterministic Indian Product Catalogue & Store Listing Generator."""
from __future__ import annotations

import argparse
import asyncio
import json
from decimal import Decimal

import numpy as np
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.data.india_config import DATASET_VERSION, ScaleConfig, det_uuid, get_scale_config, get_seed
from app.models.inventory import StoreProduct
from app.models.platform_v3 import PriceHistory, PriceRecord
from app.models.product import Product
from app.models.store import Store

# 15 Indian retail categories with realistic items, brands, pack sizes, base INR prices, and demand patterns
INDIAN_CATEGORY_TEMPLATES: dict[str, dict] = {
    "Rice & Grains": {
        "brands": ("India Gate", "Daawat", "Fortune", "24 Mantra", "Kohinoor"),
        "items": ("Sona Masoori Rice", "Aged Basmati Rice", "Kolam Rice", "Brown Basmati", "Poha Flakes", "Sabudana"),
        "packs": (("1kg", "kg", 85.0), ("5kg", "kg", 390.0), ("10kg", "kg", 760.0)),
        "pattern": "regular",
    },
    "Pulses & Lentils": {
        "brands": ("Tata Sampann", "24 Mantra", "Fortune", "Organic Tattva", "Pro Nature"),
        "items": ("Toor Dal", "Moong Dal", "Chana Dal", "Urad Dal", "Masoor Dal", "Kabuli Chana", "Rajma"),
        "packs": (("500g", "g", 78.0), ("1kg", "kg", 148.0), ("2kg", "kg", 285.0)),
        "pattern": "regular",
    },
    "Flour & Cooking Essentials": {
        "brands": ("Aashirvaad", "Pillsbury", "Fortune", "Tata Sampann", "Patanjali"),
        "items": ("Whole Wheat Atta", "Multigrain Atta", "Besan", "Sooji Rava", "Maida", "Iodized Salt", "Jaggery Powder"),
        "packs": (("500g", "g", 42.0), ("1kg", "kg", 64.0), ("5kg", "kg", 285.0)),
        "pattern": "fast",
    },
    "Dairy": {
        "brands": ("Amul", "Nandini", "Mother Dairy", "Heritage", "Milky Mist"),
        "items": ("Toned Milk", "Full Cream Milk", "Fresh Curd", "Paneer Block", "Salted Butter", "Pure Cow Ghee", "Buttermilk"),
        "packs": (("200g", "g", 92.0), ("500ml", "ml", 32.0), ("1L", "L", 64.0)),
        "pattern": "fast",
    },
    "Bakery": {
        "brands": ("Britannia", "Modern", "Harvest Gold", "English Oven", "Wibs"),
        "items": ("Whole Wheat Bread", "Milk Bread", "Pav Buns", "Butter Rusk", "Fruit Cake", "Multigrain Loaf"),
        "packs": (("200g", "g", 35.0), ("400g", "g", 52.0), ("600g", "g", 72.0)),
        "pattern": "fast",
    },
    "Fruits": {
        "brands": ("FreshFarm", "Deccan Harvest", "Kaveri Orchards", "Sahyadri", "Nilgiri Fresh"),
        "items": ("Yelakki Banana", "Shimla Apple", "Pomegranate", "Papaya", "Mosambi", "Guava", "Alphonso Mango"),
        "packs": (("500g", "g", 65.0), ("1kg", "kg", 125.0), ("6 pcs", "pcs", 80.0)),
        "pattern": "seasonal",
    },
    "Vegetables": {
        "brands": ("FreshFarm", "Kisan Direct", "GreenBasket", "Sahyadri", "Local Harvest"),
        "items": ("Red Onion", "Agra Potato", "Hybrid Tomato", "Lady Finger", "Green Chilli", "Coriander Bunch", "Carrot"),
        "packs": (("250g", "g", 22.0), ("500g", "g", 36.0), ("1kg", "kg", 58.0)),
        "pattern": "fast",
    },
    "Snacks": {
        "brands": ("Haldiram's", "Bikaji", "Lay's", "Parle", "Britannia"),
        "items": ("Aloo Bhujia", "Khatta Meetha", "Salted Peanuts", "Classic Salted Chips", "Marie Gold Biscuits", "Good Day Cashew"),
        "packs": (("100g", "g", 25.0), ("200g", "g", 55.0), ("400g", "g", 110.0)),
        "pattern": "regular",
    },
    "Beverages": {
        "brands": ("Tata Tea", "Red Label", "Bru", "Nescafe", "Paper Boat"),
        "items": ("Assam CTC Tea", "Filter Coffee", "Instant Coffee", "Aamras Drink", "Coconut Water", "Masala Chai Premix"),
        "packs": (("200ml", "ml", 30.0), ("250g", "g", 145.0), ("500g", "g", 275.0)),
        "pattern": "seasonal",
    },
    "Personal Care": {
        "brands": ("Dabur", "Himalaya", "Dove", "Santoor", "Biotique"),
        "items": ("Neem Face Wash", "Herbal Toothpaste", "Sandalwood Soap", "Coconut Hair Oil", "Aloe Moisturiser", "SPF 50 Gel"),
        "packs": (("100ml", "ml", 120.0), ("200ml", "ml", 215.0), ("4-pack", "pcs", 160.0)),
        "pattern": "regular",
    },
    "Household Cleaning": {
        "brands": ("Surf Excel", "Vim", "Lizol", "Harpic", "Ariel"),
        "items": ("Detergent Powder", "Liquid Dishwash", "Floor Disinfectant", "Toilet Cleaner", "Laundry Liquid", "Scrub Pad"),
        "packs": (("500ml", "ml", 115.0), ("1L", "L", 225.0), ("2kg", "kg", 310.0)),
        "pattern": "regular",
    },
    "Packaged Foods": {
        "brands": ("Maggi", "MTR", "Kissan", "Amul", "iD Fresh"),
        "items": ("2-Minute Noodles", "Rava Idli Mix", "Mixed Fruit Jam", "Tomato Ketchup", "Idli Dosa Batter", "Vermicelli"),
        "packs": (("200g", "g", 48.0), ("500g", "g", 115.0), ("1kg", "kg", 185.0)),
        "pattern": "regular",
    },
    "Spices": {
        "brands": ("MDH", "Everest", "Catch", "Tata Sampann", "Eastern"),
        "items": ("Turmeric Powder", "Kashmiri Chilli Powder", "Coriander Powder", "Garam Masala", "Sambar Powder", "Cumin Seeds"),
        "packs": (("100g", "g", 58.0), ("200g", "g", 108.0), ("500g", "g", 240.0)),
        "pattern": "intermittent",
    },
    "Cooking Oils": {
        "brands": ("Fortune", "Saffola", "Sundrop", "Dhara", "Idhayam"),
        "items": ("Sunflower Oil", "Gold Blend Oil", "Mustard Oil", "Groundnut Oil", "Gingelly Oil", "Rice Bran Oil"),
        "packs": (("500ml", "ml", 92.0), ("1L", "L", 168.0), ("5L", "L", 815.0)),
        "pattern": "regular",
    },
    "Other": {
        "brands": ("Eveready", "Duracell", "Philips", "Cello", "Milton"),
        "items": ("LED Bulb 9W", "AA Alkaline Cells", "Steel Water Bottle", "Lunch Box", "Extension Cord"),
        "packs": (("1 unit", "pcs", 140.0), ("4-pack", "pcs", 195.0), ("1L", "L", 499.0)),
        "pattern": "slow",
    },
}


async def generate_catalogue(session: AsyncSession, cfg: ScaleConfig, seed: int) -> dict:
    rng = np.random.default_rng(seed + 202)
    prod_rows = []
    categories = list(INDIAN_CATEGORY_TEMPLATES.keys())
    sku_counter = 0

    while len(prod_rows) < cfg.target_products:
        for cat in categories:
            spec = INDIAN_CATEGORY_TEMPLATES[cat]
            for item in spec["items"]:
                for brand in spec["brands"]:
                    for pack_label, unit_measure, base_price in spec["packs"]:
                        if len(prod_rows) >= cfg.target_products:
                            break
                        sku_counter += 1
                        sku = f"IND-{sku_counter:05d}"
                        name = f"{brand} {item} {pack_label}"
                        price = round(float(base_price * rng.uniform(0.92, 1.12)), 2)
                        cost = round(price * float(rng.uniform(0.65, 0.80)), 2)
                        prod_rows.append({
                            "id": det_uuid("product", sku),
                            "sku": sku,
                            "name": name[:155],
                            "category": cat,
                            "description": f"[SYNTHETIC] {name} ({cat})",
                            "unit_price": Decimal(f"{price:.2f}"),
                            "unit_cost": Decimal(f"{cost:.2f}"),
                            "demand_pattern": spec["pattern"],
                            "brand": brand,
                            "model_name": item,
                            "barcode": f"890900{sku_counter:07d}",
                            "pack_size": pack_label,
                            "unit_measure": unit_measure,
                            "alternate_names": f"{item}, {brand} {item}",
                            "is_synthetic": True,
                        })
                    if len(prod_rows) >= cfg.target_products:
                        break
                if len(prod_rows) >= cfg.target_products:
                    break
            if len(prod_rows) >= cfg.target_products:
                break

    for i in range(0, len(prod_rows), cfg.batch_size):
        await session.execute(pg_insert(Product).values(prod_rows[i : i + cfg.batch_size]).on_conflict_do_nothing())
    await session.commit()

    # Fetch Indian synthetic stores & products to build retailer-specific listings
    stores = (
        await session.execute(select(Store).where(Store.dataset_version == DATASET_VERSION).order_by(Store.name))
    ).scalars().all()
    if not stores:
        raise RuntimeError("No Indian synthetic stores found. Run india_stores first.")

    products = (
        await session.execute(select(Product).where(Product.sku.like("IND-%")).order_by(Product.sku))
    ).scalars().all()

    sp_rows, pr_rows, ph_rows = [], [], []
    min_l, max_l = cfg.listings_per_store

    for st in stores:
        n_list = min(len(products), int(rng.integers(min_l, max_l + 1)))
        # Supermarket carries more SKUs; specialized shops bias toward relevant categories
        chosen_idx = rng.choice(len(products), size=n_list, replace=False)
        store_price_mult = 0.97 if st.store_type == "supermarket" else 1.03 if st.store_type == "convenience" else 1.0

        for idx in chosen_idx:
            prod = products[int(idx)]
            var = float(rng.uniform(0.93, 1.09)) * store_price_mult
            sell_p = round(float(prod.unit_price) * var, 2)
            cost_p = float(prod.unit_cost)
            min_p = round(max(cost_p * 1.03, sell_p * 0.85), 2)
            disc = float(rng.choice([0.0, 0.0, 0.0, 5.0, 10.0]))
            sp_id = det_uuid("store_product", st.id, prod.id)
            sp_rows.append({
                "id": sp_id,
                "store_id": st.id,
                "product_id": prod.id,
                "current_stock": 0,  # populated by india_inventory from batches
                "reserved_stock": 0,
                "reorder_point": 12 if prod.demand_pattern == "fast" else 6,
                "safety_stock": 6 if prod.demand_pattern == "fast" else 3,
                "max_stock_level": 120 if prod.demand_pattern == "fast" else 60,
                "lead_time_days": 1 if prod.category in ("Dairy", "Bakery", "Vegetables", "Fruits") else 3,
                "pending_orders": 0,
                "is_active": True,
                "is_synthetic": True,
            })
            pr_rows.append({
                "id": det_uuid("price_record", st.id, prod.id),
                "store_id": st.id,
                "product_id": prod.id,
                "selling_price": Decimal(f"{sell_p:.2f}"),
                "purchase_cost": Decimal(f"{cost_p:.2f}"),
                "min_acceptable_price": Decimal(f"{min_p:.2f}"),
                "discount_pct": disc,
                "is_published": True,
            })
            ph_rows.append({
                "id": det_uuid("price_history", st.id, prod.id, "init"),
                "store_id": st.id,
                "product_id": prod.id,
                "selling_price": Decimal(f"{sell_p:.2f}"),
                "purchase_cost": Decimal(f"{cost_p:.2f}"),
                "discount_pct": disc,
                "changed_by": "india-ecosystem-seed",
            })

    for model, data in ((StoreProduct, sp_rows), (PriceRecord, pr_rows), (PriceHistory, ph_rows)):
        for i in range(0, len(data), cfg.batch_size):
            await session.execute(pg_insert(model).values(data[i : i + cfg.batch_size]).on_conflict_do_nothing())
    await session.commit()

    return {"products": len(prod_rows), "listings": len(sp_rows), "price_records": len(pr_rows)}


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Catalogue & Listings")
    parser.add_argument("--scale", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    seed = get_seed(args.seed)
    async with AsyncSessionLocal() as session:
        summary = await generate_catalogue(session, cfg, seed)
    print(json.dumps({"stage": "india_catalogue", "scale": cfg.scale, "seed": seed, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
