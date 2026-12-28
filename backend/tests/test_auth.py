from datetime import timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import RefreshToken, User
from app.models.entities import utcnow
from tests.conftest import PASSWORD, register

BASE = "/api/v1/auth"


def test_passwords_are_hashed():
    hashed = hash_password(PASSWORD)
    assert hashed.startswith("$argon2id$") and PASSWORD not in hashed
    assert verify_password(PASSWORD, hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password(PASSWORD, None)


def test_register_login_and_me(client):
    register(client, "Ana@Example.com")
    r = client.post(f"{BASE}/login", json={"email": "ana@example.com", "password": PASSWORD})
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get(f"{BASE}/me", headers=headers).json()["email"] == "ana@example.com"
    assert "password" not in r.text
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_duplicate_email(client, auth):
    body = {"email": "ANA@example.com", "password": PASSWORD, "display_name": "B"}
    assert client.post(f"{BASE}/register", json=body).status_code == 409


@pytest.mark.parametrize(
    "change", [{"email": "nope"}, {"password": "short"}, {"password": "aaaaaaaaaaaa"}, {"display_name": "  "}]
)
def test_invalid_registration(client, change):
    body = {"email": "a@example.com", "password": PASSWORD, "display_name": "A", **change}
    r = client.post(f"{BASE}/register", json=body)
    assert r.status_code == 422
    assert "aaaaaaaaaaaa" not in r.text  # rejected input is not echoed


def test_wrong_password_and_unknown_email_look_the_same(client, auth):
    a = client.post(f"{BASE}/login", json={"email": "ana@example.com", "password": "wrong-password"})
    b = client.post(f"{BASE}/login", json={"email": "ghost@example.com", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


PROTECTED = ["/portfolios", "/watchlist", "/market/indices", "/companies/HLDN.SIM", "/documents", "/reports",
             "/ai/conversations", "/screens"]  # fmt: skip


@pytest.mark.parametrize("path", PROTECTED)
def test_protected_routes(client, path):
    assert client.get(f"/api/v1{path}").status_code == 401
    assert client.get(f"/api/v1{path}", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_every_route_outside_auth_and_system_needs_a_token(client):
    """Guards against a new router being added without protection."""
    public = {"/api/v1/health", "/api/v1/status"}
    checked = 0
    for path, methods in client.get("/api/openapi.json").json()["paths"].items():
        if path in public or path.startswith("/api/v1/auth/"):
            continue
        for method in methods:
            url = path.replace("{", "").replace("}", "")
            assert client.request(method, url).status_code == 401, (method, path)
            checked += 1
    assert checked > 30


def test_forged_and_expired_tokens(client, auth, db):
    user = db.query(User).one()
    expired = create_access_token(user.id, expires=timedelta(seconds=-1))
    forged = jwt.encode({"sub": user.id, "type": "access", "exp": 9999999999}, "x" * 32, algorithm="HS256")
    unsigned = jwt.encode({"sub": user.id, "type": "access", "exp": 9999999999}, None, algorithm="none")
    for token in (expired, forged, unsigned):
        assert client.get(f"{BASE}/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_refresh_rotates(client, auth):
    first = client.cookies["finvest_refresh"]
    assert client.post(f"{BASE}/refresh").status_code == 200
    assert client.cookies["finvest_refresh"] != first


def test_reused_refresh_token_ends_the_session(client, auth, db):
    stolen = client.cookies["finvest_refresh"]
    client.post(f"{BASE}/refresh")
    current = client.cookies["finvest_refresh"]
    db.query(RefreshToken).filter(RefreshToken.revoked_at.is_not(None)).update(
        {"revoked_at": utcnow() - timedelta(minutes=5)}
    )
    db.commit()
    client.cookies.clear()
    for token in (stolen, current):
        r = client.post(f"{BASE}/refresh", headers={"Cookie": f"finvest_refresh={token}"})
        assert r.status_code == 401


def test_logout_revokes_immediately(client, auth):
    token = client.cookies["finvest_refresh"]
    assert client.post(f"{BASE}/logout").status_code == 204
    client.cookies.clear()
    assert client.post(f"{BASE}/refresh", headers={"Cookie": f"finvest_refresh={token}"}).status_code == 401


def test_change_password(client, auth):
    body = {"current_password": "not-it-at-all", "new_password": "another-good-one"}
    assert client.post(f"{BASE}/password", json=body, headers=auth).status_code == 401
    body["current_password"] = PASSWORD
    assert client.post(f"{BASE}/password", json=body, headers=auth).status_code == 200
    old = client.post(f"{BASE}/login", json={"email": "ana@example.com", "password": PASSWORD})
    assert old.status_code == 401


def test_login_is_rate_limited(client):
    body = {"email": "a@example.com", "password": "wrong-password"}
    codes = [client.post(f"{BASE}/login", json=body).status_code for _ in range(22)]
    assert codes[0] == 401 and 429 in codes


def test_delete_account_removes_everything(client, guest, db):
    assert client.delete(f"{BASE}/me", headers=guest).status_code == 204
    assert db.query(User).count() == 0 and db.query(RefreshToken).count() == 0


def test_old_guests_are_removed(client, guest, db):
    db.query(User).update({"created_at": utcnow() - timedelta(days=2)})
    db.commit()
    client.post(f"{BASE}/demo")
    assert db.query(User).count() == 1


def test_production_refuses_unsafe_settings():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(environment="production")
    with pytest.raises(ValidationError, match="ANTHROPIC_API_KEY"):
        Settings(ai_provider="anthropic", anthropic_api_key=None)
    url = Settings(database_url="postgres://u:p@h/db").database_url
    assert url == "postgresql+psycopg://u:p@h/db"


def test_cors_only_allows_configured_origins(client):
    ask = {"Access-Control-Request-Method": "GET"}
    good = client.options("/api/v1/portfolios", headers={"Origin": get_settings().cors_origin_list[0], **ask})
    bad = client.options("/api/v1/portfolios", headers={"Origin": "https://evil.example", **ask})
    assert good.headers["access-control-allow-origin"] == get_settings().cors_origin_list[0]
    assert "access-control-allow-origin" not in bad.headers
