# STOCKALI — Roles & Permissions Guide

This document describes the role-based access control (RBAC), multi-tenant store scoping, and account provisioning implemented in STOCKALI.

---

## 1. System Roles (`users.role`)

Defined in [user.py](file:///c:/Projects/stockali/backend/app/models/user.py) and enforced by `require_roles(...)` in [security.py](file:///c:/Projects/stockali/backend/app/core/security.py):

| Role | `retailer_status` | Scope | Primary Purpose |
|---|---|---|---|
| `customer` | `null` or `pending` / `rejected` | User-scoped (`user_id`) | B2C store discovery, product comparison, shopping lists, pickup requests, restock alerts, profile & notification preferences |
| `retailer` | `approved` | Store-scoped (`Store.owner_id == user.id`) | Full management of owned stores: inventory, batches/FEFO, pricing, discounts, pickups, staff invitations, replenishment, and dark Intelligence Mode analytics |
| `staff` | `null` | Store + permission scoped (`StoreStaff`) | Store-assigned employee access restricted to active `StoreStaff` rows (`status == "active"`) and `permissions_json` (e.g., `pickups`, `inventory`, `pricing`) |
| `admin` | `null` | Platform-wide (`get_accessible_store_ids` returns `None`) | Retailer onboarding approval/rejection, store verification/suspension, catalog governance, stale-inventory/duplicate moderation, support review, platform settings, immutable `AuditLog`, and Intelligence Mode |

---

## 2. Registration & Privilege-Escalation Controls (`SEC-01`)

Enforced in `POST /api/v1/auth/register` ([auth.py](file:///c:/Projects/stockali/backend/app/api/v1/auth.py)):
1. **`admin` cannot self-register:** Requesting `role="admin"` returns `HTTP 403 Forbidden`.
2. **Retailer onboarding gate:** Requesting `role="retailer"` creates the user with `role="customer"` and `retailer_status="pending"`.
3. **Admin approval:** Only an `admin` can promote a pending applicant via `POST /api/v1/admin/retailers/{user_id}/review` (`decision="approved"` sets `role="retailer"` and `retailer_status="approved"`).
4. **Active status check:** Inactive accounts (`users.is_active == False`) are rejected during authentication (`get_current_user_optional` / `get_current_user` / login).

---

## 3. Multi-Tenant Store & Staff Permissions

Enforced by `require_store_access(db, user, store_id, permission)` and `get_accessible_store_ids(db, user, permission)` in [security.py](file:///c:/Projects/stockali/backend/app/core/security.py):
- **`admin`:** Unscoped access across all stores.
- **`retailer`:** Access strictly limited to stores where `Store.owner_id == current_user.id`.
- **`staff`:** Invited via `POST /api/v1/retailer/staff` ([retailer.py](file:///c:/Projects/stockali/backend/app/api/v1/retailer.py)). Access is granted only when `StoreStaff.status == "active"` **and** either `permission is None` or the required permission string (e.g., `"pickups"`, `"inventory"`, `"pricing"`) is present in `StoreStaff.permissions_json`.
- **`customer`:** Denied (`HTTP 403`) on all retailer, staff, and admin store-management endpoints.

---

## 4. Portal & Route Access Matrix

| Portal / Route | Theme | `customer` | `staff` | `retailer` | `admin` |
|---|---|---|---|---|---|
| `/marketplace`, `/map`, `/products/[id]`, `/stores/[id]` | Light Operational | Yes | Yes | Yes | Yes |
| `/shopping-lists`, `/account` | Light Operational | Yes | Yes | Yes | Yes |
| `/dashboard`, `/inventory`, `/retailer/operations`, `/replenishment` | Light Operational | No (`403`) | Scoped | Owned Stores | All Stores |
| `/forecasts`, `/signals`, `/research`, `/dashboard/command-center`, `/dashboard/graph-explorer` | Dark Intelligence | No (`403`) | Scoped | Owned Stores | All Stores |
| `/admin` | Light Operational | No (`403`) | No (`403`) | No (`403`) | Yes |

---

## 5. Provisioned Accounts Reference

### Local Development Demo Accounts (`app.seed_v3`)
Seeded with password from `SEED_DEMO_PASSWORD` in `.env`:
- `customer1` → `role="customer"`
- `retailer1` → `role="retailer"`, `retailer_status="approved"`
- `admin1` → `role="admin"`

### 7-Member Team Accounts (`app.scripts.provision_team`)
Provisioned idempotently with password from `TEAM_DEFAULT_PASSWORD` (see [provision_team.py](file:///c:/Projects/stockali/backend/app/scripts/provision_team.py)):
- `team_admin_1` → `role="admin"`
- `team_retailer_1`, `team_retailer_2`, `team_retailer_3` → `role="retailer"`, `retailer_status="approved"`
- `team_customer_1`, `team_customer_2`, `team_customer_3` → `role="customer"`

Manage activation/deactivation from CLI:
```bash
docker compose exec -T backend python -m app.scripts.provision_team --deactivate <username>
docker compose exec -T backend python -m app.scripts.provision_team --activate <username>
```
