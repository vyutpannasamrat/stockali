"""Django Admin registration for STOCKALI operational & governance models (no secrets exposed)."""
from django.contrib import admin
from core.models import (
    AuditLog,
    InventoryBatch,
    ModelExperiment,
    Notification,
    OutboxEvent,
    PickupRequest,
    PipelineRun,
    Product,
    Store,
    StoreProduct,
    StoreVerification,
    SupportRequest,
    User,
)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "role", "retailer_status", "business_name", "city", "is_active", "created_at")
    search_fields = ("username", "business_name", "city")
    list_filter = ("role", "retailer_status", "is_active")
    exclude = ("hashed_password",)
    readonly_fields = ("id", "created_at")


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "store_type", "pickup_supported", "is_active", "is_synthetic")
    search_fields = ("name", "region", "address")
    list_filter = ("region", "store_type", "is_active")
    readonly_fields = ("id", "created_at")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "unit_price", "demand_pattern", "is_store_specific", "is_synthetic")
    search_fields = ("sku", "name", "brand", "barcode")
    list_filter = ("category", "demand_pattern", "is_store_specific")
    readonly_fields = ("id", "created_at")


@admin.register(StoreProduct)
class StoreProductAdmin(admin.ModelAdmin):
    list_display = ("store", "product", "current_stock", "reserved_stock", "reorder_point", "is_active")
    search_fields = ("store__name", "product__sku", "product__name")
    list_filter = ("is_active",)


@admin.register(StoreVerification)
class StoreVerificationAdmin(admin.ModelAdmin):
    list_display = ("store", "status", "business_category", "updated_at")
    list_filter = ("status",)
    search_fields = ("store__name",)


@admin.register(PickupRequest)
class PickupRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "store_id", "status", "estimated_total", "stock_reserved", "stock_released", "expires_at")
    list_filter = ("status", "stock_reserved", "stock_released")


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    list_display = ("subject", "reporter_username", "target_type", "status", "created_at")
    list_filter = ("status", "target_type")
    search_fields = ("subject", "reporter_username")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor_username", "actor_role", "target_type", "created_at")
    list_filter = ("actor_role", "target_type")
    search_fields = ("action", "actor_username")
    readonly_fields = ("id", "actor_username", "actor_role", "action", "target_type", "target_id", "details_json", "created_at")


@admin.register(ModelExperiment)
class ModelExperimentAdmin(admin.ModelAdmin):
    list_display = ("experiment_name", "model_tier", "model_name", "wape", "mase", "n_series", "evaluated_at")
    list_filter = ("model_tier", "model_name", "is_synthetic")


@admin.register(PipelineRun)
class PipelineRunAdmin(admin.ModelAdmin):
    list_display = ("pipeline_name", "stage", "status", "records_in", "records_out", "started_at")
    list_filter = ("status", "stage")


admin.site.register(InventoryBatch)
admin.site.register(Notification)
admin.site.register(OutboxEvent)
