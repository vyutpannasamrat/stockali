"""Idempotent V3 Platform Seed: populates B2C, B2B, Shared & Admin tables from existing 6 stores + 22 products."""
from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models import Product, Store, StoreProduct, User
from app.models.platform_v3 import (
    AuditLog,
    CustomerProfile,
    CustomRestockCategory,
    DiscountRecommendation,
    InventoryBatch,
    Notification,
    PickupRequest,
    PickupRequestItem,
    PlatformSetting,
    PriceRecord,
    RestockRecord,
    ShoppingList,
    ShoppingListItem,
    StockMovement,
    StoreHighlight,
    StoreStaff,
    StoreVerification,
    SupportRequest,
)


async def seed_v3_platform() -> dict:
    async with AsyncSessionLocal() as db:
        stores = (await db.execute(select(Store))).scalars().all()
        products = (await db.execute(select(Product))).scalars().all()
        users = (await db.execute(select(User))).scalars().all()

        # 1. Enrich products with brand, model, barcode, pack_size, unit_measure, alternate_names
        for idx, p in enumerate(products):
            if not p.brand:
                words = p.name.split()
                p.brand = words[0] if words else "Stockali"
                p.model_name = f"STK-{p.sku}"
                p.barcode = f"890100{100000 + idx}"
                p.pack_size = "1 unit" if "Charger" in p.name or "Cable" in p.name or "Plug" in p.name else "Standard Pack"
                p.unit_measure = "1L" if "1L" in p.name else ("500ml" if "500ml" in p.name else "1pc")
                p.alternate_names = f"{p.category} {p.name}, {p.brand} {p.category}"

        # 2. Customer profile for customer1
        cust_users = [u for u in users if u.role == "customer"]
        for cu in cust_users:
            existing = (await db.execute(select(CustomerProfile).where(CustomerProfile.user_id == cu.id))).scalar_one_or_none()
            if not existing:
                db.add(
                    CustomerProfile(
                        user_id=cu.id,
                        preferred_language="en",
                        phone="+91-98800-11223",
                        email=f"{cu.username}@stockali.demo",
                        phone_verified=True,
                        email_verified=True,
                        search_radius_km=12.0,
                        default_lat=12.9716,
                        default_lon=77.5946,
                        saved_locations_json=json.dumps([
                            {"label": "Home", "lat": 12.9716, "lon": 77.5946, "address": "Indiranagar, Bengaluru"},
                            {"label": "Work", "lat": 12.9352, "lon": 77.6245, "address": "Koramangala, Bengaluru"},
                        ]),
                        saved_product_ids_json=json.dumps([str(p.id) for p in products[:3]]),
                    )
                )

        # 3. Store verifications & staff
        for s_idx, st in enumerate(stores):
            sv = (await db.execute(select(StoreVerification).where(StoreVerification.store_id == st.id))).scalar_one_or_none()
            if not sv:
                db.add(
                    StoreVerification(
                        store_id=st.id,
                        business_category="Groceries, Dairy & Daily Essentials" if s_idx % 2 == 0 else "Supermarket & Electronics",
                        opening_hours="07:30 - 22:30",
                        contact_phone=f"+91-80-4100-100{s_idx}",
                        pickup_supported=True,
                        pickup_policies="Pay directly at shop counter on pickup. Reservations held 4 hours.",
                        status="verified",
                        verification_badge_note="GST Registration & FSSAI/Trade License verified (Demo).",
                        documents_json=json.dumps([
                            {"doc_type": "GST_CERTIFICATE", "doc_ref": f"29ABCDE123{s_idx}F1Z5", "verified": True},
                            {"doc_type": "SHOP_ACT_LICENSE", "doc_ref": f"BLR-SHOP-2026-0{s_idx+1}", "verified": True},
                        ]),
                        history_json=json.dumps([{"action": "verified", "by": "admin1", "date": str(date.today())}]),
                    )
                )
            staff_cnt = (await db.execute(select(func.count(StoreStaff.id)).where(StoreStaff.store_id == st.id))).scalar_one()
            if staff_cnt == 0:
                db.add(
                    StoreStaff(
                        store_id=st.id,
                        staff_name=f"{st.name.split()[0]} Manager",
                        staff_email=f"manager.{s_idx+1}@stockali.demo",
                        role="store_manager",
                        permissions_json=json.dumps(["inventory", "pricing", "pickups", "batches"]),
                    )
                )

        # 4. Batches, Stock Movements, Price Records, Discount Recommendations & Store Highlights
        batch_cnt = (await db.execute(select(func.count(InventoryBatch.id)))).scalar_one()
        if batch_cnt == 0 and stores and products:
            today = date.today()
            sps = (await db.execute(select(StoreProduct).limit(30))).scalars().all()
            prod_map = {p.id: p for p in products}
            for i, sp in enumerate(sps):
                prod = prod_map.get(sp.product_id)
                if not prod:
                    continue
                exp_days = 3 if i % 6 == 0 else (-2 if i % 11 == 0 else 45)
                b_status = "expired" if exp_days < 0 else ("near_expiry" if exp_days <= 7 else "sellable")
                db.add(
                    InventoryBatch(
                        store_id=sp.store_id,
                        product_id=sp.product_id,
                        batch_code=f"LOT-{today.strftime('%y%m')}-{100+i}",
                        quantity=max(2, sp.current_stock),
                        received_date=today - timedelta(days=15),
                        expiry_date=today + timedelta(days=exp_days),
                        best_before_date=today + timedelta(days=exp_days + 2),
                        status=b_status,
                        is_synthetic=True,
                    )
                )
                db.add(
                    StockMovement(
                        store_id=sp.store_id,
                        product_id=sp.product_id,
                        movement_type="received",
                        quantity_delta=max(5, sp.current_stock),
                        reason="Initial V3 batch replenishment [SYNTHETIC]",
                        created_by="retailer1",
                    )
                )
                db.add(
                    PriceRecord(
                        store_id=sp.store_id,
                        product_id=sp.product_id,
                        selling_price=prod.unit_price,
                        purchase_cost=prod.unit_cost,
                        min_acceptable_price=round(prod.unit_cost * Decimal("1.08"), 2),
                        discount_pct=10.0 if b_status == "near_expiry" else 0.0,
                        is_published=True,
                    )
                )
                if b_status == "near_expiry":
                    disc_price = float(prod.unit_price) * 0.85
                    margin_pct = ((disc_price - float(prod.unit_cost)) / disc_price) * 100.0
                    db.add(
                        DiscountRecommendation(
                            store_id=sp.store_id,
                            product_id=sp.product_id,
                            current_price=prod.unit_price,
                            purchase_cost=prod.unit_cost,
                            recommended_discount_pct=15.0,
                            expected_revenue=round(disc_price * max(1, sp.current_stock), 2),
                            expected_margin_pct=round(margin_pct, 1),
                            decision_action="discount",
                            reasoning=f"Batch expires in {exp_days} days; 15% clearance discount preserves {margin_pct:.1f}% margin above cost.",
                            status="pending",
                            is_published=False,
                        )
                    )

        # 5. Custom Restock Categories & Restock Records
        cat_cnt = (await db.execute(select(func.count(CustomRestockCategory.id)))).scalar_one()
        if cat_cnt == 0 and stores and products:
            st0 = stores[0]
            for cname, days, sup, lt in [
                ("Dairy & Chilled", 5, "Nandini & Local Dairy Co.", 1),
                ("Frequent Restock", 7, "Metro Cash & Carry", 2),
                ("Special Restock", 14, "Artisan Foods Supply", 4),
                ("Electronics & Accessories", 30, "TechDistro India", 5),
            ]:
                db.add(
                    CustomRestockCategory(
                        store_id=st0.id,
                        name=cname,
                        preferred_interval_days=days,
                        supplier_name=sup,
                        supplier_lead_time_days=lt,
                        assigned_product_ids_json=json.dumps([str(p.id) for p in products[:4]]),
                    )
                )
            for p in products[:4]:
                db.add(
                    RestockRecord(
                        store_id=st0.id,
                        product_id=p.id,
                        ordered_qty=24,
                        planned_restock_date=date.today() - timedelta(days=2),
                        actual_restock_date=date.today(),
                        supplier_confirmed=True,
                        decision="accepted",
                        outcome_notes="Delivered on schedule (+2d vs initial estimate).",
                    )
                )

        # 6. Store Highlights
        hl_cnt = (await db.execute(select(func.count(StoreHighlight.id)))).scalar_one()
        if hl_cnt == 0 and stores and products:
            for idx, p in enumerate(products[:4]):
                db.add(
                    StoreHighlight(
                        store_id=stores[idx % len(stores)].id,
                        product_id=p.id,
                        highlight_type=["high_interest", "low_price", "uncommon_availability", "fast_moving"][idx],
                        reason="Data-driven highlight from demand signals & store price coverage [SYNTHETIC].",
                        is_sponsored=False,
                        is_pinned=(idx == 0),
                        status="approved" if idx < 2 else "suggested",
                    )
                )

        # 7. Shopping List & Pickup Request + Notifications + Support + Settings + Audit
        pk_cnt = (await db.execute(select(func.count(PickupRequest.id)))).scalar_one()
        if pk_cnt == 0 and cust_users and stores and products:
            cu = cust_users[0]
            st0 = stores[0]
            p0, p1 = products[0], products[1]
            sl = ShoppingList(
                user_id=cu.id,
                store_id=st0.id,
                title="Evening Grocery Pickup",
                shopkeeper_notes="Please pack fresh batch if available.",
                allow_substitutions=True,
                status="submitted",
            )
            db.add(sl)
            await db.flush()
            db.add(ShoppingListItem(shopping_list_id=sl.id, product_id=p0.id, quantity=2, listed_price=p0.unit_price))
            db.add(ShoppingListItem(shopping_list_id=sl.id, product_id=p1.id, quantity=1, listed_price=p1.unit_price))

            est = p0.unit_price * 2 + p1.unit_price
            pr = PickupRequest(
                shopping_list_id=sl.id,
                user_id=cu.id,
                store_id=st0.id,
                status="ready",
                estimated_total=est,
                shopkeeper_notes="Packed and ready at counter #2. Pay at store.",
                payment_mode="pay_at_store",
                status_history_json=json.dumps([
                    {"status": "submitted", "at": str(date.today())},
                    {"status": "accepted", "at": str(date.today())},
                    {"status": "packing", "at": str(date.today())},
                    {"status": "ready", "at": str(date.today())},
                ]),
            )
            db.add(pr)
            await db.flush()
            db.add(PickupRequestItem(pickup_request_id=pr.id, product_id=p0.id, requested_qty=2, confirmed_qty=2, unit_price=p0.unit_price, item_status="confirmed"))
            db.add(PickupRequestItem(pickup_request_id=pr.id, product_id=p1.id, requested_qty=1, confirmed_qty=1, unit_price=p1.unit_price, item_status="confirmed"))

        notif_cnt = (await db.execute(select(func.count(Notification.id)))).scalar_one()
        if notif_cnt == 0 and cust_users:
            db.add(
                Notification(
                    user_id=cust_users[0].id,
                    target_role="customer",
                    category="pickup_ready",
                    title="Order Ready for Pickup [DEMO]",
                    message="Your Evening Grocery Pickup is ready at the store. Pay directly at the counter.",
                    is_demo=True,
                )
            )
            db.add(
                Notification(
                    user_id=None,
                    target_role="retailer",
                    category="near_expiry",
                    title="Near-Expiry Batch Alert [SYNTHETIC]",
                    message="Batches expiring within 7 days have pending discount recommendations.",
                    is_demo=True,
                )
            )

        sup_cnt = (await db.execute(select(func.count(SupportRequest.id)))).scalar_one()
        if sup_cnt == 0 and stores:
            db.add(
                SupportRequest(
                    reporter_username="customer1",
                    target_type="store",
                    target_id=str(stores[0].id),
                    subject="Stale stock timestamp inquiry",
                    description="Verify latest dairy stock count before evening pickup.",
                    status="open",
                )
            )

        set_cnt = (await db.execute(select(func.count(PlatformSetting.key)))).scalar_one()
        if set_cnt == 0:
            db.add(PlatformSetting(key="stale_inventory_hours", value_json=json.dumps({"hours": 48})))
            db.add(PlatformSetting(key="default_search_radius_km", value_json=json.dumps({"km": 10.0})))
            db.add(PlatformSetting(key="event_retention_days", value_json=json.dumps({"days": 90})))

        audit_cnt = (await db.execute(select(func.count(AuditLog.id)))).scalar_one()
        if audit_cnt == 0:
            db.add(
                AuditLog(
                    actor_username="admin1",
                    actor_role="admin",
                    action="seed_v3_platform",
                    target_type="platform",
                    target_id="stockali-v3",
                    details_json=json.dumps({"note": "Initial V3 complete platform seed"}),
                )
            )

        await db.commit()
        return {"status": "seeded_v3"}


if __name__ == "__main__":
    print(asyncio.run(seed_v3_platform()))
