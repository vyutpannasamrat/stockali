"""Customer Demand Signals & Restock Request endpoints."""
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    get_accessible_store_ids,
    get_current_user,
    get_current_user_optional,
    require_roles,
    require_store_access,
)
from app.models import CustomerEvent, Product, RestockRequest, Store, User
from app.schemas.sales import (
    CustomerEventCreate,
    CustomerEventResponse,
    RestockRequestCreate,
    RestockRequestResponse,
)
from app.streaming.outbox import enqueue_outbox_event, try_flush_outbox_background
from app.streaming.pipeline import CUSTOMER_TOPIC, PICKUP_TOPIC, RESTOCK_TOPIC

router = APIRouter()


@router.post("/events", response_model=CustomerEventResponse, status_code=status.HTTP_201_CREATED)
async def record_customer_event(
    payload: CustomerEventCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    """
    Record a customer interaction event (view, search, oos_search, notify_me, unavailable_pickup).
    Public discovery events (view, search, oos_search) allow anonymous sessions;
    protected customer actions (notify_me, unavailable_pickup) require authentication.
    """
    if payload.event_type in ("notify_me", "unavailable_pickup") and current_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for protected customer signal events",
            headers={"WWW-Authenticate": "Bearer"},
        )
    ev_date = payload.event_date or date.today()
    existing = (
        await db.execute(
            select(CustomerEvent).where(
                CustomerEvent.session_id == payload.session_id,
                CustomerEvent.product_id == payload.product_id,
                CustomerEvent.event_type == payload.event_type,
                CustomerEvent.event_date == ev_date,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return CustomerEventResponse.model_validate(existing)

    # Simple bot burst detection: > 25 events in same session on same day
    sess_count = (
        await db.execute(
            select(func.count(CustomerEvent.id)).where(
                CustomerEvent.session_id == payload.session_id,
                CustomerEvent.event_date == ev_date,
            )
        )
    ).scalar_one()

    ev = CustomerEvent(
        store_id=payload.store_id,
        product_id=payload.product_id,
        user_id=current_user.id if current_user else None,
        session_id=payload.session_id,
        event_type=payload.event_type,
        event_date=ev_date,
        is_bot_suspected=sess_count >= 25,
        is_deduplicated=True,
        is_synthetic=False,
    )
    db.add(ev)
    await db.flush()

    if payload.event_type == "oos_search":
        enqueue_outbox_event(
            db,
            topic=CUSTOMER_TOPIC,
            artifact_id="oos-search-v1",
            event_type="customer.oos_search",
            aggregate_type="customer_event",
            aggregate_id=str(ev.id),
            store_id=payload.store_id,
            product_id=payload.product_id,
            payload={
                "session_id": payload.session_id,
                "event_date": ev_date.isoformat(),
                "is_synthetic": True,
            },
        )
    elif payload.event_type == "unavailable_pickup":
        enqueue_outbox_event(
            db,
            topic=PICKUP_TOPIC,
            artifact_id="pickup-request-v1",
            event_type="pickup.unavailable",
            aggregate_type="customer_event",
            aggregate_id=str(ev.id),
            store_id=payload.store_id,
            product_id=payload.product_id,
            payload={
                "session_id": payload.session_id,
                "event_date": ev_date.isoformat(),
                "status": "unavailable",
                "is_synthetic": True,
            },
        )
    else:
        ev_type_str = "customer.view" if payload.event_type == "view" else "customer.search"
        enqueue_outbox_event(
            db,
            topic=CUSTOMER_TOPIC,
            artifact_id="customer-search-v1",
            event_type=ev_type_str,
            aggregate_type="customer_event",
            aggregate_id=str(ev.id),
            store_id=payload.store_id,
            product_id=payload.product_id,
            payload={
                "session_id": payload.session_id,
                "query": None,
                "category": None,
                "result_count": 1,
                "is_synthetic": True,
            },
        )

    await db.commit()
    await db.refresh(ev)
    background_tasks.add_task(try_flush_outbox_background)
    return CustomerEventResponse.model_validate(ev)


@router.post(
    "/restock-requests",
    response_model=RestockRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_restock_request(
    payload: RestockRequestCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit an authenticated customer notify-me / restock request and atomically enqueue outbox event."""
    store = (await db.execute(select(Store).where(Store.id == payload.store_id))).scalar_one_or_none()
    prod = (await db.execute(select(Product).where(Product.id == payload.product_id))).scalar_one_or_none()
    if not store or not prod:
        raise HTTPException(status_code=404, detail="Store or product not found")

    req = RestockRequest(
        store_id=payload.store_id,
        product_id=payload.product_id,
        user_id=current_user.id,
        session_id=payload.session_id or f"web_{uuid.uuid4().hex[:12]}",
        status="open",
        is_synthetic=False,
    )
    db.add(req)

    # Also record notify_me event for demand signal pipeline
    ev = CustomerEvent(
        store_id=payload.store_id,
        product_id=payload.product_id,
        user_id=current_user.id,
        session_id=req.session_id or "web_session",
        event_type="notify_me",
        event_date=date.today(),
        is_bot_suspected=False,
        is_deduplicated=True,
        is_synthetic=False,
    )
    db.add(ev)
    await db.flush()

    enqueue_outbox_event(
        db,
        topic=RESTOCK_TOPIC,
        artifact_id="restock-request-v1",
        event_type="restock.requested",
        aggregate_type="restock_request",
        aggregate_id=str(req.id),
        store_id=payload.store_id,
        product_id=payload.product_id,
        payload={
            "request_id": str(req.id),
            "session_id": req.session_id,
            "status": "open",
            "is_synthetic": True,
        },
    )
    await db.commit()
    await db.refresh(req)
    background_tasks.add_task(try_flush_outbox_background)

    resp = RestockRequestResponse.model_validate(req)
    resp.store_name = store.name
    resp.product_name = prod.name
    return resp


@router.get("/restock-requests", response_model=list[RestockRequestResponse])
async def list_restock_requests(
    store_id: uuid.UUID | None = None,
    status_filter: str = Query(default="open", pattern="^(open|fulfilled|cancelled)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    accessible = await get_accessible_store_ids(db, current_user)
    if store_id:
        await require_store_access(db, current_user, store_id)
    stmt = (
        select(RestockRequest, Store, Product)
        .join(Store, RestockRequest.store_id == Store.id)
        .join(Product, RestockRequest.product_id == Product.id)
        .where(RestockRequest.status == status_filter)
    )
    if accessible is not None:
        stmt = stmt.where(RestockRequest.store_id.in_(accessible))
    if store_id:
        stmt = stmt.where(RestockRequest.store_id == store_id)
    stmt = stmt.order_by(RestockRequest.created_at.desc()).limit(100)

    rows = (await db.execute(stmt)).all()
    out = []
    for req, st, pr in rows:
        r = RestockRequestResponse.model_validate(req)
        r.store_name = st.name
        r.product_name = pr.name
        out.append(r)
    return out


@router.get("/summary")
async def get_signals_summary(
    store_id: uuid.UUID | None = None,
    days: int = Query(default=30, ge=1, le=180),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("retailer", "staff", "admin")),
):
    """Daily aggregated customer demand signals (bot-filtered) + top unmet-demand products."""
    accessible = await get_accessible_store_ids(db, current_user)
    if store_id:
        await require_store_access(db, current_user, store_id)
    cutoff = date.today() - timedelta(days=days)
    base_filter = [CustomerEvent.event_date >= cutoff, CustomerEvent.is_bot_suspected.is_(False)]
    if accessible is not None:
        base_filter.append(CustomerEvent.store_id.in_(accessible))
    if store_id:
        base_filter.append(CustomerEvent.store_id == store_id)

    daily_q = (
        select(
            CustomerEvent.event_date,
            CustomerEvent.event_type,
            func.count(CustomerEvent.id).label("cnt"),
        )
        .where(*base_filter)
        .group_by(CustomerEvent.event_date, CustomerEvent.event_type)
        .order_by(CustomerEvent.event_date.asc())
    )
    daily_rows = (await db.execute(daily_q)).all()

    by_date: dict[str, dict] = {}
    totals = {"view": 0, "search": 0, "oos_search": 0, "notify_me": 0, "unavailable_pickup": 0}
    for ev_date, ev_type, cnt in daily_rows:
        d_str = ev_date.isoformat()
        if d_str not in by_date:
            by_date[d_str] = {
                "date": d_str,
                "view": 0,
                "search": 0,
                "oos_search": 0,
                "notify_me": 0,
                "unavailable_pickup": 0,
            }
        by_date[d_str][ev_type] = int(cnt)
        if ev_type in totals:
            totals[ev_type] += int(cnt)

    # Top products by unmet-demand signals (oos_search + notify_me + unavailable_pickup)
    top_q = (
        select(
            Product.id,
            Product.name,
            Product.sku,
            Product.category,
            func.count(CustomerEvent.id).label("unmet_signal_count"),
        )
        .join(Product, CustomerEvent.product_id == Product.id)
        .where(
            *base_filter,
            CustomerEvent.event_type.in_(["oos_search", "notify_me", "unavailable_pickup"]),
        )
        .group_by(Product.id, Product.name, Product.sku, Product.category)
        .order_by(func.count(CustomerEvent.id).desc())
        .limit(10)
    )
    top_rows = (await db.execute(top_q)).all()

    bot_filter = [CustomerEvent.event_date >= cutoff, CustomerEvent.is_bot_suspected.is_(True)]
    if accessible is not None:
        bot_filter.append(CustomerEvent.store_id.in_(accessible))
    if store_id:
        bot_filter.append(CustomerEvent.store_id == store_id)
    bot_q = await db.execute(select(func.count(CustomerEvent.id)).where(*bot_filter))

    return {
        "days": days,
        "totals": totals,
        "bot_filtered_events": bot_q.scalar_one(),
        "daily_series": list(by_date.values()),
        "top_unmet_demand_products": [
            {
                "product_id": str(pid),
                "name": name,
                "sku": sku,
                "category": cat,
                "unmet_signal_count": int(cnt),
            }
            for pid, name, sku, cat, cnt in top_rows
        ],
        "data_note": "[SYNTHETIC] Estimated customer interaction signals, not observed sales.",
    }
