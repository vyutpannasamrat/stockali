"""B2C Customer Portal API: Profile, Store Profile, Shopping Lists, Pickup Lifecycle, Trends, Highlights & Notifications."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    CustomerEvent,
    Product,
    RestockRequest,
    Store,
    StoreProduct,
    User,
)
from app.models.platform_v3 import (
    AuditLog,
    CustomerProfile,
    Notification,
    PickupRequest,
    PickupRequestItem,
    PriceRecord,
    ShoppingList,
    ShoppingListItem,
    StoreHighlight,
    StoreVerification,
    SupportRequest,
)
from app.streaming.outbox import enqueue_outbox_event, flush_outbox
from app.streaming.pipeline import PICKUP_TOPIC

router = APIRouter()


class ProfileUpdate(BaseModel):
    preferred_language: str | None = None
    phone: str | None = None
    email: str | None = None
    search_radius_km: float | None = Field(default=None, gt=0, le=100)
    default_lat: float | None = None
    default_lon: float | None = None
    saved_locations: list[dict[str, Any]] | None = None
    saved_product_ids: list[str] | None = None
    notification_prefs: dict[str, Any] | None = None
    privacy_settings: dict[str, Any] | None = None


class ContactVerifyBody(BaseModel):
    channel: str = Field(pattern="^(phone|email)$")
    target: str
    demo_otp: str = "123456"


class ShoppingListItemIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=100)
    acceptable_substitution: str | None = None


class ShoppingListCreate(BaseModel):
    store_id: uuid.UUID
    title: str = "Store Pickup List"
    shopkeeper_notes: str | None = None
    allow_substitutions: bool = True
    items: list[ShoppingListItemIn] = Field(min_length=1)


class SubstitutionResponseBody(BaseModel):
    item_id: uuid.UUID
    accept: bool


async def _get_or_create_profile(db: AsyncSession, user: User) -> CustomerProfile:
    prof = (await db.execute(select(CustomerProfile).where(CustomerProfile.user_id == user.id))).scalar_one_or_none()
    if not prof:
        prof = CustomerProfile(user_id=user.id, email=f"{user.username}@stockali.demo")
        db.add(prof)
        await db.flush()
    return prof


@router.get("/profile")
async def get_customer_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    prof = await _get_or_create_profile(db, current_user)
    await db.commit()
    return {
        "username": current_user.username,
        "role": current_user.role,
        "preferred_language": prof.preferred_language,
        "phone": prof.phone,
        "email": prof.email,
        "phone_verified": prof.phone_verified,
        "email_verified": prof.email_verified,
        "search_radius_km": prof.search_radius_km,
        "default_lat": prof.default_lat,
        "default_lon": prof.default_lon,
        "saved_locations": json.loads(prof.saved_locations_json or "[]"),
        "saved_product_ids": json.loads(prof.saved_product_ids_json or "[]"),
        "notification_prefs": json.loads(prof.notification_prefs_json or "{}"),
        "privacy_settings": json.loads(prof.privacy_settings_json or "{}"),
    }


@router.put("/profile")
async def update_customer_profile(
    body: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    prof = await _get_or_create_profile(db, current_user)
    if body.preferred_language is not None:
        prof.preferred_language = body.preferred_language
    if body.phone is not None:
        prof.phone = body.phone
    if body.email is not None:
        prof.email = body.email
    if body.search_radius_km is not None:
        prof.search_radius_km = body.search_radius_km
    if body.default_lat is not None:
        prof.default_lat = body.default_lat
    if body.default_lon is not None:
        prof.default_lon = body.default_lon
    if body.saved_locations is not None:
        prof.saved_locations_json = json.dumps(body.saved_locations)
    if body.saved_product_ids is not None:
        prof.saved_product_ids_json = json.dumps(body.saved_product_ids)
    if body.notification_prefs is not None:
        prof.notification_prefs_json = json.dumps(body.notification_prefs)
    if body.privacy_settings is not None:
        prof.privacy_settings_json = json.dumps(body.privacy_settings)
    await db.commit()
    return {"status": "updated"}


@router.post("/verify-contact")
async def demo_verify_contact(
    body: ContactVerifyBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """[DEMONSTRATION] Simulated OTP verification for phone/email when SMS/SMTP providers are offline."""
    if body.demo_otp != "123456":
        raise HTTPException(status_code=400, detail="Invalid demonstration OTP (use '123456' in demo mode).")
    prof = await _get_or_create_profile(db, current_user)
    if body.channel == "phone":
        prof.phone = body.target
        prof.phone_verified = True
    else:
        prof.email = body.target
        prof.email_verified = True
    await db.commit()
    return {
        "status": "verified",
        "mode": "DEMONSTRATION",
        "channel": body.channel,
        "note": "Simulated OTP verification (no external SMS/email sent).",
    }


@router.get("/stores/{store_id}/profile")
async def get_public_store_profile(store_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    store = (await db.execute(select(Store).where(Store.id == store_id))).scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    sv = (await db.execute(select(StoreVerification).where(StoreVerification.store_id == store_id))).scalar_one_or_none()
    stale_cutoff = datetime.now(timezone.utc) - timedelta(hours=48)

    listings = (
        await db.execute(
            select(StoreProduct, Product)
            .join(Product, StoreProduct.product_id == Product.id)
            .where(StoreProduct.store_id == store_id)
            .order_by(Product.category, Product.name)
        )
    ).all()
    pr_rows = (await db.execute(select(PriceRecord).where(PriceRecord.store_id == store_id))).scalars().all()
    pr_map = {pr.product_id: pr for pr in pr_rows}

    hls = (
        await db.execute(
            select(StoreHighlight, Product)
            .join(Product, StoreHighlight.product_id == Product.id)
            .where(StoreHighlight.store_id == store_id, StoreHighlight.status == "approved")
        )
    ).all()

    return {
        "store": {
            "id": str(store.id),
            "name": store.name,
            "region": store.region,
            "address": store.address,
            "latitude": store.latitude,
            "longitude": store.longitude,
            "business_category": sv.business_category if sv else "Groceries & Kirana",
            "opening_hours": sv.opening_hours if sv else "08:00 - 22:00",
            "contact_phone": sv.contact_phone if sv else "+91-80-4100-0000",
            "pickup_supported": sv.pickup_supported if sv else True,
            "pickup_policies": sv.pickup_policies if sv else "Pay directly at shop counter.",
            "verification_status": sv.status if sv else "verified",
            "verification_explanation": sv.verification_badge_note if sv else "Verified local retailer.",
        },
        "highlights": [
            {
                "id": str(h.id),
                "product_id": str(p.id),
                "product_name": p.name,
                "highlight_type": h.highlight_type,
                "reason": h.reason,
                "is_sponsored": h.is_sponsored,
                "is_pinned": h.is_pinned,
            }
            for h, p in hls
        ],
        "catalog": [
            {
                "product_id": str(p.id),
                "name": p.name,
                "brand": p.brand,
                "category": p.category,
                "sku": p.sku,
                "listed_price": float(pr_map[p.id].selling_price) if p.id in pr_map else float(p.unit_price),
                "discount_pct": float(pr_map[p.id].discount_pct) if p.id in pr_map else 0.0,
                "current_stock": sp.current_stock,
                "stock_status": "unconfirmed" if not sp.is_active else ("out_of_stock" if sp.current_stock == 0 else ("low_stock" if sp.current_stock <= sp.reorder_point else "in_stock")),
                "is_stale": sp.updated_at < stale_cutoff if sp.updated_at else False,
                "last_updated": sp.updated_at.isoformat() if sp.updated_at else None,
            }
            for sp, p in listings
        ],
    }


@router.get("/trends")
async def get_local_trends(
    days: int = Query(default=30, ge=1, le=90),
    region: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    since = datetime.now(timezone.utc).date() - timedelta(days=days)
    search_stmt = (
        select(Product.id, Product.name, Product.category, func.count(CustomerEvent.id).label("cnt"))
        .join(CustomerEvent, CustomerEvent.product_id == Product.id)
        .join(Store, CustomerEvent.store_id == Store.id)
        .where(CustomerEvent.event_date >= since, CustomerEvent.event_type.in_(["search", "view"]))
    )
    oos_stmt = (
        select(Product.id, Product.name, Product.category, func.count(CustomerEvent.id).label("cnt"))
        .join(CustomerEvent, CustomerEvent.product_id == Product.id)
        .join(Store, CustomerEvent.store_id == Store.id)
        .where(CustomerEvent.event_date >= since, CustomerEvent.event_type == "oos_search")
    )
    if region:
        search_stmt = search_stmt.where(Store.region == region)
        oos_stmt = oos_stmt.where(Store.region == region)
    top_searched = (
        await db.execute(search_stmt.group_by(Product.id, Product.name, Product.category).order_by(desc("cnt")).limit(8))
    ).all()
    top_oos = (
        await db.execute(oos_stmt.group_by(Product.id, Product.name, Product.category).order_by(desc("cnt")).limit(6))
    ).all()
    return {
        "period_days": days,
        "region": region or "all",
        "last_updated_utc": datetime.now(timezone.utc).isoformat(),
        "trending_products": [
            {"product_id": str(r[0]), "name": r[1], "category": r[2], "signal_count": int(r[3])}
            for r in top_searched
        ],
        "requested_unavailable": [
            {"product_id": str(r[0]), "name": r[1], "category": r[2], "oos_searches": int(r[3])}
            for r in top_oos
        ],
    }


@router.get("/highlights")
async def get_customer_highlights(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(StoreHighlight, Store, Product)
            .join(Store, StoreHighlight.store_id == Store.id)
            .join(Product, StoreHighlight.product_id == Product.id)
            .where(StoreHighlight.status == "approved")
            .order_by(StoreHighlight.is_pinned.desc(), StoreHighlight.created_at.desc())
        )
    ).all()
    return [
        {
            "id": str(h.id),
            "store_id": str(s.id),
            "store_name": s.name,
            "product_id": str(p.id),
            "product_name": p.name,
            "category": p.category,
            "highlight_type": h.highlight_type,
            "reason": h.reason,
            "is_sponsored": h.is_sponsored,
            "is_pinned": h.is_pinned,
        }
        for h, s, p in rows
    ]


@router.get("/shopping-lists")
async def get_my_shopping_lists(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    lists = (
        await db.execute(
            select(ShoppingList, Store)
            .join(Store, ShoppingList.store_id == Store.id)
            .where(ShoppingList.user_id == current_user.id)
            .order_by(ShoppingList.created_at.desc())
        )
    ).all()
    out = []
    for sl, st in lists:
        items = (
            await db.execute(
                select(ShoppingListItem, Product)
                .join(Product, ShoppingListItem.product_id == Product.id)
                .where(ShoppingListItem.shopping_list_id == sl.id)
            )
        ).all()
        est = sum(float(it.listed_price) * it.quantity for it, _ in items)
        out.append(
            {
                "id": str(sl.id),
                "store_id": str(st.id),
                "store_name": st.name,
                "title": sl.title,
                "shopkeeper_notes": sl.shopkeeper_notes,
                "allow_substitutions": sl.allow_substitutions,
                "status": sl.status,
                "estimated_total": round(est, 2),
                "created_at": sl.created_at.isoformat(),
                "items": [
                    {
                        "id": str(it.id),
                        "product_id": str(p.id),
                        "product_name": p.name,
                        "quantity": it.quantity,
                        "listed_price": float(it.listed_price),
                        "acceptable_substitution": it.acceptable_substitution,
                    }
                    for it, p in items
                ],
            }
        )
    return out


class ShoppingListUpdate(BaseModel):
    title: str | None = None
    shopkeeper_notes: str | None = None
    allow_substitutions: bool | None = None
    items: list[ShoppingListItemIn] | None = None


@router.patch("/shopping-lists/{list_id}")
async def update_draft_shopping_list(
    list_id: uuid.UUID,
    body: ShoppingListUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sl = (
        await db.execute(
            select(ShoppingList).where(ShoppingList.id == list_id, ShoppingList.user_id == current_user.id).with_for_update()
        )
    ).scalar_one_or_none()
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    if sl.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft shopping lists can be edited")
    if body.title is not None:
        sl.title = body.title
    if body.shopkeeper_notes is not None:
        sl.shopkeeper_notes = body.shopkeeper_notes
    if body.allow_substitutions is not None:
        sl.allow_substitutions = body.allow_substitutions
    if body.items is not None:
        existing_items = (
            await db.execute(select(ShoppingListItem).where(ShoppingListItem.shopping_list_id == sl.id))
        ).scalars().all()
        for ex in existing_items:
            await db.delete(ex)
        for item_in in body.items:
            prod = (await db.execute(select(Product).where(Product.id == item_in.product_id))).scalar_one_or_none()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
            db.add(
                ShoppingListItem(
                    shopping_list_id=sl.id,
                    product_id=prod.id,
                    quantity=item_in.quantity,
                    listed_price=prod.unit_price,
                    acceptable_substitution=item_in.acceptable_substitution,
                )
            )
    await db.commit()
    return {"id": str(sl.id), "status": sl.status}


@router.delete("/shopping-lists/{list_id}/items/{item_id}")
async def remove_shopping_list_item(
    list_id: uuid.UUID,
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sl = (
        await db.execute(select(ShoppingList).where(ShoppingList.id == list_id, ShoppingList.user_id == current_user.id))
    ).scalar_one_or_none()
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    if sl.status != "draft":
        raise HTTPException(status_code=400, detail="Cannot remove items from a submitted shopping list")
    item = (
        await db.execute(
            select(ShoppingListItem).where(ShoppingListItem.id == item_id, ShoppingListItem.shopping_list_id == sl.id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Shopping list item not found")
    await db.delete(item)
    await db.commit()
    return {"deleted": str(item_id)}


@router.delete("/shopping-lists/{list_id}")
async def delete_draft_shopping_list(
    list_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sl = (
        await db.execute(select(ShoppingList).where(ShoppingList.id == list_id, ShoppingList.user_id == current_user.id))
    ).scalar_one_or_none()
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    if sl.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft shopping lists can be deleted")
    await db.delete(sl)
    await db.commit()
    return {"deleted": str(list_id)}


@router.post("/shopping-lists", status_code=status.HTTP_201_CREATED)
async def create_shopping_list(
    body: ShoppingListCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    store = (await db.execute(select(Store).where(Store.id == body.store_id))).scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    sv = (await db.execute(select(StoreVerification).where(StoreVerification.store_id == body.store_id))).scalar_one_or_none()
    if sv and sv.status == "suspended":
        raise HTTPException(status_code=403, detail="Store is currently suspended and cannot accept pickup lists")
    sl = ShoppingList(
        user_id=current_user.id,
        store_id=body.store_id,
        title=body.title,
        shopkeeper_notes=body.shopkeeper_notes,
        allow_substitutions=body.allow_substitutions,
        status="draft",
    )
    db.add(sl)
    await db.flush()

    total = Decimal("0.00")
    for item_in in body.items:
        prod = (await db.execute(select(Product).where(Product.id == item_in.product_id))).scalar_one_or_none()
        if not prod:
            raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
        db.add(
            ShoppingListItem(
                shopping_list_id=sl.id,
                product_id=prod.id,
                quantity=item_in.quantity,
                listed_price=prod.unit_price,
                acceptable_substitution=item_in.acceptable_substitution,
            )
        )
        total += prod.unit_price * item_in.quantity

    await db.commit()
    return {"id": str(sl.id), "status": sl.status, "estimated_total": float(total)}


@router.post("/shopping-lists/{list_id}/submit", status_code=status.HTTP_201_CREATED)
async def submit_shopping_list(
    list_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sl = (
        await db.execute(
            select(ShoppingList)
            .where(ShoppingList.id == list_id, ShoppingList.user_id == current_user.id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    if sl.status == "submitted":
        raise HTTPException(status_code=409, detail="Shopping list already submitted")
    existing_pr = (
        await db.execute(select(PickupRequest).where(PickupRequest.shopping_list_id == sl.id))
    ).scalar_one_or_none()
    if existing_pr:
        raise HTTPException(status_code=409, detail="Pickup request already exists for this shopping list")

    items = (await db.execute(select(ShoppingListItem).where(ShoppingListItem.shopping_list_id == sl.id))).scalars().all()
    if not items:
        raise HTTPException(status_code=400, detail="Shopping list has no items")

    est_total = sum(it.listed_price * it.quantity for it in items)
    sl.status = "submitted"
    now_iso = datetime.now(timezone.utc).isoformat()
    pr = PickupRequest(
        shopping_list_id=sl.id,
        user_id=current_user.id,
        store_id=sl.store_id,
        status="submitted",
        estimated_total=est_total,
        shopkeeper_notes=sl.shopkeeper_notes,
        payment_mode="pay_at_store",
        status_history_json=json.dumps([{"status": "submitted", "at": now_iso}]),
    )
    db.add(pr)
    await db.flush()

    for it in items:
        db.add(
            PickupRequestItem(
                pickup_request_id=pr.id,
                product_id=it.product_id,
                requested_qty=it.quantity,
                confirmed_qty=0,
                unit_price=it.listed_price,
                item_status="pending",
            )
        )
        enqueue_outbox_event(
            db,
            topic=PICKUP_TOPIC,
            artifact_id="pickup-request-v1",
            event_type="pickup.requested",
            aggregate_type="pickup_request",
            aggregate_id=str(pr.id),
            store_id=str(sl.store_id),
            product_id=str(it.product_id),
            event_source="customer_shopping_list",
            payload={
                "pickup_id": str(pr.id),
                "session_id": f"cust_{str(current_user.id)[:8]}",
                "event_date": datetime.now(timezone.utc).date().isoformat(),
                "requested_qty": it.quantity,
                "status": "submitted",
                "is_synthetic": False,
            },
        )

    db.add(
        Notification(
            user_id=current_user.id,
            target_role="customer",
            category="pickup_submitted",
            title="Pickup List Submitted",
            message=f"Submitted {len(items)} item(s) for store confirmation. Pay at store on collection.",
        )
    )
    db.add(
        Notification(
            user_id=None,
            target_role="retailer",
            category="new_pickup_list",
            title="New Customer Pickup Request",
            message=f"Pickup #{str(pr.id)[:8]} submitted ({len(items)} items, est. INR {float(est_total):.2f}).",
        )
    )
    await db.commit()
    try:
        await flush_outbox(db, limit=20)
    except Exception:
        pass
    return {"pickup_request_id": str(pr.id), "status": pr.status, "estimated_total": float(est_total), "payment_mode": "pay_at_store"}


@router.get("/pickups")
async def get_my_pickups(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    reqs = (
        await db.execute(
            select(PickupRequest, Store, StoreVerification)
            .join(Store, PickupRequest.store_id == Store.id)
            .outerjoin(StoreVerification, StoreVerification.store_id == Store.id)
            .where(PickupRequest.user_id == current_user.id)
            .order_by(PickupRequest.created_at.desc())
        )
    ).all()
    out = []
    for pr, st, sv in reqs:
        items = (
            await db.execute(
                select(PickupRequestItem, Product)
                .join(Product, PickupRequestItem.product_id == Product.id)
                .where(PickupRequestItem.pickup_request_id == pr.id)
            )
        ).all()
        out.append(
            {
                "id": str(pr.id),
                "store_id": str(st.id),
                "store_name": st.name,
                "store_address": st.address,
                "opening_hours": sv.opening_hours if sv else "08:00 - 22:00",
                "pickup_policies": sv.pickup_policies if sv else "Pay at store on collection.",
                "status": pr.status,
                "estimated_total": float(pr.estimated_total),
                "shopkeeper_notes": pr.shopkeeper_notes,
                "payment_mode": pr.payment_mode,
                "status_history": json.loads(pr.status_history_json or "[]"),
                "created_at": pr.created_at.isoformat(),
                "items": [
                    {
                        "id": str(it.id),
                        "product_id": str(p.id),
                        "product_name": p.name,
                        "requested_qty": it.requested_qty,
                        "confirmed_qty": it.confirmed_qty,
                        "unit_price": float(it.unit_price),
                        "item_status": it.item_status,
                        "proposed_substitution": it.proposed_substitution,
                    }
                    for it, p in items
                ],
            }
        )
    return out


@router.post("/pickups/{pickup_id}/substitution-response")
async def respond_to_substitution(
    pickup_id: uuid.UUID,
    body: SubstitutionResponseBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pr = (
        await db.execute(select(PickupRequest).where(PickupRequest.id == pickup_id, PickupRequest.user_id == current_user.id))
    ).scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Pickup request not found")
    item = (
        await db.execute(select(PickupRequestItem).where(PickupRequestItem.id == body.item_id, PickupRequestItem.pickup_request_id == pr.id))
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Pickup item not found")
    item.item_status = "substitution_accepted" if body.accept else "substitution_rejected"
    if body.accept and item.confirmed_qty == 0:
        item.confirmed_qty = item.requested_qty
    await db.commit()
    return {"item_id": str(item.id), "item_status": item.item_status}


@router.post("/pickups/{pickup_id}/cancel")
async def cancel_my_pickup(
    pickup_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pr = (
        await db.execute(
            select(PickupRequest)
            .where(PickupRequest.id == pickup_id, PickupRequest.user_id == current_user.id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Pickup request not found")
    if pr.status in ("collected", "cancelled", "expired", "declined"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel pickup in '{pr.status}' state.")
    if pr.stock_reserved and not pr.stock_released:
        pr_items = (
            await db.execute(select(PickupRequestItem).where(PickupRequestItem.pickup_request_id == pr.id))
        ).scalars().all()
        for item in pr_items:
            if item.item_status == "unavailable" or item.confirmed_qty <= 0:
                continue
            sp = (
                await db.execute(
                    select(StoreProduct)
                    .where(StoreProduct.store_id == pr.store_id, StoreProduct.product_id == item.product_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if sp:
                sp.reserved_stock = max(0, sp.reserved_stock - item.confirmed_qty)
        pr.stock_released = True
    pr.status = "cancelled"
    hist = json.loads(pr.status_history_json or "[]")
    hist.append({"status": "cancelled", "by": current_user.username, "at": datetime.now(timezone.utc).isoformat()})
    pr.status_history_json = json.dumps(hist)
    await db.commit()
    return {"id": str(pr.id), "status": pr.status}


@router.get("/notifications")
async def get_customer_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification)
            .where((Notification.user_id == current_user.id) | ((Notification.user_id.is_(None)) & (Notification.target_role == "customer")))
            .order_by(Notification.created_at.desc())
            .limit(40)
        )
    ).scalars().all()
    return [
        {
            "id": str(n.id),
            "category": n.category,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "is_demo": n.is_demo,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/notifications/{notif_id}/read")
async def mark_notification_read(
    notif_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    n = (
        await db.execute(
            select(Notification).where(
                Notification.id == notif_id,
                (Notification.user_id == current_user.id)
                | ((Notification.user_id.is_(None)) & (Notification.target_role == "customer")),
            )
        )
    ).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    await db.commit()
    return {"id": str(n.id), "is_read": True}


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification).where(
                Notification.is_read.is_(False),
                (Notification.user_id == current_user.id)
                | ((Notification.user_id.is_(None)) & (Notification.target_role == "customer")),
            )
        )
    ).scalars().all()
    for n in rows:
        n.is_read = True
    await db.commit()
    return {"marked_read": len(rows)}


@router.delete("/account")
async def anonymize_customer_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """GDPR self-service PII anonymization & draft list cleanup."""
    prof = (await db.execute(select(CustomerProfile).where(CustomerProfile.user_id == current_user.id))).scalar_one_or_none()
    if prof:
        prof.phone = None
        prof.email = None
        prof.phone_verified = False
        prof.email_verified = False
        prof.saved_locations_json = "[]"
        prof.saved_product_ids_json = "[]"
    drafts = (
        await db.execute(select(ShoppingList).where(ShoppingList.user_id == current_user.id, ShoppingList.status == "draft"))
    ).scalars().all()
    for d in drafts:
        await db.delete(d)
    await db.commit()
    return {"status": "anonymized", "user": current_user.username}


@router.delete("/restock-requests/{req_id}")
async def cancel_restock_subscription(
    req_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rr = (
        await db.execute(
            select(RestockRequest).where(
                RestockRequest.id == req_id,
                RestockRequest.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if not rr:
        raise HTTPException(status_code=404, detail="Restock request not found")
    rr.status = "cancelled"
    await db.commit()
    return {"id": str(rr.id), "status": rr.status}


class ListingReportBody(BaseModel):
    store_id: uuid.UUID | None = None
    product_id: uuid.UUID | None = None
    reason: str = Field(..., min_length=3, max_length=120)
    details: str = Field(..., min_length=5, max_length=1000)


@router.post("/reports", status_code=status.HTTP_201_CREATED)
async def report_store_or_listing(
    body: ListingReportBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Customer-facing product/store listing report persisted for Admin governance review (SHR-E-05)."""
    target_type = "product" if body.product_id else "store" if body.store_id else "general"
    target_id = str(body.product_id or body.store_id) if (body.product_id or body.store_id) else None
    ticket = SupportRequest(
        reporter_username=current_user.username,
        target_type=target_type,
        target_id=target_id,
        subject=f"Listing/Store Report: {body.reason}",
        description=f"{body.details} (store_id={body.store_id}, product_id={body.product_id})",
        status="open",
    )
    db.add(ticket)
    await db.flush()
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="customer.listing_reported",
            target_type="support_request",
            target_id=str(ticket.id),
            details_json=json.dumps(
                {
                    "store_id": str(body.store_id) if body.store_id else None,
                    "product_id": str(body.product_id) if body.product_id else None,
                    "reason": body.reason,
                }
            ),
        )
    )
    await db.commit()
    return {"id": str(ticket.id), "status": ticket.status, "target_type": ticket.target_type}
