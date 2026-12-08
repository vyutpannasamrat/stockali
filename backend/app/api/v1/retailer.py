"""B2B Retailer Portal API: Verification, Staff, Batches/Expiry/FEFO, Movements, Pricing, Restock Categories, Discounts, Highlights, Pickups & Performance."""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import secrets
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from openpyxl import load_workbook
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_accessible_store_ids, hash_password, require_roles, require_store_access
from app.models import (
    CustomerEvent,
    Product,
    ReplenishmentRecommendation,
    RestockRequest,
    Sale,
    Store,
    StoreProduct,
    User,
)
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
    PriceHistory,
    PriceRecord,
    RestockRecord,
    StockMovement,
    StoreHighlight,
    StoreStaff,
    StoreVerification,
)
from app.lakehouse.storage import get_private_object, put_private_object
from app.streaming.automation import expire_stale_pickups, generate_scheduled_notifications
from app.streaming.outbox import enqueue_outbox_event, flush_outbox
from app.streaming.pipeline import INVENTORY_TOPIC, PICKUP_TOPIC

router = APIRouter()


class DocSubmitBody(BaseModel):
    store_id: uuid.UUID
    doc_type: str
    doc_ref: str
    opening_hours: str | None = None
    contact_phone: str | None = None
    pickup_policies: str | None = None


class StaffInviteBody(BaseModel):
    store_id: uuid.UUID
    staff_name: str
    staff_email: str
    role: str = "inventory_clerk"
    permissions: list[str] = ["inventory", "pickups"]


