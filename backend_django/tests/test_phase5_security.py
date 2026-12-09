"""Phase 5 complete security, JWT, RBAC, IDOR, upload, and input-validation tests."""
import uuid
from datetime import datetime, timedelta, timezone
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from jose import jwt
from rest_framework.test import APIClient
from core.auth import create_access_token, hash_password
from core.models import Store, User


def _login_hdr(client: APIClient, username: str, password: str = "stockali123") -> dict:
    res = client.post("/api/v1/auth/login", {"username": username, "password": password}, format="json")
    assert res.status_code == 200
    return {"HTTP_AUTHORIZATION": f"Bearer {res.json()['access_token']}"}


def test_phase5_jwt_security_and_no_password_leak():
    client = APIClient()

    # Expired token -> 401
    expired = create_access_token({"sub": "customer1", "role": "customer"}, expires_delta=timedelta(minutes=-5))
    assert client.get("/api/v1/auth/me", HTTP_AUTHORIZATION=f"Bearer {expired}").status_code == 401

    # Tampered signature -> 401
    valid = create_access_token({"sub": "customer1", "role": "customer"})
    tampered = valid[:-4] + "XXXX"
    assert client.get("/api/v1/auth/me", HTTP_AUTHORIZATION=f"Bearer {tampered}").status_code == 401

    # Wrong audience -> 401
    wrong_aud = jwt.encode(
        {
            "sub": "customer1",
            "role": "customer",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
            "iss": settings.JWT_ISSUER,
            "aud": "wrong-audience",
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert client.get("/api/v1/auth/me", HTTP_AUTHORIZATION=f"Bearer {wrong_aud}").status_code == 401

    # No hashed_password exposed in /auth/me
    c_hdr = _login_hdr(client, "customer1")
    me = client.get("/api/v1/auth/me", **c_hdr)
    assert me.status_code == 200
    assert "hashed_password" not in me.json()

    # Inactive user rejected
    uname = f"sec_inact_{uuid.uuid4().hex[:8]}"
    try:
        User.objects.create(
            username=uname,
            hashed_password=hash_password("TempPass123!"),
            role="customer",
            is_active=False,
        )
        res = client.post("/api/v1/auth/login", {"username": uname, "password": "TempPass123!"}, format="json")
        assert res.status_code == 401
    finally:
        with connection.cursor() as cur:
            cur.execute("DELETE FROM users WHERE username = %s", [uname])


def test_phase5_cross_user_and_cross_store_idor_isolation():
    client = APIClient()
    c1_hdr = _login_hdr(client, "customer1")
    r1_hdr = _login_hdr(client, "retailer1")

    r1_stores = client.get("/api/v1/retailer/stores", **r1_hdr).json()
    sid = r1_stores[0]["id"]

    # Customer 1 creates a shopping list; temporary Customer 2 cannot modify or delete it
    sl = client.post("/api/v1/customer/shopping-lists", {"store_id": sid, "title": "Private List"}, format="json", **c1_hdr)
    assert sl.status_code in (200, 201)
    list_id = sl.json()["id"]

    c2_name = f"sec_cust2_{uuid.uuid4().hex[:8]}"
    r2_name = f"sec_ret2_{uuid.uuid4().hex[:8]}"
    try:
        User.objects.create(username=c2_name, hashed_password=hash_password("TempPass123!"), role="customer", is_active=True)
        User.objects.create(username=r2_name, hashed_password=hash_password("TempPass123!"), role="retailer", retailer_status="approved", is_active=True)
        c2_hdr = _login_hdr(client, c2_name, "TempPass123!")
        r2_hdr = _login_hdr(client, r2_name, "TempPass123!")

        assert client.patch(f"/api/v1/customer/shopping-lists/{list_id}", {"title": "Hijacked"}, format="json", **c2_hdr).status_code in (403, 404)
        assert client.delete(f"/api/v1/customer/shopping-lists/{list_id}", **c2_hdr).status_code in (403, 404)

        # Retailer 2 (does not own Retailer 1's store) is blocked (403)
        assert client.get(f"/api/v1/inventory/{sid}", **r2_hdr).status_code == 403
        assert client.get(f"/api/v1/sales/{sid}", **r2_hdr).status_code == 403
        assert client.get(f"/api/v1/forecasts/store/{sid}", **r2_hdr).status_code == 403
        assert client.get(f"/api/v1/retailer/verification/documents/{sid}/fake_doc", **r2_hdr).status_code == 403
    finally:
        client.delete(f"/api/v1/customer/shopping-lists/{list_id}", **c1_hdr)
        with connection.cursor() as cur:
            cur.execute("DELETE FROM users WHERE username IN (%s, %s)", [c2_name, r2_name])


def test_phase5_upload_traversal_sqli_and_validation():
    client = APIClient()
    c_hdr = _login_hdr(client, "customer1")
    r_hdr = _login_hdr(client, "retailer1")
    sid = client.get("/api/v1/retailer/stores", **r_hdr).json()[0]["id"]

    # Path traversal in doc_id -> 404, never leaks host files
    trav = client.get(f"/api/v1/retailer/verification/documents/{sid}/..%2F..%2Fetc%2Fpasswd", **r_hdr)
    assert trav.status_code == 404

    # Disallowed upload extension (.exe) -> 400
    bad_file = SimpleUploadedFile("payload.exe", b"MZ\x90\x00", content_type="application/x-msdownload")
    up = client.post("/api/v1/retailer/verification/upload", {"store_id": sid, "file": bad_file}, format="multipart", **r_hdr)
    assert up.status_code == 400

    # Missing store_id -> 400 (not 500)
    assert client.post("/api/v1/customer/shopping-lists", {"title": "No Store"}, format="json", **c_hdr).status_code == 400

    # SQL injection payload safely handled
    assert client.get("/api/v1/products?q=' OR 1=1 --").status_code == 200
    assert client.get("/api/v1/products/autocomplete?q='; DROP TABLE users; --").status_code == 200
