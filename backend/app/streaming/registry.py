"""Apicurio Registry v2 client and JSON Schema validation."""
import json
import logging
from typing import Any

import httpx
import jsonschema

from app.core.config import settings

logger = logging.getLogger(__name__)

CUSTOMER_EVENT_SCHEMA: dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "StockaliCustomerEventV1",
    "type": "object",
    "required": [
        "event_id",
        "product_id",
        "session_id",
        "event_type",
        "event_date",
        "is_synthetic",
        "schema_version",
    ],
    "properties": {
        "event_id": {"type": "string", "minLength": 8},
        "store_id": {"type": ["string", "null"]},
        "product_id": {"type": "string", "minLength": 8},
        "session_id": {"type": "string", "minLength": 3, "maxLength": 64},
        "event_type": {
            "type": "string",
            "enum": ["view", "search", "oos_search", "notify_me", "unavailable_pickup"],
        },
        "event_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "is_synthetic": {"type": "boolean"},
        "schema_version": {"type": "string"},
    },
    "additionalProperties": False,
}

INVENTORY_EVENT_SCHEMA: dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "StockaliInventoryEventV1",
    "type": "object",
    "required": [
        "event_id",
        "store_id",
        "product_id",
        "new_stock",
        "event_ts",
        "is_synthetic",
        "schema_version",
    ],
    "properties": {
        "event_id": {"type": "string", "minLength": 8},
        "store_id": {"type": "string", "minLength": 8},
        "product_id": {"type": "string", "minLength": 8},
        "quantity_delta": {"type": "integer"},
        "new_stock": {"type": "integer", "minimum": 0},
        "reason": {"type": "string"},
        "event_ts": {"type": "string"},
        "is_synthetic": {"type": "boolean"},
        "schema_version": {"type": "string"},
    },
    "additionalProperties": False,
}

SCHEMAS = {
    "customer-event-v1": CUSTOMER_EVENT_SCHEMA,
    "inventory-event-v1": INVENTORY_EVENT_SCHEMA,
}

_SCHEMA_CACHE: dict[str, dict[str, Any]] = {}


def register_schemas(group_id: str = "stockali") -> dict[str, Any]:
    """Register all STOCKALI JSON Schemas in Apicurio Registry v2."""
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
