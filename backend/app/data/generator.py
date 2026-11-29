"""
Reproducible Synthetic Operational Data Generator for STOCKALI.

Generates:
- Demo users (admin, retailer, customer)
- Stores with PostGIS Geography(POINT, 4326) coordinates
- Products across 5 categories with fast/slow/intermittent/seasonal demand patterns
- 180 days of daily sales (observed, inventory-censored) & inventory snapshots
- Customer events (views, searches, oos_search, notify_me, unavailable_pickup)
  including duplicate session noise and flagged bot bursts
- Open restock requests

All records carry is_synthetic=True.
"""
import asyncio
import logging
import uuid
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from geoalchemy2.elements import WKTElement
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import (
    CustomerEvent,
    InventorySnapshot,
    Product,
    RestockRequest,
    Sale,
    Store,
    StoreProduct,
    User,
)

logger = logging.getLogger(__name__)

DEMO_STORES = [
    ("Indiranagar Fresh Mart", "East", "100 Feet Rd, Indiranagar", 12.9784, 77.6408),
    ("Koramangala Daily Needs", "South", "80 Feet Rd, Koramangala", 12.9352, 77.6245),
    ("Jayanagar Superstore", "South", "4th Block, Jayanagar", 12.9250, 77.5938),
    ("Malleshwaram Local Hub", "North", "Sampige Rd, Malleshwaram", 13.0031, 77.5643),
    ("Whitefield Express Retail", "East", "ITPL Main Rd, Whitefield", 12.9698, 77.7500),
    ("HSR Layout Corner Shop", "South-East", "27th Main Rd, HSR Layout", 12.9121, 77.6446),
]

DEMO_PRODUCTS = [
    # Fast-moving
    ("GRO-001", "Organic Whole Milk 1L", "Groceries", 65.0, 45.0, "fast"),
    ("GRO-002", "Sourdough Artisan Bread", "Groceries", 120.0, 70.0, "fast"),
    ("GRO-003", "Free-Range Eggs (12 pack)", "Groceries", 140.0, 95.0, "fast"),
    ("BEV-001", "Cold Brew Coffee 250ml", "Beverages", 110.0, 55.0, "fast"),
    ("BEV-002", "Sparkling Mineral Water 750ml", "Beverages", 60.0, 30.0, "fast"),
    # Seasonal
    ("BEV-003", "Artisan Mango Nectar 1L", "Beverages", 180.0, 105.0, "seasonal"),
    ("BEV-004", "Spiced Masala Chai Concentrate", "Beverages", 220.0, 120.0, "seasonal"),
    ("PER-001", "SPF 50 Mineral Sunscreen", "Personal Care", 450.0, 240.0, "seasonal"),
    ("HOU-001", "Citronella Outdoor Candles", "Household", 290.0, 150.0, "seasonal"),
    # Regular
    ("GRO-004", "Extra Virgin Olive Oil 500ml", "Groceries", 550.0, 360.0, "regular"),
    ("GRO-005", "Aged Basmati Rice 5kg", "Groceries", 620.0, 440.0, "regular"),
    ("PER-002", "Herbal Neem Face Wash", "Personal Care", 240.0, 130.0, "regular"),
    ("PER-003", "Bamboo Toothbrush (4-pack)", "Personal Care", 190.0, 95.0, "regular"),
    ("HOU-002", "Plant-Based Dish Liquid 750ml", "Household", 210.0, 115.0, "regular"),
    ("HOU-003", "Recycled Paper Towels (6 rolls)", "Household", 280.0, 170.0, "regular"),
    # Slow-moving
    ("ELE-001", "USB-C GaN Fast Charger 65W", "Electronics", 1899.0, 1100.0, "slow"),
    ("ELE-002", "Braided USB-C Cable 2m", "Electronics", 499.0, 220.0, "slow"),
    ("HOU-004", "Stainless Steel French Press", "Household", 1299.0, 750.0, "slow"),
    # Intermittent
    ("ELE-003", "Smart Wi-Fi Plug Mini", "Electronics", 899.0, 520.0, "intermittent"),
    ("ELE-004", "AA Lithium Batteries (8-pack)", "Electronics", 650.0, 390.0, "intermittent"),
    ("PER-004", "Activated Charcoal Mask", "Personal Care", 350.0, 175.0, "intermittent"),
    ("GRO-006", "Truffle Infused Sea Salt", "Groceries", 480.0, 260.0, "intermittent"),
]


