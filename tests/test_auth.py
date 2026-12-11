"""Вход, роли и безопасность токенов."""
from conftest import PASSWORD, login, make_superadmin, make_wash

from app.db.database import SessionLocal
from app.models import CarWash


def test_login_ok_and_wrong_password(client):
    w = make_wash()
    assert client.post("/api/auth/login", data={"username": w["admin"], "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "nobody", "password": "x"}).status_code == 401
    h = login(client, w["admin"])
    me = client.get("/api/auth/me", headers=h).json()
    assert me["role"] == "admin" and me["wash"]["name"] == "Мойка А"


def test_bruteforce_blocked_after_5_fails(client):
    w = make_wash()
    for _ in range(5):
        assert client.post("/api/auth/login", data={"username": w["admin"], "password": "bad"}).status_code == 401
    # Даже верный пароль не пускает, пока действует блокировка
    r = client.post("/api/auth/login", data={"username": w["admin"], "password": PASSWORD})
    assert r.status_code == 429
    # Другой логин не заблокирован
    login(client, w["w1_login"])


def test_successful_login_resets_fail_counter(client):
    w = make_wash()
    for _ in range(4):
        client.post("/api/auth/login", data={"username": w["admin"], "password": "bad"})
    login(client, w["admin"])
    for _ in range(4):
        client.post("/api/auth/login", data={"username": w["admin"], "password": "bad"})
    login(client, w["admin"])  # счётчик сброшен — снова пускает


def test_roles(client):
    w = make_wash()
    boss = make_superadmin()
    washer = login(client, w["w1_login"])
    admin = login(client, w["admin"])
    sa = login(client, boss)
    for path in ["/api/washers", "/api/records", "/api/reports", "/api/cash", "/api/audit", "/api/ai/status"]:
        assert client.get(path, headers=washer).status_code == 403, path
    assert client.get("/api/reports/me", headers=washer).status_code == 200
    assert client.get("/api/washes", headers=admin).status_code == 403
    assert client.get("/api/washes", headers=sa).status_code == 200
    assert client.get("/api/washers").status_code == 401  # без токена


def test_password_change_kills_old_tokens(client):
    w = make_wash()
    admin = login(client, w["admin"])
    old = login(client, w["w1_login"])
    assert client.get("/api/reports/me", headers=old).status_code == 200
    r = client.patch(f"/api/washers/{w['w1']}", json={"password": "newpass99"}, headers=admin)
    assert r.status_code == 200
    assert client.get("/api/reports/me", headers=old).status_code == 401
    login(client, w["w1_login"], "newpass99")


def test_logout_everywhere(client):
    w = make_wash()
    phone, laptop = login(client, w["admin"]), login(client, w["admin"])
    assert client.post("/api/auth/logout-all", headers=phone).status_code == 204
    assert client.get("/api/auth/me", headers=laptop).status_code == 401
    assert client.get("/api/auth/me", headers=phone).status_code == 401


def test_disabled_wash_blocks_existing_token(client):
    w = make_wash()
    h = login(client, w["admin"])
    with SessionLocal() as db:
        db.get(CarWash, w["wash"]).is_active = False
        db.commit()
    assert client.get("/api/auth/me", headers=h).status_code == 403


def test_health_and_security_headers(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
