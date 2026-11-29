"""Apicurio Registry v2 client, versioned schemas, compatibility & validation."""
import json
import logging
from typing import Any

import httpx
import jsonschema

from app.core.config import settings

logger = logging.getLogger(__name__)


def _envelope_schema(title: str, event_type_enum: list[str], payload_schema: dict[str, Any]) -> dict[str, Any]:
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": title,
        "type": "object",
        "required": [
            "event_id",
            "event_type",
            "event_timestamp",
            "store_id",
            "product_id",
            "event_source",
            "schema_version",
            "payload",
        ],
        "properties": {
            "event_id": {"type": "string", "minLength": 8},
            "event_type": {"type": "string", "enum": event_type_enum},
            "event_timestamp": {"type": "string", "minLength": 10},
            "store_id": {"type": ["string", "null"]},
            "product_id": {"type": ["string", "null"]},
            "event_source": {"type": "string", "minLength": 2},
            "schema_version": {"type": "string", "minLength": 3},
            "payload": payload_schema,
        },
        "additionalProperties": False,
    }


SALES_EVENT_SCHEMA = _envelope_schema(
    "StockaliSalesEventV1",
    ["sale.recorded"],
    {
        "type": "object",
        "required": ["sale_date", "units_sold", "price", "revenue", "is_promo", "is_synthetic"],
        "properties": {
            "sale_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
            "units_sold": {"type": "integer", "minimum": 0},
            "price": {"type": "number", "minimum": 0},
            "revenue": {"type": "number", "minimum": 0},
            "is_promo": {"type": "boolean"},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

INVENTORY_EVENT_SCHEMA = _envelope_schema(
    "StockaliInventoryEventV1",
    ["inventory.updated"],
    {
        "type": "object",
        "required": ["previous_stock", "new_stock", "quantity_delta", "reorder_point", "is_synthetic"],
        "properties": {
            "previous_stock": {"type": "integer", "minimum": 0},
            "new_stock": {"type": "integer", "minimum": 0},
            "quantity_delta": {"type": "integer"},
            "reorder_point": {"type": "integer", "minimum": 0},
            "pending_orders": {"type": "integer", "minimum": 0},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

CUSTOMER_SEARCH_SCHEMA = _envelope_schema(
    "StockaliCustomerSearchV1",
    ["customer.search", "customer.view"],
    {
        "type": "object",
        "required": ["session_id", "is_synthetic"],
        "properties": {
            "session_id": {"type": "string", "minLength": 2},
            "query": {"type": ["string", "null"]},
            "category": {"type": ["string", "null"]},
            "result_count": {"type": "integer", "minimum": 0},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

OOS_SEARCH_SCHEMA = _envelope_schema(
    "StockaliOosSearchV1",
    ["customer.oos_search"],
    {
        "type": "object",
        "required": ["session_id", "event_date", "is_synthetic"],
        "properties": {
            "session_id": {"type": "string", "minLength": 2},
            "event_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

RESTOCK_REQUEST_SCHEMA = _envelope_schema(
    "StockaliRestockRequestV1",
    ["restock.requested"],
    {
        "type": "object",
        "required": ["request_id", "status", "is_synthetic"],
        "properties": {
            "request_id": {"type": "string", "minLength": 8},
            "session_id": {"type": ["string", "null"]},
            "status": {"type": "string", "enum": ["open", "fulfilled", "cancelled"]},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

PICKUP_REQUEST_SCHEMA = _envelope_schema(
    "StockaliPickupRequestV1",
    ["pickup.unavailable", "pickup.requested"],
    {
        "type": "object",
        "required": ["session_id", "event_date", "status", "is_synthetic"],
        "properties": {
            "session_id": {"type": "string", "minLength": 2},
            "event_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
            "status": {"type": "string"},
            "is_synthetic": {"type": "boolean"},
        },
        "additionalProperties": True,
    },
)

SCHEMAS: dict[str, dict[str, Any]] = {
    "sales-event-v1": SALES_EVENT_SCHEMA,
    "inventory-event-v1": INVENTORY_EVENT_SCHEMA,
    "customer-search-v1": CUSTOMER_SEARCH_SCHEMA,
    "oos-search-v1": OOS_SEARCH_SCHEMA,
    "restock-request-v1": RESTOCK_REQUEST_SCHEMA,
    "pickup-request-v1": PICKUP_REQUEST_SCHEMA,
}

EVENT_TYPE_TO_ARTIFACT: dict[str, str] = {
    "sale.recorded": "sales-event-v1",
    "inventory.updated": "inventory-event-v1",
    "customer.search": "customer-search-v1",
    "customer.view": "customer-search-v1",
    "customer.oos_search": "oos-search-v1",
    "restock.requested": "restock-request-v1",
    "pickup.unavailable": "pickup-request-v1",
    "pickup.requested": "pickup-request-v1",
}

_SCHEMA_CACHE: dict[str, dict[str, Any]] = {}


def register_schemas(group_id: str = "stockali") -> dict[str, Any]:
    """Register all 6 STOCKALI JSON Schemas in Apicurio Registry v2 with BACKWARD compatibility."""
    base = settings.apicurio_registry_url.rstrip("/")
    results: dict[str, Any] = {}
    with httpx.Client(timeout=10.0) as client:
        for artifact_id, schema in SCHEMAS.items():
            url = f"{base}/groups/{group_id}/artifacts"
            resp = client.post(
                url,
                params={"ifExists": "RETURN_OR_UPDATE"},
                headers={
                    "Content-Type": "application/json",
                    "X-Registry-ArtifactId": artifact_id,
                    "X-Registry-ArtifactType": "JSON",
                },
                content=json.dumps(schema),
            )
            resp.raise_for_status()
            meta = resp.json()

            # Configure BACKWARD compatibility rule on artifact
            rule_url = f"{base}/groups/{group_id}/artifacts/{artifact_id}/rules"
            client.post(
                rule_url,
                headers={"Content-Type": "application/json"},
                json={"type": "COMPATIBILITY", "config": "BACKWARD"},
            )

            _SCHEMA_CACHE[artifact_id] = schema
            results[artifact_id] = {
                "globalId": meta.get("globalId"),
                "version": meta.get("version"),
                "state": meta.get("state"),
            }
    return results


def fetch_schema(artifact_id: str, group_id: str = "stockali") -> dict[str, Any]:
    """Fetch JSON Schema from Apicurio Registry (with local cache)."""
    if artifact_id in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[artifact_id]
    base = settings.apicurio_registry_url.rstrip("/")
    url = f"{base}/groups/{group_id}/artifacts/{artifact_id}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url)
        if resp.status_code == 404:
            register_schemas(group_id=group_id)
            resp = client.get(url)
        resp.raise_for_status()
        schema = resp.json()
        _SCHEMA_CACHE[artifact_id] = schema
        return schema


def validate_against_registry(artifact_id: str, payload: dict[str, Any]) -> None:
    """Validate payload against schema fetched from Apicurio Registry."""
    schema = fetch_schema(artifact_id)
    jsonschema.validate(instance=payload, schema=schema)


def list_registered_artifacts(group_id: str = "stockali") -> list[dict[str, Any]]:
    """List artifacts registered in Apicurio Registry."""
    base = settings.apicurio_registry_url.rstrip("/")
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{base}/groups/{group_id}/artifacts")
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        return resp.json().get("artifacts", [])
