"""Admin Governance Portal API: Verification Review, Store Suspension, Stale Inventory, Support, Settings & Audit."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models import CustomerEvent, Product, Store, StoreProduct, User
from app.models.platform_v3 import (
    AuditLog,
    PlatformSetting,
    StoreVerification,
    SupportRequest,
)

router = APIRouter()


class VerificationReviewBody(BaseModel):
    decision: str  # verified | rejected | additional_docs_requested | suspended
    note: str = "Reviewed by STOCKALI Admin"


class RetailerOnboardingReviewBody(BaseModel):
    decision: str  # approved | rejected
    note: str = "Reviewed by STOCKALI Admin"


@router.get("/retailers/pending")
async def list_retailer_onboarding_requests(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(User).where(User.retailer_status.is_not(None)).order_by(User.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "user_id": str(u.id),
            "username": u.username,
            "role": u.role,
            "retailer_status": u.retailer_status,
            "created_at": u.created_at.isoformat(),
        }
        for u in rows
    ]


@router.post("/retailers/{user_id}/review")
async def review_retailer_onboarding(
    user_id: uuid.UUID,
    body: RetailerOnboardingReviewBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if body.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Invalid decision; must be 'approved' or 'rejected'")
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot modify administrator role via retailer onboarding")

    target.retailer_status = body.decision
    if body.decision == "approved":
        target.role = "retailer"
    elif target.role == "retailer":
        target.role = "customer"

    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action=f"retailer_onboarding_{body.decision}",
            target_type="user",
            target_id=str(user_id),
            details_json=json.dumps({"username": target.username, "note": body.note}),
        )
    )
    await db.commit()
    return {
        "user_id": str(target.id),
        "username": target.username,
        "role": target.role,
        "retailer_status": target.retailer_status,
    }


class SupportCreateBody(BaseModel):
    target_type: str = "general"
    target_id: str | None = None
    subject: str
    description: str


class SupportResolveBody(BaseModel):
    status: str  # investigating | resolved
    resolution_notes: str


class SettingUpdateBody(BaseModel):
    value: dict[str, Any]


@router.get("/verifications")
async def list_store_verifications(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(StoreVerification, Store)
            .join(Store, StoreVerification.store_id == Store.id)
            .order_by(Store.name)
        )
    ).all()
    return [
        {
            "store_id": str(st.id),
            "store_name": st.name,
            "region": st.region,
            "business_category": sv.business_category,
            "status": sv.status,
            "verification_badge_note": sv.verification_badge_note,
            "documents": json.loads(sv.documents_json or "[]"),
            "history": json.loads(sv.history_json or "[]"),
            "updated_at": sv.updated_at.isoformat(),
        }
        for sv, st in rows
    ]


@router.post("/verifications/{store_id}/review")
async def review_store_verification(
    store_id: uuid.UUID,
    body: VerificationReviewBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if body.decision not in ("verified", "rejected", "additional_docs_requested", "suspended"):
        raise HTTPException(status_code=400, detail="Invalid verification decision")
    sv = (await db.execute(select(StoreVerification).where(StoreVerification.store_id == store_id))).scalar_one_or_none()
    if not sv:
        raise HTTPException(status_code=404, detail="Store verification record not found")
    sv.status = body.decision
    sv.verification_badge_note = body.note
    hist = json.loads(sv.history_json or "[]")
    hist.append({"action": body.decision, "by": current_user.username, "note": body.note, "at": datetime.now(timezone.utc).isoformat()})
    sv.history_json = json.dumps(hist)
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action=f"store_verification_{body.decision}",
            target_type="store",
            target_id=str(store_id),
            details_json=json.dumps({"note": body.note}),
        )
    )
    await db.commit()
    return {"store_id": str(store_id), "status": sv.status}


@router.get("/stale-inventory")
async def get_stale_inventory(
    hours: int = Query(default=48, ge=1, le=720),
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = (
        await db.execute(
            select(StoreProduct, Store, Product)
            .join(Store, StoreProduct.store_id == Store.id)
            .join(Product, StoreProduct.product_id == Product.id)
            .where(StoreProduct.updated_at < cutoff)
            .order_by(StoreProduct.updated_at.asc())
            .limit(50)
        )
    ).all()
    return {
        "threshold_hours": hours,
        "stale_count": len(rows),
        "items": [
            {
                "store_name": st.name,
                "product_name": p.name,
                "current_stock": sp.current_stock,
                "updated_at": sp.updated_at.isoformat(),
            }
            for sp, st, p in rows
        ],
    }


@router.get("/duplicates")
async def list_duplicate_products(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    prods = (await db.execute(select(Product).order_by(Product.name))).scalars().all()
    seen_names: dict[str, list[dict]] = {}
    for p in prods:
        key = p.name.strip().lower()
        seen_names.setdefault(key, []).append({"id": str(p.id), "sku": p.sku, "name": p.name})
    dups = [{"normalized_name": k, "matches": v} for k, v in seen_names.items() if len(v) > 1]
    return {"total_products": len(prods), "duplicate_groups": dups}


@router.get("/support-requests")
async def list_support_requests(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(SupportRequest).order_by(SupportRequest.created_at.desc()))).scalars().all()
    return [
        {
            "id": str(r.id),
            "reporter_username": r.reporter_username,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "subject": r.subject,
            "description": r.description,
            "status": r.status,
            "resolution_notes": r.resolution_notes,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/support-requests")
async def create_support_request(
    body: SupportCreateBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    req = SupportRequest(
        reporter_username=current_user.username,
        target_type=body.target_type,
        target_id=body.target_id,
        subject=body.subject,
        description=body.description,
        status="open",
    )
    db.add(req)
    await db.commit()
    return {"id": str(req.id), "status": req.status}


@router.post("/support-requests/{req_id}/resolve")
async def resolve_support_request(
    req_id: uuid.UUID,
    body: SupportResolveBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    req = (await db.execute(select(SupportRequest).where(SupportRequest.id == req_id))).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=404, detail="Support request not found")
    req.status = body.status
    req.resolution_notes = body.resolution_notes
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action=f"support_request_{body.status}",
            target_type="support_request",
            target_id=str(req_id),
            details_json=json.dumps({"notes": body.resolution_notes}),
        )
    )
    await db.commit()
    return {"id": str(req.id), "status": req.status}


@router.get("/settings")
async def get_platform_settings(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(PlatformSetting))).scalars().all()
    return {r.key: json.loads(r.value_json) for r in rows}


@router.put("/settings/{key}")
async def update_platform_setting(
    key: str,
    body: SettingUpdateBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    row = (await db.execute(select(PlatformSetting).where(PlatformSetting.key == key))).scalar_one_or_none()
    if row:
        row.value_json = json.dumps(body.value)
    else:
        db.add(PlatformSetting(key=key, value_json=json.dumps(body.value)))
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="update_platform_setting",
            target_type="setting",
            target_id=key,
            details_json=json.dumps(body.value),
        )
    )
    await db.commit()
    return {"key": key, "value": body.value}


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))).scalars().all()
    return [
        {
            "id": str(a.id),
            "actor_username": a.actor_username,
            "actor_role": a.actor_role,
            "action": a.action,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "details": json.loads(a.details_json or "{}"),
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


class DuplicateMergeBody(BaseModel):
    canonical_product_id: uuid.UUID
    duplicate_product_id: uuid.UUID


@router.post("/duplicates/merge")
async def merge_duplicate_products(
    body: DuplicateMergeBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if body.canonical_product_id == body.duplicate_product_id:
        raise HTTPException(status_code=400, detail="Canonical and duplicate product IDs must differ")
    canon = (await db.execute(select(Product).where(Product.id == body.canonical_product_id))).scalar_one_or_none()
    dup = (await db.execute(select(Product).where(Product.id == body.duplicate_product_id))).scalar_one_or_none()
    if not canon or not dup:
        raise HTTPException(status_code=404, detail="Product not found")
    dup_sps = (await db.execute(select(StoreProduct).where(StoreProduct.product_id == dup.id))).scalars().all()
    moved = 0
    for sp in dup_sps:
        existing = (
            await db.execute(
                select(StoreProduct).where(StoreProduct.store_id == sp.store_id, StoreProduct.product_id == canon.id)
            )
        ).scalar_one_or_none()
        if not existing:
            sp.product_id = canon.id
            moved += 1
        else:
            sp.is_active = False
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="duplicate_product_merged",
            target_type="product",
            target_id=str(canon.id),
            details_json=json.dumps({"merged_from": str(dup.id), "reassigned_listings": moved}),
        )
    )
    await db.commit()
    return {"canonical_product_id": str(canon.id), "merged_from": str(dup.id), "reassigned_listings": moved}


class CategoryMergeBody(BaseModel):
    source_category: str = Field(min_length=1, max_length=64)
    target_category: str = Field(min_length=1, max_length=64)


class RetentionPurgeBody(BaseModel):
    retention_days: int = Field(default=365, ge=90, le=3650)


@router.post("/categories/merge")
async def merge_product_categories(
    body: CategoryMergeBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    src = body.source_category.strip()
    dst = body.target_category.strip()
    if src == dst:
        raise HTTPException(status_code=400, detail="Source and target categories must differ")
    res = await db.execute(update(Product).where(Product.category == src).values(category=dst))
    reassigned = int(res.rowcount or 0)
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="category_merged",
            target_type="category",
            target_id=dst,
            details_json=json.dumps({"source_category": src, "target_category": dst, "reassigned_products": reassigned}),
        )
    )
    await db.commit()
    return {"source_category": src, "target_category": dst, "reassigned_products": reassigned}


@router.get("/catalog/validate")
async def validate_catalog_standards(
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    prods = (await db.execute(select(Product).order_by(Product.name))).scalars().all()
    issues = []
    for p in prods:
        missing = []
        if not p.brand:
            missing.append("brand")
        if not p.barcode:
            missing.append("barcode")
        if not p.pack_size:
            missing.append("pack_size")
        if p.unit_price <= 0:
            missing.append("valid_price")
        if missing:
            issues.append({"product_id": str(p.id), "sku": p.sku, "name": p.name, "missing_fields": missing})
    return {"total_products": len(prods), "products_with_issues": len(issues), "issues": issues[:50]}


@router.post("/retention/purge")
async def purge_old_customer_events(
    body: RetentionPurgeBody,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Purge raw CustomerEvent rows older than retention_days while preserving Sales, Pickups & AuditLogs."""
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=body.retention_days)
    res = await db.execute(delete(CustomerEvent).where(CustomerEvent.event_date < cutoff))
    purged = int(res.rowcount or 0)
    db.add(
        AuditLog(
            actor_username=current_user.username,
            actor_role=current_user.role,
            action="customer_events_retention_purge",
            target_type="customer_events",
            target_id=cutoff.isoformat(),
            details_json=json.dumps({"retention_days": body.retention_days, "purged_rows": purged}),
        )
    )
    await db.commit()
    return {"retention_days": body.retention_days, "cutoff_date": cutoff.isoformat(), "purged_rows": purged}