class BatchCreateBody(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    batch_code: str
    quantity: int = Field(ge=0)
    received_date: date
    expiry_date: date | None = None
    best_before_date: date | None = None


class StockMovementBody(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    batch_id: uuid.UUID | None = None
    movement_type: str = Field(pattern="^(received|sale|damaged|missing|expired|return|adjustment|reserved)$")
    quantity_delta: int
    reason: str


class PriceUpdateBody(BaseModel):
    selling_price: float = Field(gt=0)
    purchase_cost: float = Field(gt=0)
    min_acceptable_price: float = Field(gt=0)
    discount_pct: float = Field(default=0.0, ge=0.0, le=80.0)
    is_published: bool = True


class RestockCategoryBody(BaseModel):
    store_id: uuid.UUID
    name: str
    preferred_interval_days: int = Field(ge=1, le=180)
    supplier_name: str
    supplier_lead_time_days: int = Field(ge=1, le=60)
    assigned_product_ids: list[str] = []


class RestockRecordBody(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    ordered_qty: int = Field(ge=1)
    planned_restock_date: date
    supplier_confirmed: bool = False
    decision: str = Field(default="accepted", pattern="^(accepted|adjusted|dismissed)$")
    outcome_notes: str | None = None


class DecisionBody(BaseModel):
    decision: str  # approved | adjusted | rejected
    adjusted_discount_pct: float | None = None
    publish: bool = False


class PickupStatusBody(BaseModel):
    status: str = Field(pattern="^(accepted|declined|packing|ready|collected|cancelled|expired)$")
    shopkeeper_notes: str | None = None
    item_updates: list[dict] | None = None  # [{item_id, confirmed_qty, item_status, proposed_substitution}]


class CsvImportBody(BaseModel):
    csv_text: str


class StoreCreateBody(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    region: str = Field(default="Central", max_length=64)
    address: str = Field(min_length=4, max_length=256)
    latitude: float = 12.9716
    longitude: float = 77.5946
    business_category: str = "Groceries & Kirana"
    opening_hours: str = "08:00 - 22:00"
    contact_phone: str = "+91-80-4100-0000"


@router.get("/stores")
async def list_retailer_stores(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Return stores owned by or assigned to the authenticated retailer/staff (all stores for admin)."""
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = select(Store).order_by(Store.name.asc())
    if accessible is not None:
        if not accessible:
            return []
        stmt = stmt.where(Store.id.in_(accessible))
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(st.id),
            "name": st.name,
            "region": st.region,
            "store_type": st.store_type,
            "address": st.address,
            "is_active": st.is_active,
        }
        for st in rows
    ]


@router.post("/stores", status_code=status.HTTP_201_CREATED)
async def create_retailer_store(
    body: StoreCreateBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    from geoalchemy2.elements import WKTElement

    st = Store(
        owner_id=current_user.id,
        name=body.name,
        region=body.region,
        address=body.address,
        latitude=body.latitude,
        longitude=body.longitude,
        location=WKTElement(f"POINT({body.longitude} {body.latitude})", srid=4326),
        is_synthetic=False,
    )
    db.add(st)
    await db.flush()
    db.add(
        StoreVerification(
            store_id=st.id,
            business_category=body.business_category,
            opening_hours=body.opening_hours,
            contact_phone=body.contact_phone,
            status="pending",
            verification_badge_note="Awaiting STOCKALI Admin document review.",
        )
    )
    await db.commit()
    return {"id": str(st.id), "name": st.name, "owner_id": str(st.owner_id), "verification_status": "pending"}


@router.get("/verification")
async def get_retailer_verifications(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = select(StoreVerification, Store).join(Store, StoreVerification.store_id == Store.id)
    if accessible is not None:
        stmt = stmt.where(Store.id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "store_id": str(st.id),
            "store_name": st.name,
            "business_category": sv.business_category,
            "opening_hours": sv.opening_hours,
            "contact_phone": sv.contact_phone,
            "pickup_policies": sv.pickup_policies,
            "status": sv.status,
            "verification_badge_note": sv.verification_badge_note,
            "documents": json.loads(sv.documents_json or "[]"),
            "history": json.loads(sv.history_json or "[]"),
        }
        for sv, st in rows
    ]


@router.post("/verification/documents")
async def submit_verification_doc(
    body: DocSubmitBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id)
    sv = (await db.execute(select(StoreVerification).where(StoreVerification.store_id == body.store_id))).scalar_one_or_none()
    if not sv:
        sv = StoreVerification(store_id=body.store_id, status="pending")
        db.add(sv)
        await db.flush()
    docs = json.loads(sv.documents_json or "[]")
    docs.append({"doc_type": body.doc_type, "doc_ref": body.doc_ref, "verified": False})
    sv.documents_json = json.dumps(docs)
    if body.opening_hours:
        sv.opening_hours = body.opening_hours
    if body.contact_phone:
        sv.contact_phone = body.contact_phone
    if body.pickup_policies:
        sv.pickup_policies = body.pickup_policies
    await db.commit()
    return {"store_id": str(body.store_id), "documents_count": len(docs), "status": sv.status}


@router.get("/staff")
async def list_store_staff(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = select(StoreStaff, Store).join(Store, StoreStaff.store_id == Store.id)
    if accessible is not None:
        stmt = stmt.where(Store.id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(s.id),
            "store_id": str(st.id),
            "store_name": st.name,
            "staff_name": s.staff_name,
            "staff_email": s.staff_email,
            "role": s.role,
            "permissions": json.loads(s.permissions_json or "[]"),
            "status": s.status,
        }
        for s, st in rows
    ]


@router.post("/staff", status_code=status.HTTP_201_CREATED)
async def invite_store_staff(
    body: StaffInviteBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id)
    matched_user = (await db.execute(select(User).where(User.username == body.staff_email))).scalar_one_or_none()
    created_account = False
    if not matched_user:
        temp_password = secrets.token_urlsafe(12) + "A1"
        matched_user = User(
            username=body.staff_email,
            hashed_password=hash_password(temp_password),
            role="staff",
        )
        db.add(matched_user)
        await db.flush()
        created_account = True
    elif matched_user.role == "customer" and matched_user.retailer_status is None:
        matched_user.role = "staff"
    st_row = StoreStaff(
        store_id=body.store_id,
        user_id=matched_user.id,
        staff_name=body.staff_name,
        staff_email=body.staff_email,
        role=body.role,
        permissions_json=json.dumps(body.permissions),
    )
    db.add(st_row)
    await db.commit()
    return {"id": str(st_row.id), "user_id": str(matched_user.id), "status": st_row.status, "created_account": created_account}


@router.get("/batches")
async def list_batches(
    store_id: uuid.UUID | None = None,
    limit: int = Query(default=200, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user, permission="inventory")
    stmt = (
        select(InventoryBatch, Store, Product)
        .join(Store, InventoryBatch.store_id == Store.id)
        .join(Product, InventoryBatch.product_id == Product.id)
        .order_by(InventoryBatch.expiry_date.asc().nullslast())
        .limit(limit)
        .offset(offset)
    )
    if accessible is not None:
        stmt = stmt.where(InventoryBatch.store_id.in_(accessible))
    if store_id:
        await require_store_access(db, current_user, store_id, permission="inventory")
        stmt = stmt.where(InventoryBatch.store_id == store_id)
    rows = (await db.execute(stmt)).all()
    today = date.today()
    return [
        {
            "id": str(b.id),
            "store_id": str(st.id),
            "store_name": st.name,
            "product_id": str(p.id),
            "product_name": p.name,
            "batch_code": b.batch_code,
            "quantity": b.quantity,
            "received_date": b.received_date.isoformat(),
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
            "best_before_date": b.best_before_date.isoformat() if b.best_before_date else None,
            "status": b.status,
            "days_to_expiry": (b.expiry_date - today).days if b.expiry_date else None,
            "fefo_priority": bool(b.expiry_date and (b.expiry_date - today).days <= 14 and b.status != "expired"),
            "is_synthetic": b.is_synthetic,
        }
        for b, st, p in rows
    ]


@router.post("/batches", status_code=status.HTTP_201_CREATED)
async def create_batch(
    body: BatchCreateBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id, permission="inventory")
    today = date.today()
    near_threshold_days = 7
    prod = (await db.execute(select(Product).where(Product.id == body.product_id))).scalar_one_or_none()
    if prod:
        cat_setting = (
            await db.execute(select(PlatformSetting).where(PlatformSetting.key == "category_expiry_days"))
        ).scalar_one_or_none()
        if cat_setting:
            try:
                cat_map = json.loads(cat_setting.value_json or "{}")
                if prod.category in cat_map:
                    near_threshold_days = int(cat_map[prod.category])
            except Exception:
                pass
    b_status = "sellable"
    if body.expiry_date:
        days = (body.expiry_date - today).days
        if days < 0:
            b_status = "expired"
        elif days <= near_threshold_days:
            b_status = "near_expiry"
    batch = InventoryBatch(
        store_id=body.store_id,
        product_id=body.product_id,
        batch_code=body.batch_code,
        quantity=body.quantity,
        received_date=body.received_date,
        expiry_date=body.expiry_date,
        best_before_date=body.best_before_date,
        status=b_status,
        is_synthetic=False,
    )
    db.add(batch)
    await db.commit()
    return {"id": str(batch.id), "status": batch.status}


@router.get("/movements")
async def list_stock_movements(
    store_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user, permission="inventory")
    stmt = (
        select(StockMovement, Store, Product)
        .join(Store, StockMovement.store_id == Store.id)
        .join(Product, StockMovement.product_id == Product.id)
        .order_by(StockMovement.created_at.desc())
        .limit(limit)
    )
    if accessible is not None:
        stmt = stmt.where(StockMovement.store_id.in_(accessible))
    if store_id:
        await require_store_access(db, current_user, store_id, permission="inventory")
        stmt = stmt.where(StockMovement.store_id == store_id)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(m.id),
            "store_name": st.name,
            "product_name": p.name,
            "movement_type": m.movement_type,
            "quantity_delta": m.quantity_delta,
            "reason": m.reason,
            "created_by": m.created_by,
            "created_at": m.created_at.isoformat(),
        }
        for m, st, p in rows
    ]


@router.post("/movements", status_code=status.HTTP_201_CREATED)
async def record_stock_movement(
    body: StockMovementBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id, permission="inventory")
    sp = (
        await db.execute(
            select(StoreProduct)
            .where(StoreProduct.store_id == body.store_id, StoreProduct.product_id == body.product_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Store-product listing not found")

    if body.movement_type in ("received", "return") and body.quantity_delta <= 0:
        raise HTTPException(status_code=400, detail=f"Quantity must be positive for '{body.movement_type}' movements")

    if body.movement_type in ("sale", "damaged", "missing", "expired", "reserved") and body.quantity_delta > 0:
        delta = -body.quantity_delta
    else:
        delta = body.quantity_delta
    if sp.current_stock + delta < 0:
        raise HTTPException(
            status_code=409,
            detail=f"Insufficient stock: available {sp.current_stock}, requested reduction {abs(delta)}",
        )
    prev_stock = sp.current_stock
    new_stock = prev_stock + delta
    if new_stock < sp.reserved_stock:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot reduce stock to {new_stock} below reserved pickup stock ({sp.reserved_stock})",
        )
    sp.current_stock = new_stock

    mv = StockMovement(
        store_id=body.store_id,
        product_id=body.product_id,
        batch_id=body.batch_id,
        movement_type=body.movement_type,
        quantity_delta=delta,
        reason=body.reason,
        created_by=current_user.username,
    )
    db.add(mv)
    enqueue_outbox_event(
        db,
        topic=INVENTORY_TOPIC,
        artifact_id="inventory-event-v1",
        event_type="inventory.updated",
        aggregate_type="store_product",
        aggregate_id=str(sp.id),
        store_id=str(body.store_id),
        product_id=str(body.product_id),
        event_source="retailer_stock_movement",
        payload={
            "previous_stock": prev_stock,
            "new_stock": new_stock,
            "quantity_delta": delta,
            "reorder_point": sp.reorder_point,
            "pending_orders": sp.pending_orders,
            "is_synthetic": False,
        },
    )
    if prev_stock == 0 and new_stock > 0:
        subs = (
            await db.execute(
                select(RestockRequest).where(
                    RestockRequest.store_id == body.store_id,
                    RestockRequest.product_id == body.product_id,
                    RestockRequest.status.in_(["open", "active"]),
                )
            )
        ).scalars().all()
        notified_users: set[uuid.UUID] = set()
        for sub in subs:
            sub.status = "fulfilled"
            if sub.user_id and sub.user_id not in notified_users:
                notified_users.add(sub.user_id)
                db.add(
                    Notification(
                        user_id=sub.user_id,
                        target_role="customer",
                        category="product_restocked",
                        title="Item Back in Stock",
                        message=f"A product you requested is now back in stock ({new_stock} units reported).",
                    )
                )
    if prev_stock > sp.reorder_point and new_stock <= sp.reorder_point:
        db.add(
            Notification(
                user_id=None,
                target_role="retailer",
                category="low_stock_alert",
                title="Low Stock Threshold Reached",
                message=f"Stock dropped to {new_stock} (reorder point {sp.reorder_point}).",
            )
        )
    await db.commit()
    return {"id": str(mv.id), "new_stock": new_stock, "quantity_delta": delta}


@router.post("/inventory/{store_id}/{product_id}/reconfirm")
async def reconfirm_inventory(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    sp = (
        await db.execute(select(StoreProduct).where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id))
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Listing not found")
    sp.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"store_id": str(store_id), "product_id": str(product_id), "reconfirmed_at": sp.updated_at.isoformat()}


@router.get("/prices")
async def list_prices(
    store_id: uuid.UUID | None = None,
    limit: int = Query(default=200, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user, permission="pricing")
    stmt = (
        select(PriceRecord, Store, Product)
        .join(Store, PriceRecord.store_id == Store.id)
        .join(Product, PriceRecord.product_id == Product.id)
        .order_by(Store.name, Product.name)
        .limit(limit)
        .offset(offset)
    )
    if accessible is not None:
        stmt = stmt.where(PriceRecord.store_id.in_(accessible))
    if store_id:
        await require_store_access(db, current_user, store_id, permission="pricing")
        stmt = stmt.where(PriceRecord.store_id == store_id)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(pr.id),
            "store_id": str(st.id),
            "store_name": st.name,
            "product_id": str(p.id),
            "product_name": p.name,
            "selling_price": float(pr.selling_price),
            "purchase_cost": float(pr.purchase_cost),
            "min_acceptable_price": float(pr.min_acceptable_price),
            "discount_pct": pr.discount_pct,
            "is_published": pr.is_published,
            "margin_warning": float(pr.selling_price) * (1 - pr.discount_pct / 100.0) < float(pr.min_acceptable_price),
            "updated_at": pr.updated_at.isoformat(),
        }
        for pr, st, p in rows
    ]


@router.put("/prices/{store_id}/{product_id}")
async def update_price_record(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    body: PriceUpdateBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, store_id, permission="pricing")
    pr = (
        await db.execute(select(PriceRecord).where(PriceRecord.store_id == store_id, PriceRecord.product_id == product_id))
    ).scalar_one_or_none()
    old_effective = None
    if not pr:
        pr = PriceRecord(
            store_id=store_id,
            product_id=product_id,
            selling_price=Decimal(str(body.selling_price)),
            purchase_cost=Decimal(str(body.purchase_cost)),
            min_acceptable_price=Decimal(str(body.min_acceptable_price)),
            discount_pct=body.discount_pct,
            is_published=body.is_published,
        )
        db.add(pr)
    else:
        old_effective = float(pr.selling_price) * (1.0 - pr.discount_pct / 100.0)
        pr.selling_price = Decimal(str(body.selling_price))
        pr.purchase_cost = Decimal(str(body.purchase_cost))
        pr.min_acceptable_price = Decimal(str(body.min_acceptable_price))
        pr.discount_pct = body.discount_pct
        pr.is_published = body.is_published
        pr.updated_at = datetime.now(timezone.utc)
    new_effective = body.selling_price * (1.0 - body.discount_pct / 100.0)
    if old_effective is not None and new_effective < old_effective and body.is_published:
        profiles = (await db.execute(select(CustomerProfile))).scalars().all()
        pid_str = str(product_id)
        for prof in profiles:
            try:
                saved = json.loads(prof.saved_product_ids_json or "[]")
                prefs = json.loads(prof.notification_prefs_json or "{}")
                if pid_str in saved and prefs.get("price_drops", True):
                    db.add(
                        Notification(
                            user_id=prof.user_id,
                            target_role="customer",
                            category="price_drop",
                            title="Price Drop on Saved Product",
                            message=f"A saved product dropped in price to INR {new_effective:.2f}.",
                        )
                    )
            except Exception:
                pass
    db.add(
        PriceHistory(
            store_id=store_id,
            product_id=product_id,
            selling_price=Decimal(str(body.selling_price)),
            purchase_cost=Decimal(str(body.purchase_cost)),
            discount_pct=body.discount_pct,
            changed_by=current_user.username,
        )
    )
    await db.commit()
    return {"status": "updated", "selling_price": body.selling_price, "discount_pct": body.discount_pct}


class BulkPriceItem(BaseModel):
    product_id: uuid.UUID
    selling_price: float = Field(gt=0)
    purchase_cost: float = Field(gt=0)
    min_acceptable_price: float = Field(gt=0)
    discount_pct: float = Field(default=0.0, ge=0.0, le=80.0)
    is_published: bool = True


class BulkPriceBody(BaseModel):
    store_id: uuid.UUID
    items: list[BulkPriceItem] = Field(min_length=1, max_length=100)


@router.post("/prices/bulk")
async def bulk_update_prices(
    body: BulkPriceBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id, permission="pricing")
    updated = 0
    for item in body.items:
        pr = (
            await db.execute(
                select(PriceRecord).where(PriceRecord.store_id == body.store_id, PriceRecord.product_id == item.product_id)
            )
        ).scalar_one_or_none()
        if not pr:
            pr = PriceRecord(
                store_id=body.store_id,
                product_id=item.product_id,
                selling_price=Decimal(str(item.selling_price)),
                purchase_cost=Decimal(str(item.purchase_cost)),
                min_acceptable_price=Decimal(str(item.min_acceptable_price)),
                discount_pct=item.discount_pct,
                is_published=item.is_published,
            )
            db.add(pr)
        else:
            pr.selling_price = Decimal(str(item.selling_price))
            pr.purchase_cost = Decimal(str(item.purchase_cost))
            pr.min_acceptable_price = Decimal(str(item.min_acceptable_price))
            pr.discount_pct = item.discount_pct
            pr.is_published = item.is_published
            pr.updated_at = datetime.now(timezone.utc)
        db.add(
            PriceHistory(
                store_id=body.store_id,
                product_id=item.product_id,
                selling_price=Decimal(str(item.selling_price)),
                purchase_cost=Decimal(str(item.purchase_cost)),
                discount_pct=item.discount_pct,
                changed_by=current_user.username,
            )
        )
        updated += 1
    await db.commit()
    return {"store_id": str(body.store_id), "updated": updated}


@router.get("/restock-categories")
async def list_restock_categories(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = select(CustomRestockCategory, Store).join(Store, CustomRestockCategory.store_id == Store.id)
    if accessible is not None:
        stmt = stmt.where(CustomRestockCategory.store_id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(c.id),
            "store_id": str(st.id),
            "store_name": st.name,
            "name": c.name,
            "preferred_interval_days": c.preferred_interval_days,
            "supplier_name": c.supplier_name,
            "supplier_lead_time_days": c.supplier_lead_time_days,
            "reminder_enabled": c.reminder_enabled,
            "assigned_product_ids": json.loads(c.assigned_product_ids_json or "[]"),
        }
        for c, st in rows
    ]


@router.post("/restock-categories", status_code=status.HTTP_201_CREATED)
async def create_restock_category(
    body: RestockCategoryBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id)
    c = CustomRestockCategory(
        store_id=body.store_id,
        name=body.name,
        preferred_interval_days=body.preferred_interval_days,
        supplier_name=body.supplier_name,
        supplier_lead_time_days=body.supplier_lead_time_days,
        assigned_product_ids_json=json.dumps(body.assigned_product_ids),
    )
    db.add(c)
    await db.commit()
    return {"id": str(c.id), "name": c.name}


@router.get("/restock-records")
async def list_restock_records(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = (
        select(RestockRecord, Store, Product)
        .join(Store, RestockRecord.store_id == Store.id)
        .join(Product, RestockRecord.product_id == Product.id)
        .order_by(RestockRecord.created_at.desc())
    )
    if accessible is not None:
        stmt = stmt.where(RestockRecord.store_id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(r.id),
            "store_name": st.name,
            "product_name": p.name,
            "ordered_qty": r.ordered_qty,
            "planned_restock_date": r.planned_restock_date.isoformat(),
            "actual_restock_date": r.actual_restock_date.isoformat() if r.actual_restock_date else None,
            "supplier_confirmed": r.supplier_confirmed,
            "decision": r.decision,
            "outcome_notes": r.outcome_notes,
        }
        for r, st, p in rows
    ]


@router.post("/restock-records", status_code=status.HTTP_201_CREATED)
async def create_restock_record(
    body: RestockRecordBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id)
    rec = RestockRecord(
        store_id=body.store_id,
        product_id=body.product_id,
        ordered_qty=body.ordered_qty,
        planned_restock_date=body.planned_restock_date,
        supplier_confirmed=body.supplier_confirmed,
        decision=body.decision,
        outcome_notes=body.outcome_notes,
    )
    db.add(rec)
    await db.flush()
    if body.supplier_confirmed or body.decision in ("confirmed", "ordered"):
        enqueue_outbox_event(
            db,
            topic=INVENTORY_TOPIC,
            artifact_id="stockali-inventory-event",
            event_type="restock.confirmed",
            aggregate_type="restock_record",
            aggregate_id=str(rec.id),
            store_id=body.store_id,
            product_id=body.product_id,
            payload={
                "ordered_qty": body.ordered_qty,
                "planned_restock_date": body.planned_restock_date.isoformat(),
                "supplier_confirmed": body.supplier_confirmed,
                "decision": body.decision,
            },
        )
    await db.commit()
    return {"id": str(rec.id), "decision": rec.decision}


@router.get("/discounts")
async def list_discount_recommendations(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user, permission="pricing")
    stmt = (
        select(DiscountRecommendation, Store, Product)
        .join(Store, DiscountRecommendation.store_id == Store.id)
        .join(Product, DiscountRecommendation.product_id == Product.id)
        .order_by(DiscountRecommendation.created_at.desc())
    )
    if accessible is not None:
        stmt = stmt.where(DiscountRecommendation.store_id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(d.id),
            "store_id": str(st.id),
            "store_name": st.name,
            "product_id": str(p.id),
            "product_name": p.name,
            "current_price": float(d.current_price),
            "purchase_cost": float(d.purchase_cost),
            "recommended_discount_pct": d.recommended_discount_pct,
            "expected_revenue": d.expected_revenue,
            "expected_margin_pct": d.expected_margin_pct,
            "decision_action": d.decision_action,
            "reasoning": d.reasoning,
            "status": d.status,
            "is_published": d.is_published,
        }
        for d, st, p in rows
    ]


@router.post("/discounts/{rec_id}/decision")
async def decide_discount_recommendation(
    rec_id: uuid.UUID,
    body: DecisionBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    d = (await db.execute(select(DiscountRecommendation).where(DiscountRecommendation.id == rec_id))).scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=404, detail="Discount recommendation not found")
    await require_store_access(db, current_user, d.store_id, permission="pricing")
    if body.adjusted_discount_pct is not None:
        d.recommended_discount_pct = body.adjusted_discount_pct
    d.status = body.decision
    d.is_published = bool(body.publish and body.decision in ("approved", "adjusted"))
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action=f"discount_recommendation_{body.decision}",
            target_type="discount_recommendation",
            target_id=str(rec_id),
            details_json=json.dumps({"discount_pct": d.recommended_discount_pct, "published": d.is_published}),
        )
    )
    await db.commit()
    return {"id": str(d.id), "status": d.status, "is_published": d.is_published}


@router.get("/highlights")
async def list_retailer_highlights(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    stmt = (
        select(StoreHighlight, Store, Product)
        .join(Store, StoreHighlight.store_id == Store.id)
        .join(Product, StoreHighlight.product_id == Product.id)
    )
    if accessible is not None:
        stmt = stmt.where(StoreHighlight.store_id.in_(accessible))
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(h.id),
            "store_name": st.name,
            "product_name": p.name,
            "highlight_type": h.highlight_type,
            "reason": h.reason,
            "is_sponsored": h.is_sponsored,
            "is_pinned": h.is_pinned,
            "status": h.status,
        }
        for h, st, p in rows
    ]


@router.post("/highlights/{hl_id}/decision")
async def decide_store_highlight(
    hl_id: uuid.UUID,
    body: DecisionBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    h = (await db.execute(select(StoreHighlight).where(StoreHighlight.id == hl_id))).scalar_one_or_none()
    if not h:
        raise HTTPException(status_code=404, detail="Store highlight not found")
    await require_store_access(db, current_user, h.store_id)
    h.status = "approved" if body.decision == "approved" else "rejected"
    h.is_pinned = bool(body.publish)
    await db.commit()
    return {"id": str(h.id), "status": h.status, "is_pinned": h.is_pinned}


@router.get("/pickups")
async def list_retailer_pickups(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user, permission="pickups")
    stmt = (
        select(PickupRequest, Store)
        .join(Store, PickupRequest.store_id == Store.id)
        .order_by(PickupRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if accessible is not None:
        stmt = stmt.where(PickupRequest.store_id.in_(accessible))
    reqs = (await db.execute(stmt)).all()
    if not reqs:
        return []

    req_ids = [pr.id for pr, _ in reqs]
    all_items = (
        await db.execute(
            select(PickupRequestItem, Product, StoreProduct)
            .join(Product, PickupRequestItem.product_id == Product.id)
            .join(PickupRequest, PickupRequest.id == PickupRequestItem.pickup_request_id)
            .outerjoin(
                StoreProduct,
                (StoreProduct.store_id == PickupRequest.store_id)
                & (StoreProduct.product_id == PickupRequestItem.product_id),
            )
            .where(PickupRequestItem.pickup_request_id.in_(req_ids))
        )
    ).all()
    items_by_req: dict[uuid.UUID, list] = defaultdict(list)
    for it, p, sp in all_items:
        items_by_req[it.pickup_request_id].append((it, p, sp))

    out = []
    for pr, st in reqs:
        items = items_by_req.get(pr.id, [])
        out.append(
            {
                "id": str(pr.id),
                "store_id": str(st.id),
                "store_name": st.name,
                "status": pr.status,
                "estimated_total": float(pr.estimated_total),
                "shopkeeper_notes": pr.shopkeeper_notes,
                "payment_mode": pr.payment_mode,
                "stock_reserved": pr.stock_reserved,
                "status_history": json.loads(pr.status_history_json or "[]"),
                "created_at": pr.created_at.isoformat(),
                "items": [
                    {
                        "id": str(it.id),
                        "product_id": str(p.id),
                        "product_name": p.name,
                        "requested_qty": it.requested_qty,
                        "confirmed_qty": it.confirmed_qty,
                        "available_stock": max(0, (sp.current_stock - sp.reserved_stock)) if sp else 0,
                        "current_stock": sp.current_stock if sp else 0,
                        "unit_price": float(it.unit_price),
                        "item_status": it.item_status,
                        "proposed_substitution": it.proposed_substitution,
                    }
                    for it, p, sp in items
                ],
            }
        )
    return out


@router.post("/pickups/{pickup_id}/status")
async def update_pickup_status(
    pickup_id: uuid.UUID,
    body: PickupStatusBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    pr = (
        await db.execute(select(PickupRequest).where(PickupRequest.id == pickup_id).with_for_update())
    ).scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Pickup request not found")
    await require_store_access(db, current_user, pr.store_id, permission="pickups")
    allowed_transitions = {
        "submitted": {"accepted", "declined", "packing", "ready", "cancelled", "expired"},
        "accepted": {"packing", "ready", "collected", "cancelled", "expired"},
        "packing": {"ready", "collected", "cancelled", "expired"},
        "ready": {"collected", "cancelled", "expired"},
        "collected": set(),
        "declined": set(),
        "cancelled": set(),
        "expired": set(),
    }
    if body.status != pr.status and body.status not in allowed_transitions.get(pr.status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid pickup status transition from '{pr.status}' to '{body.status}'",
        )

    if body.item_updates:
        for upd in body.item_updates:
            item = (
                await db.execute(
                    select(PickupRequestItem).where(
                        PickupRequestItem.id == uuid.UUID(str(upd["item_id"])),
                        PickupRequestItem.pickup_request_id == pr.id,
                    )
                )
            ).scalar_one_or_none()
            if item:
                if "confirmed_qty" in upd:
                    item.confirmed_qty = max(0, int(upd["confirmed_qty"]))
                if "item_status" in upd:
                    item.item_status = upd["item_status"]
                if "proposed_substitution" in upd:
                    item.proposed_substitution = upd["proposed_substitution"]

    pr_items = (
        await db.execute(select(PickupRequestItem).where(PickupRequestItem.pickup_request_id == pr.id))
    ).scalars().all()

    # B2C-L-03: distinct per-item unavailable customer notification
    for item in pr_items:
        if item.item_status == "unavailable":
            prod_row = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar_one_or_none()
            pname = prod_row.name if prod_row else str(item.product_id)[:8]
            db.add(
                Notification(
                    user_id=pr.user_id,
                    target_role="customer",
                    category="pickup_item_unavailable",
                    title=f"Item unavailable: {pname}",
                    message=f"{pname} in pickup #{str(pr.id)[:8]} was marked unavailable by the store.",
                    is_demo=False,
                )
            )

    # Reserve ONCE when transitioning into accepted/packing/ready
    if body.status in ("accepted", "packing", "ready") and not pr.stock_reserved:
        for item in pr_items:
            if item.item_status == "unavailable":
                continue
            qty = item.confirmed_qty if item.confirmed_qty > 0 else item.requested_qty
            item.confirmed_qty = qty
            if item.item_status == "pending":
                item.item_status = "confirmed"
            sp = (
                await db.execute(
                    select(StoreProduct)
                    .where(StoreProduct.store_id == pr.store_id, StoreProduct.product_id == item.product_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if sp:
                sellable = sp.current_stock - sp.reserved_stock
                if sellable < qty:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Insufficient sellable stock for product {item.product_id}: {sellable} < {qty}",
                    )
                sp.reserved_stock += qty
        pr.stock_reserved = True

    # Deduct stock & release reservation ONCE on collection
    if body.status == "collected" and not pr.stock_released:
        for item in pr_items:
            if item.item_status == "unavailable":
                continue
            qty = item.confirmed_qty if item.confirmed_qty > 0 else item.requested_qty
            item.confirmed_qty = qty
            sp = (
                await db.execute(
                    select(StoreProduct)
                    .where(StoreProduct.store_id == pr.store_id, StoreProduct.product_id == item.product_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if sp:
                if not pr.stock_reserved:
                    if sp.current_stock - sp.reserved_stock < qty:
                        raise HTTPException(status_code=409, detail=f"Insufficient stock for product {item.product_id}")
                else:
                    sp.reserved_stock = max(0, sp.reserved_stock - qty)
                sp.current_stock = max(0, sp.current_stock - qty)
                db.add(
                    StockMovement(
                        store_id=pr.store_id,
                        product_id=item.product_id,
                        movement_type="sale",
                        quantity_delta=-qty,
                        reason=f"Pickup #{str(pr.id)[:8]} collected",
                        created_by=current_user.username,
                    )
                )
        pr.stock_reserved = True
        pr.stock_released = True

    # Release reservation ONCE on declined/cancelled/expired
    if body.status in ("declined", "cancelled", "expired") and pr.stock_reserved and not pr.stock_released:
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

    pr.estimated_total = sum(
        (it.unit_price * (it.confirmed_qty if it.confirmed_qty > 0 else it.requested_qty))
        for it in pr_items
        if it.item_status != "unavailable"
    )
    pr.status = body.status
    if body.shopkeeper_notes is not None:
        pr.shopkeeper_notes = body.shopkeeper_notes
    hist = json.loads(pr.status_history_json or "[]")
    hist.append({"status": body.status, "by": current_user.username, "at": datetime.now(timezone.utc).isoformat()})
    pr.status_history_json = json.dumps(hist)

    enqueue_outbox_event(
        db,
        topic=PICKUP_TOPIC,
        artifact_id="pickup-request-v1",
        event_type="pickup.unavailable" if body.status in ("declined", "cancelled", "expired") else "pickup.requested",
        aggregate_type="pickup_request",
        aggregate_id=str(pr.id),
        store_id=str(pr.store_id),
        product_id=str(pr_items[0].product_id) if pr_items else None,
        event_source="retailer_pickup_desk",
        payload={
            "pickup_id": str(pr.id),
            "session_id": f"ret_{str(current_user.id)[:8]}",
            "event_date": datetime.now(timezone.utc).date().isoformat(),
            "requested_qty": sum(it.requested_qty for it in pr_items) if pr_items else 0,
            "status": body.status,
            "is_synthetic": False,
        },
    )

    db.add(
        Notification(
            user_id=pr.user_id,
            target_role="customer",
            category=f"pickup_{body.status}",
            title=f"Pickup Status: {body.status.upper()}",
            message=f"Your pickup request #{str(pr.id)[:8]} is now '{body.status}'. Pay at store on collection.",
        )
    )
    sub_items = [it for it in pr_items if it.item_status == "substitution_proposed"]
    if sub_items:
        subs_desc = ", ".join(it.proposed_substitution or "alternative" for it in sub_items)
        db.add(
            Notification(
                user_id=pr.user_id,
                target_role="customer",
                category="substitution_proposed",
                title="Substitution Proposed",
                message=f"Store proposed substitution(s) for pickup #{str(pr.id)[:8]}: {subs_desc}. Please accept or reject.",
            )
        )
    await db.commit()
    return {"id": str(pr.id), "status": pr.status}


@router.get("/catalog/export-csv")
async def export_catalog_csv(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    prods = (await db.execute(select(Product).order_by(Product.category, Product.name))).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["sku", "name", "category", "brand", "model_name", "barcode", "unit_price", "unit_cost"])
    for p in prods:
        writer.writerow([p.sku, p.name, p.category, p.brand or "", p.model_name or "", p.barcode or "", float(p.unit_price), float(p.unit_cost)])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=stockali_catalog.csv"})


@router.post("/catalog/import-csv")
async def import_catalog_csv(
    body: CsvImportBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    raw_csv = body.csv_text.strip()
    if not raw_csv:
        raise HTTPException(status_code=400, detail="CSV payload cannot be empty")
    if len(raw_csv) > 1_000_000:
        raise HTTPException(status_code=413, detail="CSV payload exceeds 1 MB limit")
    reader = csv.DictReader(io.StringIO(raw_csv))
    if not reader.fieldnames or "sku" not in [f.strip() for f in reader.fieldnames if f]:
        raise HTTPException(status_code=400, detail="CSV must include a 'sku' header column")
    created, skipped_duplicates = 0, 0
    for row in reader:
        sku = (row.get("sku") or "").strip()
        if not sku:
            continue
        try:
            unit_price = Decimal(str(row.get("unit_price") or "100.00"))
            unit_cost = Decimal(str(row.get("unit_cost") or "70.00"))
            if unit_price <= 0 or unit_cost <= 0:
                raise ValueError("Prices must be positive")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid numeric price/cost for SKU '{sku}'") from exc
        exists = (await db.execute(select(Product).where(Product.sku == sku))).scalar_one_or_none()
        if exists:
            skipped_duplicates += 1
            continue
        db.add(
            Product(
                sku=sku,
                name=(row.get("name") or sku).strip(),
                category=(row.get("category") or "Groceries").strip(),
                brand=(row.get("brand") or None),
                model_name=(row.get("model_name") or None),
                barcode=(row.get("barcode") or None),
                unit_price=unit_price,
                unit_cost=unit_cost,
                is_synthetic=False,
            )
        )
        created += 1
    await db.commit()
    return {"created": created, "skipped_duplicates": skipped_duplicates}


@router.get("/notifications")
async def get_retailer_notifications(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification)
            .where(Notification.target_role == "retailer")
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


@router.get("/performance")
async def get_retailer_performance(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    pk_filter = [PickupRequest.store_id.in_(accessible)] if accessible is not None else []
    ev_filter = [CustomerEvent.store_id.in_(accessible)] if accessible is not None else []
    rr_filter = [RestockRequest.store_id.in_(accessible)] if accessible is not None else []

    total_pickups = (await db.execute(select(func.count(PickupRequest.id)).where(*pk_filter))).scalar_one()
    accepted_pickups = (
        await db.execute(
            select(func.count(PickupRequest.id)).where(
                *pk_filter, PickupRequest.status.in_(["accepted", "packing", "ready", "collected"])
            )
        )
    ).scalar_one()
    collected_pickups = (
        await db.execute(select(func.count(PickupRequest.id)).where(*pk_filter, PickupRequest.status == "collected"))
    ).scalar_one()
    total_oos = (
        await db.execute(
            select(func.count(CustomerEvent.id)).where(*ev_filter, CustomerEvent.event_type == "oos_search")
        )
    ).scalar_one()
    total_restocks = (await db.execute(select(func.count(RestockRequest.id)).where(*rr_filter))).scalar_one()

    hist_rows = (
        await db.execute(select(PickupRequest.status_history_json).where(*pk_filter))
    ).scalars().all()
    prep_mins = []
    for raw_h in hist_rows:
        try:
            events = json.loads(raw_h or "[]")
            t_start = next((e["at"] for e in events if e.get("status") in ("accepted", "submitted")), None)
            t_ready = next((e["at"] for e in events if e.get("status") == "ready"), None)
            if t_start and t_ready:
                dt = (datetime.fromisoformat(t_ready) - datetime.fromisoformat(t_start)).total_seconds() / 60.0
                if dt >= 0:
                    prep_mins.append(dt)
        except Exception:
            pass
    avg_prep = round(sum(prep_mins) / len(prep_mins), 1) if prep_mins else None

    return {
        "total_pickup_requests": int(total_pickups),
        "acceptance_rate": round(accepted_pickups / max(1, total_pickups), 3),
        "fulfillment_rate": round(collected_pickups / max(1, total_pickups), 3),
        "avg_prep_minutes": avg_prep,
        "total_oos_searches": int(total_oos),
        "total_restock_requests": int(total_restocks),
    }


class CatalogLinkBody(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    current_stock: int = Field(default=0, ge=0)
    reorder_point: int = Field(default=10, ge=0)


class ProductEditBody(BaseModel):
    name: str | None = None
    brand: str | None = None
    model_name: str | None = None
    category: str | None = None
    pack_size: str | None = None
    barcode: str | None = None


class ListingActiveBody(BaseModel):
    is_active: bool


@router.post("/catalog/link", status_code=status.HTTP_201_CREATED)
async def link_canonical_product(
    body: CatalogLinkBody,
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, body.store_id, permission="inventory")
    exists = (
        await db.execute(
            select(StoreProduct).where(StoreProduct.store_id == body.store_id, StoreProduct.product_id == body.product_id)
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Product already linked to this store")
    sp = StoreProduct(
        store_id=body.store_id,
        product_id=body.product_id,
        current_stock=body.current_stock,
        reorder_point=body.reorder_point,
        is_synthetic=False,
    )
    db.add(sp)
    await db.commit()
    return {"id": str(sp.id), "store_id": str(body.store_id), "product_id": str(body.product_id)}


@router.patch("/catalog/{product_id}")
async def edit_catalog_product(
    product_id: uuid.UUID,
    body: ProductEditBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Only authorized catalogue administrators may modify global canonical product definitions."""
    prod = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    for field in ("name", "brand", "model_name", "category", "pack_size", "barcode"):
        val = getattr(body, field)
        if val is not None:
            setattr(prod, field, val)
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="canonical_product_updated",
            target_type="product",
            target_id=str(prod.id),
            details_json=json.dumps(body.model_dump(exclude_none=True)),
        )
    )
    await db.commit()
    return {"id": str(prod.id), "name": prod.name, "category": prod.category}


@router.patch("/listings/{store_id}/{product_id}/active")
async def toggle_listing_active(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    body: ListingActiveBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    sp = (
        await db.execute(
            select(StoreProduct).where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id)
        )
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Listing not found")
    sp.is_active = body.is_active
    await db.commit()
    return {"store_id": str(store_id), "product_id": str(product_id), "is_active": sp.is_active}


@router.get("/prices/{store_id}/{product_id}/history")
async def get_price_history(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, store_id, permission="pricing")
    rows = (
        await db.execute(
            select(PriceHistory)
            .where(PriceHistory.store_id == store_id, PriceHistory.product_id == product_id)
            .order_by(PriceHistory.changed_at.desc())
            .limit(30)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "selling_price": float(r.selling_price),
            "purchase_cost": float(r.purchase_cost),
            "discount_pct": r.discount_pct,
            "changed_by": r.changed_by,
            "changed_at": r.changed_at.isoformat(),
        }
        for r in rows
    ]


class BatchEditBody(BaseModel):
    quantity: int | None = Field(default=None, ge=0)
    expiry_date: date | None = None
    status: str | None = Field(default=None, pattern="^(sellable|near_expiry|expired|cleared)$")


class ThresholdUpdateBody(BaseModel):
    reorder_point: int | None = Field(default=None, ge=0)
    safety_stock: int | None = Field(default=None, ge=0)
    max_stock_level: int | None = Field(default=None, ge=0)


class BulkCatalogItem(BaseModel):
    product_id: uuid.UUID
    name: str | None = None
    brand: str | None = None
    pack_size: str | None = None


class BulkCatalogBody(BaseModel):
    items: list[BulkCatalogItem] = Field(min_length=1, max_length=100)


@router.patch("/batches/{batch_id}")
async def update_batch(
    batch_id: uuid.UUID,
    body: BatchEditBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    batch = (await db.execute(select(InventoryBatch).where(InventoryBatch.id == batch_id))).scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    await require_store_access(db, current_user, batch.store_id, permission="inventory")
    if body.quantity is not None:
        batch.quantity = body.quantity
    if body.expiry_date is not None:
        batch.expiry_date = body.expiry_date
    if body.status is not None:
        batch.status = body.status
    await db.commit()
    return {"id": str(batch.id), "quantity": batch.quantity, "status": batch.status}


@router.patch("/thresholds/{store_id}/{product_id}")
async def update_stock_thresholds(
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    body: ThresholdUpdateBody,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    await require_store_access(db, current_user, store_id, permission="inventory")
    sp = (
        await db.execute(
            select(StoreProduct).where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id)
        )
    ).scalar_one_or_none()
    if not sp:
        raise HTTPException(status_code=404, detail="Store-product listing not found")
    if body.reorder_point is not None:
        sp.reorder_point = body.reorder_point
    if body.safety_stock is not None:
        sp.safety_stock = body.safety_stock
    if body.max_stock_level is not None:
        sp.max_stock_level = body.max_stock_level
    await db.commit()
    return {
        "store_id": str(store_id),
        "product_id": str(product_id),
        "reorder_point": sp.reorder_point,
        "safety_stock": sp.safety_stock,
        "max_stock_level": sp.max_stock_level,
    }


@router.get("/restock-trends")
async def get_restock_trends(
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    accessible = await get_accessible_store_ids(db, current_user)
    rr_stmt = (
        select(RestockRecord, Product)
        .join(Product, RestockRecord.product_id == Product.id)
        .order_by(RestockRecord.planned_restock_date.desc())
    )
    mv_stmt = select(StockMovement).where(StockMovement.movement_type == "received").order_by(StockMovement.created_at.asc())
    if accessible is not None:
        rr_stmt = rr_stmt.where(RestockRecord.store_id.in_(accessible))
        mv_stmt = mv_stmt.where(StockMovement.store_id.in_(accessible))
    rr_rows = (await db.execute(rr_stmt)).all()
    mv_rows = (await db.execute(mv_stmt)).scalars().all()

    by_prod: dict[str, list[datetime]] = {}
    for m in mv_rows:
        by_prod.setdefault(str(m.product_id), []).append(m.created_at)
    avg_intervals = {}
    for pid, times in by_prod.items():
        if len(times) >= 2:
            diffs = [(times[i] - times[i - 1]).total_seconds() / 86400.0 for i in range(1, len(times))]
            avg_intervals[pid] = round(sum(diffs) / len(diffs), 1)

    return {
        "planned_vs_actual": [
            {
                "product_id": str(p.id),
                "product_name": p.name,
                "planned_date": r.planned_restock_date.isoformat(),
                "actual_date": r.actual_restock_date.isoformat() if r.actual_restock_date else None,
                "supplier_confirmed": r.supplier_confirmed,
                "avg_interval_days": avg_intervals.get(str(p.id)),
            }
            for r, p in rr_rows[:20]
        ],
        "observed_received_events": len(mv_rows),
    }


@router.post("/catalog/bulk")
async def bulk_update_catalog(
    body: BulkCatalogBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Only authorized catalogue administrators may bulk-modify global canonical products."""
    updated = 0
    for item in body.items:
        prod = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar_one_or_none()
        if not prod:
            continue
        if item.name is not None:
            prod.name = item.name
        if item.brand is not None:
            prod.brand = item.brand
        if item.pack_size is not None:
            prod.pack_size = item.pack_size
        updated += 1
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="canonical_catalog_bulk_updated",
            target_type="catalog",
            target_id="global",
            details_json=json.dumps({"updated": updated}),
        )
    )
    await db.commit()
    return {"updated": updated}


@router.post("/pickups/send-reminders")
async def send_ready_pickup_reminders(
    min_age_minutes: int = Query(default=120, ge=0, le=10080),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Emit in-app pickup reminder notifications for ready uncollected pickups."""
    accessible = await get_accessible_store_ids(db, current_user, permission="pickups")
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=min_age_minutes)
    stmt = select(PickupRequest).where(PickupRequest.status == "ready", PickupRequest.updated_at <= cutoff)
    if accessible is not None:
        stmt = stmt.where(PickupRequest.store_id.in_(accessible))
    ready_pickups = (await db.execute(stmt)).scalars().all()
    sent = 0
    for pr in ready_pickups:
        marker = f"Pickup #{str(pr.id)[:8]}"
        already = (
            await db.execute(
                select(Notification.id).where(
                    Notification.user_id == pr.user_id,
                    Notification.category == "pickup_reminder",
                    Notification.message.ilike(f"%{marker}%"),
                )
            )
        ).scalar_one_or_none()
        if already:
            continue
        db.add(
            Notification(
                user_id=pr.user_id,
                target_role="customer",
                category="pickup_reminder",
                title="Pickup Reminder",
                message=f"Reminder: {marker} is ready for collection at the store.",
            )
        )
        sent += 1
    await db.commit()
    return {"reminders_sent": sent}


ALLOWED_DOC_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_DOC_MIMES = {"application/pdf", "image/png", "image/jpeg", "image/webp"}
MAX_DOC_BYTES = 5 * 1024 * 1024

ALLOWED_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_IMG_MIMES = {"image/png", "image/jpeg", "image/webp"}
MAX_IMG_BYTES = 3 * 1024 * 1024


@router.post("/verification/upload")
async def upload_verification_document(
    store_id: uuid.UUID = Form(...),
    doc_type: str = Form("GST / Trade License"),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Upload a private verification document (PDF/PNG/JPG/WEBP, <=5 MB) for a retailer-owned store."""
    await require_store_access(db, current_user, store_id)
    orig_name = Path(file.filename or "document").name
    ext = Path(orig_name).suffix.lower()
    mime = (file.content_type or "").lower()
    if ext not in ALLOWED_DOC_EXTS or (mime and mime not in ALLOWED_DOC_MIMES):
        raise HTTPException(
            status_code=400,
            detail="Unsupported document format. Allowed: PDF, PNG, JPG, JPEG, WEBP.",
        )
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(data) > MAX_DOC_BYTES:
        raise HTTPException(status_code=413, detail="Verification document exceeds 5 MB limit")

    doc_id = uuid.uuid4().hex
    object_key = f"verifications/{store_id}/{doc_id}{ext}"
    uri = await asyncio.to_thread(put_private_object, object_key, data, mime or "application/octet-stream")
    digest = hashlib.sha256(data).hexdigest()

    sv = (
        await db.execute(select(StoreVerification).where(StoreVerification.store_id == store_id))
    ).scalar_one_or_none()
    if not sv:
        sv = StoreVerification(store_id=store_id, status="pending")
        db.add(sv)
        await db.flush()

    docs = json.loads(sv.documents_json or "[]")
    entry = {
        "doc_id": doc_id,
        "doc_type": doc_type.strip() or "Business Document",
        "doc_ref": orig_name,
        "storage_uri": uri,
        "mime_type": mime or "application/octet-stream",
        "size_bytes": len(data),
        "sha256": digest,
        "verified": False,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    docs.append(entry)
    sv.documents_json = json.dumps(docs)
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="retailer.verification.doc_uploaded",
            target_type="store_verification",
            target_id=str(store_id),
            details_json=json.dumps({"doc_id": doc_id, "doc_type": doc_type, "size_bytes": len(data)}),
        )
    )
    await db.commit()
    return {"store_id": str(store_id), "doc_id": doc_id, "documents_count": len(docs), "status": sv.status}


@router.get("/verification/documents/{store_id}/{doc_id}")
async def download_verification_document(
    store_id: uuid.UUID,
    doc_id: str,
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Authorized private retrieval of a store verification document."""
    await require_store_access(db, current_user, store_id)
    sv = (
        await db.execute(select(StoreVerification).where(StoreVerification.store_id == store_id))
    ).scalar_one_or_none()
    if not sv:
        raise HTTPException(status_code=404, detail="Store verification record not found")
    docs = json.loads(sv.documents_json or "[]")
    match = next((d for d in docs if d.get("doc_id") == doc_id), None)
    if not match or not match.get("storage_uri"):
        raise HTTPException(status_code=404, detail="Document not found")
    blob = await asyncio.to_thread(get_private_object, match["storage_uri"])
    if blob is None:
        raise HTTPException(status_code=404, detail="Stored document object unavailable")
    safe_name = Path(match.get("doc_ref") or f"{doc_id}.bin").name
    return Response(
        content=blob,
        media_type=match.get("mime_type") or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/catalog/import-file")
async def import_catalog_file(
    file: UploadFile = File(...),
    preview: bool = Form(False),
    store_id: uuid.UUID | None = Form(None),
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Import or preview catalog products from CSV or Excel (.xlsx) with row-level validation and atomic rollback."""
    if store_id is not None:
        await require_store_access(db, current_user, store_id)

    filename = (file.filename or "").lower()
    if not (filename.endswith(".csv") or filename.endswith(".xlsx")):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload a .csv or .xlsx spreadsheet.")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded spreadsheet is empty")
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Spreadsheet exceeds 5 MB limit")

    parsed_rows: list[tuple[int, dict[str, Any]]] = []
    if filename.endswith(".csv"):
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded") from exc
        reader = csv.DictReader(io.StringIO(text))
        headers = [h.strip().lower() for h in (reader.fieldnames or []) if h]
        if "sku" not in headers:
            raise HTTPException(status_code=400, detail="Spreadsheet must include a 'sku' column header")
        for idx, row in enumerate(reader, start=2):
            norm = {(k or "").strip().lower(): v for k, v in row.items()}
            parsed_rows.append((idx, norm))
    else:
        try:
            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid .xlsx workbook: {exc}") from exc
        if not header_row:
            raise HTTPException(status_code=400, detail="Excel sheet is empty")
        headers = [str(c).strip().lower() if c is not None else "" for c in header_row]
        if "sku" not in headers:
            raise HTTPException(status_code=400, detail="Spreadsheet must include a 'sku' column header")
        for idx, vals in enumerate(rows_iter, start=2):
            if vals is None or all(v is None or str(v).strip() == "" for v in vals):
                continue
            norm = {headers[c_i]: vals[c_i] for c_i in range(min(len(headers), len(vals))) if headers[c_i]}
            parsed_rows.append((idx, norm))

    if not parsed_rows:
        raise HTTPException(status_code=400, detail="No data rows found in spreadsheet")

    errors: list[dict[str, Any]] = []
    seen_skus: set[str] = set()
    existing_skus = set((await db.execute(select(Product.sku))).scalars().all())
    valid_items: list[dict[str, Any]] = []
    duplicate_count = 0

    for row_num, row in parsed_rows:
        sku = str(row.get("sku") or "").strip()
        if not sku:
            errors.append({"row": row_num, "sku": "", "field": "sku", "message": "Missing required SKU"})
            continue
        if sku in seen_skus:
            errors.append({"row": row_num, "sku": sku, "field": "sku", "message": "Duplicate SKU inside file"})
            continue
        seen_skus.add(sku)

        name = str(row.get("name") or "").strip()
        if not name:
            errors.append({"row": row_num, "sku": sku, "field": "name", "message": "Missing required product name"})
            continue

        try:
            unit_price = Decimal(str(row.get("unit_price") if row.get("unit_price") not in (None, "") else "100.00"))
            if unit_price <= 0:
                raise ValueError("unit_price must be > 0")
        except Exception:
            errors.append({"row": row_num, "sku": sku, "field": "unit_price", "message": "Invalid positive unit_price"})
            continue

        try:
            unit_cost = Decimal(str(row.get("unit_cost") if row.get("unit_cost") not in (None, "") else "70.00"))
            if unit_cost < 0:
                raise ValueError("unit_cost must be >= 0")
        except Exception:
            errors.append({"row": row_num, "sku": sku, "field": "unit_cost", "message": "Invalid non-negative unit_cost"})
            continue

        try:
            stock_val = int(float(row.get("current_stock"))) if row.get("current_stock") not in (None, "") else 10
            if stock_val < 0:
                raise ValueError("current_stock must be >= 0")
        except Exception:
            errors.append({"row": row_num, "sku": sku, "field": "current_stock", "message": "Invalid non-negative integer current_stock"})
            continue

        is_dup = sku in existing_skus
        if is_dup:
            duplicate_count += 1
        valid_items.append(
            {
                "row": row_num,
                "sku": sku,
                "name": name,
                "category": str(row.get("category") or "Groceries").strip() or "Groceries",
                "brand": str(row.get("brand")).strip() if row.get("brand") else None,
                "model_name": str(row.get("model_name")).strip() if row.get("model_name") else None,
                "barcode": str(row.get("barcode")).strip() if row.get("barcode") else None,
                "unit_price": unit_price,
                "unit_cost": unit_cost,
                "current_stock": stock_val,
                "already_exists": is_dup,
            }
        )

    if preview:
        return {
            "preview": True,
            "total_rows": len(parsed_rows),
            "valid_count": sum(1 for it in valid_items if not it["already_exists"]),
            "duplicate_count": duplicate_count,
            "error_count": len(errors),
            "preview_rows": [
                {
                    "row": it["row"],
                    "sku": it["sku"],
                    "name": it["name"],
                    "category": it["category"],
                    "unit_price": float(it["unit_price"]),
                    "unit_cost": float(it["unit_cost"]),
                    "current_stock": it["current_stock"],
                    "already_exists": it["already_exists"],
                }
                for it in valid_items[:50]
            ],
            "errors": errors,
        }

    if errors:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail={"message": "Spreadsheet validation failed; transaction rolled back.", "errors": errors},
        )

    created = 0
    linked_to_store = 0
    skipped_duplicates = 0
    for it in valid_items:
        if it["already_exists"]:
            skipped_duplicates += 1
            continue
        prod = Product(
            sku=it["sku"],
            name=it["name"],
            category=it["category"],
            brand=it["brand"],
            model_name=it["model_name"],
            barcode=it["barcode"],
            unit_price=it["unit_price"],
            unit_cost=it["unit_cost"],
            owner_store_id=store_id,
            is_store_specific=store_id is not None,
            is_synthetic=False,
        )
        db.add(prod)
        await db.flush()
        created += 1
        if store_id is not None:
            db.add(
                StoreProduct(
                    store_id=store_id,
                    product_id=prod.id,
                    current_stock=it["current_stock"],
                    reorder_point=5,
                )
            )
            linked_to_store += 1

    await db.commit()
    return {
        "preview": False,
        "created": created,
        "linked_to_store": linked_to_store,
        "skipped_duplicates": skipped_duplicates,
        "errors": [],
    }


@router.post("/products/{product_id}/image")
async def upload_product_image(
    product_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Upload a product image (PNG/JPG/WEBP, <=3 MB) with ownership enforcement."""
    prod = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    if prod.owner_store_id is not None:
        await require_store_access(db, current_user, prod.owner_store_id)

    orig_name = Path(file.filename or "image.png").name
    ext = Path(orig_name).suffix.lower()
    mime = (file.content_type or "").lower()
    if ext not in ALLOWED_IMG_EXTS or (mime and mime not in ALLOWED_IMG_MIMES):
        raise HTTPException(status_code=400, detail="Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image is empty")
    if len(data) > MAX_IMG_BYTES:
        raise HTTPException(status_code=413, detail="Product image exceeds 3 MB limit")

    img_key = f"product_images/{product_id}/{uuid.uuid4().hex}{ext}"
    uri = await asyncio.to_thread(put_private_object, img_key, data, mime or "image/png")
    prod.image_url = uri
    await db.commit()
    return {"product_id": str(product_id), "image_url": f"/api/v1/products/{product_id}/image", "storage_uri": uri}


@router.post("/pickups/expire-stale")
async def run_pickup_expiry(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger idempotent automatic pickup expiration (B2B-N-13)."""
    return await expire_stale_pickups(db)


@router.post("/notifications/generate")
async def trigger_scheduled_notifications(
    current_user: User = Depends(require_roles("retailer", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Trigger deduplicated daily retailer intelligence notifications."""
    return await generate_scheduled_notifications(db)