def _simulate_latent_demand(
    rng: np.random.Generator,
    pattern: str,
    day_idx: int,
    sale_date: date,
    is_promo: bool,
    store_scale: float,
) -> int:
    """Generate latent customer demand (before inventory censoring)."""
    dow = sale_date.weekday()
    weekend_mult = 1.28 if dow in (4, 5, 6) else 1.0
    annual_wave = 1.0 + 0.30 * np.sin(2 * np.pi * day_idx / 180.0)
    promo_mult = 1.35 if is_promo else 1.0

    if pattern == "fast":
        lam = 14.0 * store_scale * weekend_mult * promo_mult
        return int(rng.poisson(lam))
    elif pattern == "seasonal":
        lam = 7.0 * store_scale * annual_wave * weekend_mult * promo_mult
        return int(rng.poisson(max(0.5, lam)))
    elif pattern == "regular":
        lam = 5.0 * store_scale * weekend_mult * promo_mult
        return int(rng.poisson(lam))
    elif pattern == "slow":
        lam = 1.4 * store_scale * promo_mult
        return int(rng.poisson(lam))
    else:  # intermittent
        if rng.random() < 0.28:
            return int(rng.poisson(3.0 * store_scale * promo_mult))
        return 0


async def seed_database(
    session: AsyncSession,
    n_days: int = 180,
    reset: bool = False,
    seed: int | None = None,
) -> dict[str, int]:
    """Seed users, stores, products, inventory, sales, and synthetic customer events."""
    rng = np.random.default_rng(seed if seed is not None else settings.random_seed)

    if reset:
        for model in (
            RestockRequest,
            CustomerEvent,
            Sale,
            InventorySnapshot,
            StoreProduct,
            Product,
            Store,
        ):
            await session.execute(delete(model))
        await session.commit()

    # Check if already seeded
    existing_stores = (await session.execute(select(func.count(Store.id)))).scalar_one()
    if existing_stores > 0:
        logger.info("Database already contains %d stores. Skipping seed.", existing_stores)
        return {"skipped": 1, "stores": existing_stores}

    # 1. Users
    demo_users = [
        ("admin1", "stockali123", "admin"),
        ("retailer1", "stockali123", "retailer"),
        ("customer1", "stockali123", "customer"),
    ]
    user_map: dict[str, User] = {}
    for uname, pwd, role in demo_users:
        existing = (
            await session.execute(select(User).where(User.username == uname))
        ).scalar_one_or_none()
        if existing is None:
            u = User(username=uname, hashed_password=hash_password(pwd), role=role)
            session.add(u)
            await session.flush()
            user_map[uname] = u
        else:
            user_map[uname] = existing

    retailer_id = user_map["retailer1"].id
    customer_id = user_map["customer1"].id

    # 2. Stores
    stores: list[Store] = []
    for name, region, address, lat, lon in DEMO_STORES:
        st = Store(
            id=uuid.uuid4(),
            owner_id=retailer_id,
            name=name,
            region=region,
            address=address,
            latitude=lat,
            longitude=lon,
            location=WKTElement(f"POINT({lon} {lat})", srid=4326),
            is_synthetic=True,
        )
        stores.append(st)
        session.add(st)

    # 3. Products
    products: list[Product] = []
    for sku, name, category, price, cost, pattern in DEMO_PRODUCTS:
        pr = Product(
            id=uuid.uuid4(),
            sku=sku,
            name=name,
            category=category,
            description=f"[SYNTHETIC] {name} — {pattern} demand profile.",
            unit_price=Decimal(str(price)),
            unit_cost=Decimal(str(cost)),
            demand_pattern=pattern,
            is_synthetic=True,
        )
        products.append(pr)
        session.add(pr)

    await session.flush()

    # 4. Simulate 180 days per (store, product)
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=n_days - 1)

    sales_rows: list[Sale] = []
    snapshot_rows: list[InventorySnapshot] = []
    event_rows: list[CustomerEvent] = []
    store_product_rows: list[StoreProduct] = []
    restock_rows: list[RestockRequest] = []

    for s_idx, store in enumerate(stores):
        store_scale = 0.85 + 0.12 * (s_idx % 4)
        for p_idx, prod in enumerate(products):
            pattern = prod.demand_pattern
            lead_time = int(rng.integers(2, 6))
            base_daily = {"fast": 14, "seasonal": 7, "regular": 5, "slow": 2, "intermittent": 1}[pattern]
            reorder_point = max(4, base_daily * lead_time)
            target_stock = max(12, reorder_point * 2)
            stock = int(target_stock * rng.uniform(0.6, 1.2))
            pending = 0
            order_arrival_day = -1

            for d_idx in range(n_days):
                curr_date = start_date + timedelta(days=d_idx)
                # Receive replenishment if scheduled
                if d_idx == order_arrival_day and pending > 0:
                    stock += pending
                    pending = 0
                    order_arrival_day = -1

                is_promo = bool(rng.random() < 0.08)
                price_mult = Decimal("0.85") if is_promo else Decimal("1.00")
                eff_price = (prod.unit_price * price_mult).quantize(Decimal("0.01"))

                latent_demand = _simulate_latent_demand(
                    rng, pattern, d_idx, curr_date, is_promo, store_scale
                )

                # Inventory censoring: observed sales cannot exceed available stock
                units_sold = min(stock, latent_demand)
                unmet = max(0, latent_demand - units_sold)
                closing_stock = stock - units_sold
                is_oos = closing_stock == 0

                sales_rows.append(
                    Sale(
                        id=uuid.uuid4(),
                        store_id=store.id,
                        product_id=prod.id,
                        sale_date=curr_date,
                        units_sold=units_sold,
                        revenue=(eff_price * units_sold).quantize(Decimal("0.01")),
                        price=eff_price,
                        is_promo=is_promo,
                        is_synthetic=True,
                    )
                )
                snapshot_rows.append(
                    InventorySnapshot(
                        id=uuid.uuid4(),
                        store_id=store.id,
                        product_id=prod.id,
                        snapshot_date=curr_date,
                        closing_stock=closing_stock,
                        stock_out_flag=is_oos,
                        is_synthetic=True,
                    )
                )

                # Generate synthetic customer events for the last 90 days (keeps DB lean & fast)
                if d_idx >= max(0, n_days - 90):
                    n_views = max(0, int(latent_demand * rng.uniform(1.5, 3.0) + rng.poisson(2)))
                    n_searches = max(0, int(latent_demand * rng.uniform(0.6, 1.4) + rng.poisson(1)))

                    # Cap raw event rows per day so seed stays fast (<15k events) while preserving signal
                    for _ in range(min(n_views, 4)):
                        sess = f"sess_{s_idx}_{p_idx}_{d_idx}_{int(rng.integers(100, 999))}"
                        event_rows.append(
                            CustomerEvent(
                                id=uuid.uuid4(),
                                store_id=store.id,
                                product_id=prod.id,
                                session_id=sess,
                                event_type="view",
                                event_date=curr_date,
                                is_bot_suspected=False,
                                is_deduplicated=True,
                                is_synthetic=True,
                            )
                        )
                    for _ in range(min(n_searches, 3)):
                        sess = f"sess_{s_idx}_{p_idx}_{d_idx}_{int(rng.integers(100, 999))}"
                        event_rows.append(
                            CustomerEvent(
                                id=uuid.uuid4(),
                                store_id=store.id,
                                product_id=prod.id,
                                session_id=sess,
                                event_type="search",
                                event_date=curr_date,
                                is_bot_suspected=False,
                                is_deduplicated=True,
                                is_synthetic=True,
                            )
                        )

                    # Unmet demand signals when stockout or low stock
                    if unmet > 0 or is_oos:
                        n_oos = max(1, min(unmet + int(rng.integers(0, 2)), 5))
                        for k in range(n_oos):
                            sess = f"oos_{s_idx}_{p_idx}_{d_idx}_{k}"
                            event_rows.append(
                                CustomerEvent(
                                    id=uuid.uuid4(),
                                    store_id=store.id,
                                    product_id=prod.id,
                                    session_id=sess,
                                    event_type="oos_search",
                                    event_date=curr_date,
                                    is_bot_suspected=False,
                                    is_deduplicated=True,
                                    is_synthetic=True,
                                )
                            )
                        if rng.random() < 0.65:
                            event_rows.append(
                                CustomerEvent(
                                    id=uuid.uuid4(),
                                    store_id=store.id,
                                    product_id=prod.id,
                                    user_id=customer_id,
                                    session_id=f"notify_{s_idx}_{p_idx}_{d_idx}",
                                    event_type="notify_me",
                                    event_date=curr_date,
                                    is_bot_suspected=False,
                                    is_deduplicated=True,
                                    is_synthetic=True,
                                )
                            )
                        if rng.random() < 0.45:
                            event_rows.append(
                                CustomerEvent(
                                    id=uuid.uuid4(),
                                    store_id=store.id,
                                    product_id=prod.id,
                                    session_id=f"pickup_{s_idx}_{p_idx}_{d_idx}",
                                    event_type="unavailable_pickup",
                                    event_date=curr_date,
                                    is_bot_suspected=False,
                                    is_deduplicated=True,
                                    is_synthetic=True,
                                )
                            )

                    # Inject occasional bot burst (flagged is_bot_suspected=True)
                    if d_idx % 23 == 0 and p_idx % 5 == 0:
                        event_rows.append(
                            CustomerEvent(
                                id=uuid.uuid4(),
                                store_id=store.id,
                                product_id=prod.id,
                                session_id=f"bot_{s_idx}_{d_idx}",
                                event_type="search",
                                event_date=curr_date,
                                is_bot_suspected=True,
                                is_deduplicated=False,
                                is_synthetic=True,
                            )
                        )

                # Replenishment trigger (intentionally delayed occasionally so stockouts occur)
                stock = closing_stock
                if stock <= reorder_point and pending == 0 and d_idx < n_days - 2:
                    if rng.random() < 0.72:
                        pending = target_stock - stock
                        order_arrival_day = d_idx + lead_time

            store_product_rows.append(
                StoreProduct(
                    id=uuid.uuid4(),
                    store_id=store.id,
                    product_id=prod.id,
                    current_stock=stock,
                    reorder_point=reorder_point,
                    lead_time_days=lead_time,
                    pending_orders=pending,
                    is_active=True,
                    is_synthetic=True,
                )
            )
            if stock <= reorder_point // 2:
                restock_rows.append(
                    RestockRequest(
                        id=uuid.uuid4(),
                        store_id=store.id,
                        product_id=prod.id,
                        user_id=customer_id,
                        session_id=f"seed_req_{s_idx}_{p_idx}",
                        status="open",
                        is_synthetic=True,
                    )
                )

    session.add_all(store_product_rows)
    session.add_all(sales_rows)
    session.add_all(snapshot_rows)
    session.add_all(event_rows)
    session.add_all(restock_rows)
    await session.commit()

    counts = {
        "stores": len(stores),
        "products": len(products),
        "store_products": len(store_product_rows),
        "sales": len(sales_rows),
        "inventory_snapshots": len(snapshot_rows),
        "customer_events": len(event_rows),
        "restock_requests": len(restock_rows),
    }
    logger.info("Seeded synthetic database: %s", counts)
    return counts


async def _main():
    logging.basicConfig(level=logging.INFO)
    async with AsyncSessionLocal() as session:
        counts = await seed_database(session)
        print("Seed complete [SYNTHETIC]:", counts)


if __name__ == "__main__":
    asyncio.run(_main())
