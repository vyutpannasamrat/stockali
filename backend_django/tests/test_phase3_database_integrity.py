"""Phase 3 database & ORM ownership integrity tests against live STOCKALI PostgreSQL/PostGIS."""
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import IntegrityError, connection, transaction
from core.models import (
    CustomerProfile,
    Product,
    ShoppingList,
    ShoppingListItem,
    Store,
    StoreProduct,
    User,
)


def test_phase3_record_counts_and_alembic_preserved():
    assert Store.objects.count() >= 500
    assert Product.objects.count() >= 1000
    assert StoreProduct.objects.count() >= 20000
    assert User.objects.count() >= 3
    with connection.cursor() as cur:
        cur.execute("SELECT version_num FROM alembic_version")
        assert cur.fetchone()[0] == "0011"


def test_phase3_foreign_key_and_unique_constraints():
    # Unique constraint on User.username
    try:
        with transaction.atomic():
            User.objects.create(username="customer1", hashed_password="x", role="customer")
        assert False, "Expected IntegrityError for duplicate username"
    except IntegrityError:
        pass

    # Foreign key constraint on StoreProduct.store_id
    prod = Product.objects.first()
    try:
        with transaction.atomic():
            StoreProduct.objects.create(store_id=uuid.uuid4(), product_id=prod.id, current_stock=1)
        assert False, "Expected IntegrityError for invalid store_id FK"
    except IntegrityError:
        pass

    # ORM relationship traversal
    sp = StoreProduct.objects.select_related("store", "product").first()
    assert sp is not None
    assert sp.store.name
    assert sp.product.sku


def test_phase3_spatial_query_and_postgis():
    center = Point(77.5946, 12.9716, srid=4326)
    t0 = time.perf_counter()
    nearby = list(Store.objects.filter(location__distance_lte=(center, D(km=15)))[:20])
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert len(nearby) >= 1
    assert elapsed_ms < 500
    assert nearby[0].location.srid == 4326


def test_phase3_decimal_timezone_and_json_fields():
    p = Product.objects.first()
    assert isinstance(p.unit_price, Decimal)
    assert p.created_at.tzinfo is not None

    cp = CustomerProfile.objects.first()
    assert cp is not None
    assert isinstance(cp.default_lat, float)
    assert cp.saved_locations_json is not None


def test_phase3_transaction_rollback_and_concurrent_reads():
    user = User.objects.get(username="customer1")
    store = Store.objects.first()
    prod = Product.objects.first()
    tmp_title = f"Phase3 Rollback {uuid.uuid4().hex[:8]}"

    try:
        with transaction.atomic():
            sl = ShoppingList.objects.create(user_id=user.id, store_id=store.id, title=tmp_title)
            ShoppingListItem.objects.create(
                shopping_list_id=sl.id,
                product_id=prod.id,
                quantity=2,
                listed_price=Decimal("49.50"),
            )
            raise RuntimeError("Force rollback")
    except RuntimeError:
        pass

    assert not ShoppingList.objects.filter(title=tmp_title).exists()

    def _read_store_count(_):
        connection.close()
        return Store.objects.filter(is_active=True).count()

    with ThreadPoolExecutor(max_workers=4) as pool:
        counts = list(pool.map(_read_store_count, range(4)))
    assert len(set(counts)) == 1 and counts[0] >= 500
