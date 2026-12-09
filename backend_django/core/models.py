"""Django ORM & GeoDjango models mapped non-destructively to existing STOCKALI PostgreSQL/PostGIS tables."""
import uuid
from django.contrib.gis.db import models as gis_models
from django.db import models


class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(max_length=64, unique=True)
    hashed_password = models.CharField(max_length=256)
    role = models.CharField(max_length=32, default="customer")
    retailer_status = models.CharField(max_length=32, null=True, blank=True)
    business_name = models.CharField(max_length=160, null=True, blank=True)
    business_category = models.CharField(max_length=64, null=True, blank=True)
    gst_number = models.CharField(max_length=32, null=True, blank=True)
    contact_phone = models.CharField(max_length=32, null=True, blank=True)
    city = models.CharField(max_length=64, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_authenticated(self) -> bool:
        return True

    class Meta:
        managed = True
        db_table = "users"


class Store(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, db_column="owner_id")
    name = models.CharField(max_length=128)
    region = models.CharField(max_length=64)
    store_type = models.CharField(max_length=32, default="kirana")
    address = models.CharField(max_length=256, default="")
    operating_hours = models.CharField(max_length=128, default="08:00 - 22:00")
    contact_phone = models.CharField(max_length=32, null=True, blank=True)
    pickup_supported = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    location = gis_models.PointField(geography=True, srid=4326)
    locality_id = models.UUIDField(null=True, blank=True)
    dataset_version = models.CharField(max_length=32, null=True, blank=True)
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "stores"


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=64)
    description = models.TextField(null=True, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    demand_pattern = models.CharField(max_length=32, default="regular")
    brand = models.CharField(max_length=80, null=True, blank=True)
    model_name = models.CharField(max_length=80, null=True, blank=True)
    barcode = models.CharField(max_length=64, null=True, blank=True)
    pack_size = models.CharField(max_length=48, null=True, blank=True)
    unit_measure = models.CharField(max_length=32, null=True, blank=True)
    alternate_names = models.TextField(null=True, blank=True)
    image_url = models.CharField(max_length=256, null=True, blank=True)
    owner_store_id = models.UUIDField(null=True, blank=True)
    is_store_specific = models.BooleanField(default=False)
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "products"


class StoreProduct(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.ForeignKey(Store, on_delete=models.CASCADE, db_column="store_id")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, db_column="product_id")
    current_stock = models.IntegerField(default=0)
    reserved_stock = models.IntegerField(default=0)
    reorder_point = models.IntegerField(default=10)
    safety_stock = models.IntegerField(default=5)
    max_stock_level = models.IntegerField(null=True, blank=True)
    lead_time_days = models.IntegerField(default=3)
    pending_orders = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_synthetic = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "store_products"


class StoreVerification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.OneToOneField(Store, on_delete=models.CASCADE, db_column="store_id")
    business_category = models.CharField(max_length=64, default="Groceries & Kirana")
    opening_hours = models.CharField(max_length=128, default="08:00 - 22:00")
    contact_phone = models.CharField(max_length=32, default="+91-80-4100-0000")
    pickup_supported = models.BooleanField(default=True)
    pickup_policies = models.TextField(default="Pay directly at the shop upon collection. Orders held for 4 hours.")
    status = models.CharField(max_length=32, default="verified")
    verification_badge_note = models.CharField(max_length=256, default="GST & Shop License verified by STOCKALI Admin.")
    documents_json = models.TextField(default="[]")
    history_json = models.TextField(default="[]")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "store_verifications"


class StoreStaff(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    user_id = models.UUIDField(null=True, blank=True)
    staff_name = models.CharField(max_length=128)
    staff_email = models.CharField(max_length=128)
    role = models.CharField(max_length=32, default="inventory_clerk")
    permissions_json = models.TextField(default='["inventory","pickups"]')
    status = models.CharField(max_length=32, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "store_staff"


class ShoppingList(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField()
    store_id = models.UUIDField()
    title = models.CharField(max_length=120, default="My Store List")
    shopkeeper_notes = models.TextField(null=True, blank=True)
    allow_substitutions = models.BooleanField(default=True)
    status = models.CharField(max_length=32, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "shopping_lists"


class ShoppingListItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shopping_list_id = models.UUIDField()
    product_id = models.UUIDField()
    quantity = models.IntegerField(default=1)
    listed_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    acceptable_substitution = models.CharField(max_length=160, null=True, blank=True)

    class Meta:
        managed = True
        db_table = "shopping_list_items"


class PickupRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shopping_list_id = models.UUIDField(null=True, blank=True)
    user_id = models.UUIDField()
    store_id = models.UUIDField()
    status = models.CharField(max_length=32, default="submitted")
    estimated_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shopkeeper_notes = models.TextField(null=True, blank=True)
    payment_mode = models.CharField(max_length=32, default="pay_at_store")
    stock_reserved = models.BooleanField(default=False)
    stock_released = models.BooleanField(default=False)
    status_history_json = models.TextField(default="[]")
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "pickup_requests"


class PickupRequestItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pickup_request_id = models.UUIDField()
    product_id = models.UUIDField()
    requested_qty = models.IntegerField()
    confirmed_qty = models.IntegerField(default=0)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    item_status = models.CharField(max_length=32, default="pending")
    proposed_substitution = models.CharField(max_length=160, null=True, blank=True)

    class Meta:
        managed = True
        db_table = "pickup_request_items"


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(null=True, blank=True)
    target_role = models.CharField(max_length=32, default="customer")
    category = models.CharField(max_length=48)
    title = models.CharField(max_length=160)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "notifications"


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor_username = models.CharField(max_length=64)
    actor_role = models.CharField(max_length=32)
    action = models.CharField(max_length=96)
    target_type = models.CharField(max_length=48)
    target_id = models.CharField(max_length=96, default="")
    details_json = models.TextField(default="{}")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "audit_logs"


class SupportRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter_username = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32)
    target_id = models.CharField(max_length=96, null=True, blank=True)
    subject = models.CharField(max_length=160)
    description = models.TextField()
    status = models.CharField(max_length=32, default="open")
    resolution_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "support_requests"


class ModelExperiment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run_id = models.UUIDField(null=True, blank=True)
    store_id = models.UUIDField(null=True, blank=True)
    experiment_name = models.CharField(max_length=128)
    model_tier = models.CharField(max_length=16)
    model_name = models.CharField(max_length=64)
    horizon_days = models.IntegerField(default=7)
    wape = models.FloatField(null=True, blank=True)
    mase = models.FloatField(null=True, blank=True)
    relative_wape_improvement = models.FloatField(null=True, blank=True)
    ci_lower = models.FloatField(null=True, blank=True)
    ci_upper = models.FloatField(null=True, blank=True)
    cv_scheme = models.CharField(max_length=64, default="fixed_origin_rolling_cv")
    random_seed = models.IntegerField(default=42)
    n_series = models.IntegerField(default=0)
    n_folds = models.IntegerField(default=4)
    feature_importance_json = models.TextField(null=True, blank=True)
    error_distribution_json = models.TextField(null=True, blank=True)
    dataset_version = models.CharField(max_length=64, null=True, blank=True)
    feature_version = models.CharField(max_length=64, null=True, blank=True)
    evaluation_status = models.CharField(max_length=32, default="valid")
    is_synthetic = models.BooleanField(default=True)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "model_experiments"


class PipelineRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pipeline_name = models.CharField(max_length=64)
    stage = models.CharField(max_length=32)
    status = models.CharField(max_length=32)
    records_in = models.IntegerField(default=0)
    records_out = models.IntegerField(default=0)
    duplicates_dropped = models.IntegerField(default=0)
    dlq_count = models.IntegerField(default=0)
    metadata_json = models.TextField(null=True, blank=True, default="{}")
    error_message = models.TextField(null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = True
        db_table = "pipeline_runs"


class Sale(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    sale_date = models.DateField()
    units_sold = models.IntegerField()
    revenue = models.DecimalField(max_digits=12, decimal_places=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_promo = models.BooleanField(default=False)
    transaction_id = models.UUIDField(null=True, blank=True)
    dataset_version = models.CharField(max_length=32, null=True, blank=True)
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "sales"


class InventorySnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    snapshot_date = models.DateField()
    closing_stock = models.IntegerField()
    stock_out_flag = models.BooleanField(default=False)
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "inventory_snapshots"


class CustomerEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField(null=True, blank=True)
    product_id = models.UUIDField()
    user_id = models.UUIDField(null=True, blank=True)
    session_id = models.CharField(max_length=64)
    event_type = models.CharField(max_length=32)
    event_date = models.DateField()
    is_bot_suspected = models.BooleanField(default=False)
    is_deduplicated = models.BooleanField(default=True)
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "customer_events"


class RestockRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    user_id = models.UUIDField(null=True, blank=True)
    session_id = models.CharField(max_length=64, null=True, blank=True)
    status = models.CharField(max_length=32, default="pending")
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "restock_requests"


class Forecast(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run_id = models.UUIDField(null=True, blank=True)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    forecast_origin = models.DateField(null=True, blank=True)
    forecast_date = models.DateField()
    horizon_days = models.IntegerField(default=7)
    model_tier = models.CharField(max_length=16)
    model_name = models.CharField(max_length=64)
    model_version = models.CharField(max_length=64, null=True, blank=True)
    predicted_units = models.FloatField()
    confidence_lower = models.FloatField(null=True, blank=True)
    confidence_upper = models.FloatField(null=True, blank=True)
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "forecasts"


class ReplenishmentRecommendation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run_id = models.UUIDField(null=True, blank=True)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    model_tier = models.CharField(max_length=16, default="F2")
    current_stock = models.IntegerField()
    pending_orders = models.IntegerField(default=0)
    lead_time_days = models.IntegerField(default=3)
    forecast_demand_lead_time = models.FloatField(null=True, blank=True, default=0.0)
    safety_stock = models.IntegerField(default=5)
    suggested_reorder_qty = models.IntegerField(default=0)
    days_of_stock_remaining = models.FloatField(null=True, blank=True, default=0.0)
    risk_level = models.CharField(max_length=16, default="low")
    forecast_status = models.CharField(max_length=32, default="available")
    unavailable_reason = models.CharField(max_length=256, null=True, blank=True)
    explanation = models.TextField(default="")
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "replenishment_recommendations"


class CustomerProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(unique=True)
    preferred_language = models.CharField(max_length=16, default="en")
    search_radius_km = models.FloatField(default=15.0)
    default_lat = models.FloatField(default=12.9716)
    default_lon = models.FloatField(default=77.5946)
    saved_locations_json = models.TextField(default="[]")
    notification_prefs_json = models.TextField(default="{}")
    privacy_settings_json = models.TextField(default="{}")
    saved_product_ids_json = models.TextField(default="[]")
    phone = models.CharField(max_length=32, null=True, blank=True)
    email = models.CharField(max_length=128, null=True, blank=True)
    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "customer_profiles"


class InventoryBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    batch_code = models.CharField(max_length=64)
    quantity = models.IntegerField(default=0)
    initial_quantity = models.IntegerField(null=True, blank=True)
    cleared_quantity = models.IntegerField(default=0)
    received_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    best_before_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=32, default="sellable")
    is_synthetic = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "inventory_batches"


class StockMovement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    batch_id = models.UUIDField(null=True, blank=True)
    movement_type = models.CharField(max_length=32)
    quantity_delta = models.IntegerField()
    reason = models.CharField(max_length=256, default="")
    created_by = models.CharField(max_length=64, default="system")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "stock_movements"


class PriceRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    purchase_cost = models.DecimalField(max_digits=10, decimal_places=2)
    min_acceptable_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_pct = models.FloatField(default=0.0)
    is_published = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "price_records"


class PriceHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    purchase_cost = models.DecimalField(max_digits=10, decimal_places=2)
    discount_pct = models.FloatField(default=0.0)
    changed_by = models.CharField(max_length=64, default="system")
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "price_history"


class CustomRestockCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    name = models.CharField(max_length=64)
    preferred_interval_days = models.IntegerField(default=7)
    supplier_name = models.CharField(max_length=128, default="Regional Distributor")
    supplier_lead_time_days = models.IntegerField(default=2)
    moq = models.IntegerField(default=1)
    max_storage_capacity = models.IntegerField(null=True, blank=True)
    reminder_enabled = models.BooleanField(default=True)
    assigned_product_ids_json = models.TextField(default="[]")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "custom_restock_categories"


class RestockRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    ordered_qty = models.IntegerField()
    planned_restock_date = models.DateField()
    actual_restock_date = models.DateField(null=True, blank=True)
    supplier_confirmed = models.BooleanField(default=False)
    decision = models.CharField(max_length=32, default="ordered")
    outcome_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "restock_records"


class DiscountRecommendation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    current_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    purchase_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    recommended_discount_pct = models.FloatField()
    expected_revenue = models.FloatField(default=0.0)
    expected_margin_pct = models.FloatField(default=0.0)
    decision_action = models.CharField(max_length=32, default="discount")
    reasoning = models.TextField(default="")
    status = models.CharField(max_length=32, default="pending")
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "discount_recommendations"


class StoreHighlight(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_id = models.UUIDField()
    product_id = models.UUIDField()
    highlight_type = models.CharField(max_length=48)
    reason = models.CharField(max_length=256)
    status = models.CharField(max_length=32, default="suggested")
    is_pinned = models.BooleanField(default=False)
    is_sponsored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "store_highlights"


class PlatformSetting(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    value_json = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = True
        db_table = "platform_settings"


class DataQualityCheck(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run_id = models.UUIDField()
    dataset = models.CharField(max_length=64, default="stockali")
    check_name = models.CharField(max_length=96)
    layer = models.CharField(max_length=32)
    passed = models.BooleanField(default=True)
    metric_value = models.FloatField(default=0.0)
    threshold = models.FloatField(default=0.0)
    details = models.TextField(null=True, blank=True)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "data_quality_checks"


class DeadLetterEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.CharField(max_length=96)
    partition = models.IntegerField(default=0)
    offset = models.IntegerField(default=0)
    event_key = models.CharField(max_length=128, null=True, blank=True)
    raw_payload = models.TextField()
    error_reason = models.TextField()
    schema_version = models.CharField(max_length=32, null=True, blank=True)
    replayed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "dead_letter_events"


class DataLineage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run_id = models.UUIDField()
    source_uri = models.CharField(max_length=256)
    target_uri = models.CharField(max_length=256)
    layer_from = models.CharField(max_length=32)
    layer_to = models.CharField(max_length=32)
    record_count = models.IntegerField(default=0)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "data_lineage"


class OutboxEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.CharField(max_length=64, default="")
    topic = models.CharField(max_length=96)
    artifact_id = models.CharField(max_length=96)
    event_type = models.CharField(max_length=64)
    aggregate_type = models.CharField(max_length=64)
    aggregate_id = models.CharField(max_length=96)
    payload_json = models.TextField()
    status = models.CharField(max_length=32, default="pending")
    retry_count = models.IntegerField(default=0)
    last_error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = True
        db_table = "outbox_events"


class IndiaState(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=8, unique=True)
    name = models.CharField(max_length=64, unique=True)
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "india_states"


class IndiaDistrict(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state_id = models.UUIDField()
    name = models.CharField(max_length=64)
    code = models.CharField(max_length=16, default="")
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "india_districts"


class IndiaCity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    district_id = models.UUIDField()
    state_id = models.UUIDField()
    name = models.CharField(max_length=64)
    city_tier = models.CharField(max_length=16, default="Tier-1")
    centroid_lat = models.FloatField(default=0.0)
    centroid_lon = models.FloatField(default=0.0)
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "india_cities"


class IndiaLocality(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    city_id = models.UUIDField()
    district_id = models.UUIDField(default=uuid.uuid4)
    name = models.CharField(max_length=96)
    pincode = models.CharField(max_length=16, default="")
    urban_density = models.CharField(max_length=16, default="medium")
    centroid_lat = models.FloatField(default=0.0)
    centroid_lon = models.FloatField(default=0.0)
    centroid = gis_models.PointField(geography=True, srid=4326)
    is_synthetic = models.BooleanField(default=True)

    class Meta:
        managed = True
        db_table = "india_localities"


class SyntheticDatasetRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset_id = models.CharField(max_length=64, default="default")
    scale = models.CharField(max_length=32)
    generator_version = models.CharField(max_length=32, default="1.0")
    dataset_version = models.CharField(max_length=32, default="v1")
    random_seed = models.IntegerField(default=42)
    config_json = models.TextField(default="{}")
    summary_json = models.TextField(null=True, blank=True)
    synthetic_source = models.CharField(max_length=64, default="stockali-india-ecosystem")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = True
        db_table = "synthetic_dataset_runs"
