import pytest
from fastapi.testclient import TestClient
from main import app, packages_db
from auth.store import users_db, orgs_db
from models.auth_schemas import UserRole

client = TestClient(app)

@pytest.fixture(autouse=True)
def reset_db():
    """Resets users, orgs, and packages DB before each test."""
    users_db.clear()
    orgs_db.clear()
    packages_db.clear()

def test_user_registration_default_role():
    """Test user registration assigns default role = Compliance Officer."""
    response = client.post("/api/auth/register", json={
        "name": "Jane Compliance",
        "email": "jane@steelcorp.eu",
        "password": "Password123!",
        "organization_name": "SteelCorp EU"
    })
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["role"] == "Compliance Officer"
    assert data["user"]["email"] == "jane@steelcorp.eu"
    assert data["user"]["org_name"] == "SteelCorp EU"

def test_user_login_invalid_credentials():
    """Test login with incorrect password returns 401."""
    # Register user first
    client.post("/api/auth/register", json={
        "name": "Jane Compliance",
        "email": "jane@steelcorp.eu",
        "password": "Password123!",
        "organization_name": "SteelCorp EU"
    })

    # Wrong password
    response = client.post("/api/auth/login", json={
        "email": "jane@steelcorp.eu",
        "password": "WrongPassword!"
    })
    assert response.status_code == 401
    assert "Incorrect email or password" in response.json()["detail"]

def test_unauthenticated_requests_return_401():
    """Test calling protected endpoints without JWT returns 401."""
    res1 = client.get("/api/packages")
    assert res1.status_code == 401

    res2 = client.post("/api/rag/query", json={"query": "What is CBAM?"})
    assert res2.status_code == 401

def test_jwt_logout_token_blacklisting():
    """Test logout invalidates access token."""
    reg = client.post("/api/auth/register", json={
        "name": "John Officer",
        "email": "john@metallurgy.com",
        "password": "Password123!",
        "organization_name": "Metallurgy Inc"
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify access works before logout
    me1 = client.get("/api/auth/me", headers=headers)
    assert me1.status_code == 200

    # Logout
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Verify token is now blacklisted / forbidden
    me2 = client.get("/api/auth/me", headers=headers)
    assert me2.status_code == 401

def test_rbac_compliance_officer_cannot_access_admin_endpoints():
    """Test Compliance Officer receives 403 Forbidden when calling Admin endpoints."""
    reg = client.post("/api/auth/register", json={
        "name": "Officer Bob",
        "email": "bob@compliance.eu",
        "password": "Password123!",
        "organization_name": "Bob Org"
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Call admin users endpoint
    res = client.get("/api/admin/users", headers=headers)
    assert res.status_code == 403
    assert "Access forbidden" in res.json()["detail"]

def test_bootstrap_admin_and_admin_management():
    """Test initial admin creation and admin role management."""
    # Bootstrap initial admin
    admin_reg = client.post("/api/auth/bootstrap-admin", json={
        "secret_key": "carbontrace_admin_bootstrap_secret_2026",
        "name": "Master Admin",
        "email": "admin@carbontrace.eu",
        "password": "AdminSecret123!",
        "organization_name": "CarbonTrace Authority"
    })
    assert admin_reg.status_code == 201
    admin_token = admin_reg.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Admin can list users
    users_list = client.get("/api/admin/users", headers=admin_headers)
    assert users_list.status_code == 200
    assert len(users_list.json()) == 1

    # Register standard Compliance Officer
    officer_reg = client.post("/api/auth/register", json={
        "name": "Officer Alice",
        "email": "alice@importer.com",
        "password": "Password123!",
        "organization_name": "Importer Org"
    }).json()
    alice_id = officer_reg["user"]["user_id"]

    # Admin promotes Alice to Admin
    promote_res = client.put(f"/api/admin/users/{alice_id}/role", json={
        "user_id": alice_id,
        "new_role": "Admin"
    }, headers=admin_headers)
    assert promote_res.status_code == 200
    assert promote_res.json()["role"] == "Admin"

    # Now Alice can access Admin endpoint
    alice_token = client.post("/api/auth/login", json={
        "email": "alice@importer.com",
        "password": "Password123!"
    }).json()["access_token"]
    
    alice_admin_access = client.get("/api/admin/users", headers={"Authorization": f"Bearer {alice_token}"})
    assert alice_admin_access.status_code == 200

def test_organization_data_isolation():
    """Test Org A compliance officer cannot see or access Org B compliance packages."""
    # User A from Org A
    user_a = client.post("/api/auth/register", json={
        "name": "User A",
        "email": "userA@orga.com",
        "password": "Password123!",
        "organization_name": "Org A"
    }).json()
    token_a = user_a["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # User B from Org B
    user_b = client.post("/api/auth/register", json={
        "name": "User B",
        "email": "userB@orgb.com",
        "password": "Password123!",
        "organization_name": "Org B"
    }).json()
    token_b = user_b["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A uploads a package
    upload_res = client.post(
        "/api/packages/upload",
        files=[("files", ("declaration.pdf", b"%PDF-1.4 Dummy CBAM Declaration Content", "application/pdf"))],
        data={"package_name": "Org A Steel Shipment", "supplier_name": "Supplier A", "cn_code": "7207.11"},
        headers=headers_a
    )
    assert upload_res.status_code == 200
    pkg_id = upload_res.json()["package_id"]

    # User A can list and get the package
    pkgs_a = client.get("/api/packages", headers=headers_a).json()
    assert len(pkgs_a) == 1
    assert pkgs_a[0]["package_id"] == pkg_id

    # User B cannot see Org A package in package list
    pkgs_b = client.get("/api/packages", headers=headers_b).json()
    assert len(pkgs_b) == 0

    # User B direct attempt to get Org A package returns 403 Forbidden
    get_b = client.get(f"/api/packages/{pkg_id}", headers=headers_b)
    assert get_b.status_code == 403

    # Admin user can see packages from all orgs
    admin_reg = client.post("/api/auth/bootstrap-admin", json={
        "secret_key": "carbontrace_admin_bootstrap_secret_2026",
        "name": "Super Admin",
        "email": "superadmin@carbontrace.eu",
        "password": "AdminPassword123!",
        "organization_name": "Super Admin Org"
    }).json()
    admin_headers = {"Authorization": f"Bearer {admin_reg['access_token']}"}

    admin_pkgs = client.get("/api/packages", headers=admin_headers).json()
    assert len(admin_pkgs) == 1
    assert admin_pkgs[0]["package_id"] == pkg_id
