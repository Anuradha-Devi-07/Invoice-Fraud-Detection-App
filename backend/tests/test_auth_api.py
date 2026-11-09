"""Sign-in, registration and role checks through the real FastAPI routes, with an in-memory fake database."""

import importlib
import sys
import types
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _module(name: str) -> types.ModuleType:
    """Import a module, or register an empty stand-in if its driver can't load on this machine."""
    try:
        return importlib.import_module(name)
    except ImportError:
        module = types.ModuleType(name)
        sys.modules[name] = module
        return module


dbmod = _module("app.db.database")
runnermod = _module("app.services.runner")

from app.api import auth, invoices, stats, users  # noqa: E402
from app.auth.security import hash_password  # noqa: E402


class FakeDB:
    class DuplicateEmail(Exception):
        pass

    def __init__(self):
        self.users: dict[int, dict] = {}
        self.invoices: dict[int, dict] = {}
        self.next_id = 1

    # users
    def _public(self, u):
        return {k: v for k, v in u.items() if k != "password_hash"}

    def create_user(self, name, email, password_hash, role="user"):
        if any(u["email"] == email.lower() for u in self.users.values()):
            raise self.DuplicateEmail(email)
        uid = self.next_id
        self.next_id += 1
        self.users[uid] = dict(id=uid, name=name, email=email.lower(), password_hash=password_hash, role=role,
                               is_active=True, created_at=datetime.now(timezone.utc), last_login_at=None)
        return self._public(self.users[uid])

    def get_user(self, uid):
        u = self.users.get(uid)
        return self._public(u) if u else None

    def get_user_by_email(self, email):
        u = next((u for u in self.users.values() if u["email"] == email.lower()), None)
        return dict(u) if u else None

    def list_users(self):
        return [self._public(u) for u in self.users.values()]

    def update_user(self, uid, **fields):
        self.users[uid].update(fields)
        return self._public(self.users[uid])

    def count_active_admins(self):
        return sum(1 for u in self.users.values() if u["role"] == "admin" and u["is_active"])

    def touch_last_login(self, uid):
        self.users[uid]["last_login_at"] = datetime.now(timezone.utc)

    # invoices
    def get_invoice(self, iid):
        return self.invoices.get(iid)

    def get_invoice_detail(self, iid):
        return dict(self.invoices[iid]) if iid in self.invoices else None

    def get_audit(self, iid, after_id=0):
        return []

    def list_invoices(self, status=None, risk=None):
        return list(self.invoices.values())

    def get_stats(self):
        return {"total": len(self.invoices)}


@pytest.fixture
def env(monkeypatch):
    fake = FakeDB()
    for name in ("DuplicateEmail", "create_user", "get_user", "get_user_by_email", "list_users", "update_user",
                 "count_active_admins", "touch_last_login", "get_invoice", "get_invoice_detail", "get_audit",
                 "list_invoices", "get_stats"):
        monkeypatch.setattr(dbmod, name, getattr(fake, name), raising=False)

    decisions = []

    def fake_resume(invoice_id, action, note, reviewer=None):
        decisions.append((invoice_id, action, reviewer["email"] if reviewer else None))
        fake.invoices[invoice_id]["status"] = "approved" if action == "approve" else "rejected"
        return fake.invoices[invoice_id]["status"]

    monkeypatch.setattr(runnermod, "resume_invoice", fake_resume, raising=False)

    app = FastAPI()
    for router in (auth.router, users.router, invoices.router, stats.router):
        app.include_router(router)

    admin = fake.create_user("Admin", "admin@test.local", hash_password("Admin@12345"), role="admin")
    fake.invoices[1] = {"id": 1, "status": "in_review", "file_path": "x.pdf", "thread_id": "t", "original_name": "x.pdf"}
    return types.SimpleNamespace(fake=fake, app=app, admin=admin, decisions=decisions)


def client(env) -> TestClient:
    return TestClient(env.app)


def signed_in(env, email, password) -> TestClient:
    c = client(env)
    assert c.post("/api/auth/login", json={"email": email, "password": password}).status_code == 200
    return c


def registered_user(env) -> TestClient:
    c = client(env)
    r = c.post("/api/auth/register", json={"name": "Priya", "email": "Priya@Test.local", "password": "User@12345"})
    assert r.status_code == 201, r.text
    return c


# Registration and sign-in -----------------------------------------------------------

def test_register_creates_signed_in_user(env):
    c = registered_user(env)
    me = c.get("/api/auth/me").json()
    assert me["email"] == "priya@test.local"
    assert me["role"] == "user"
    assert "password_hash" not in me


def test_register_duplicate_email(env):
    registered_user(env)
    r = client(env).post("/api/auth/register", json={"name": "Again", "email": "priya@test.local", "password": "Another@123"})
    assert r.status_code == 409


def test_register_validates_input(env):
    c = client(env)
    assert c.post("/api/auth/register", json={"name": "A", "email": "bad", "password": "short"}).status_code == 422


def test_login_wrong_password(env):
    r = client(env).post("/api/auth/login", json={"email": "admin@test.local", "password": "nope-nope"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password."


def test_login_unknown_email_same_message(env):
    r = client(env).post("/api/auth/login", json={"email": "ghost@test.local", "password": "whatever1"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password."


def test_logout_ends_session(env):
    c = signed_in(env, "admin@test.local", "Admin@12345")
    assert c.post("/api/auth/logout").status_code == 204
    assert c.get("/api/auth/me").status_code == 401


def test_deactivated_user_cannot_sign_in_or_keep_session(env):
    c = registered_user(env)
    uid = c.get("/api/auth/me").json()["id"]
    env.fake.users[uid]["is_active"] = False
    assert c.get("/api/auth/me").status_code == 401
    r = client(env).post("/api/auth/login", json={"email": "priya@test.local", "password": "User@12345"})
    assert r.status_code == 403


def test_tampered_cookie_rejected(env):
    c = client(env)
    c.cookies.set("ig_session", "not.a.token")
    assert c.get("/api/auth/me").status_code == 401


# Protected routes and roles --------------------------------------------------------

def test_signed_out_requests_are_rejected(env):
    c = client(env)
    for path in ("/api/stats", "/api/invoices", "/api/invoices/1", "/api/users"):
        assert c.get(path).status_code == 401, path


def test_user_can_view_but_not_decide(env):
    c = registered_user(env)
    assert c.get("/api/invoices").status_code == 200
    assert c.get("/api/stats").status_code == 200
    r = c.post("/api/invoices/1/decision", json={"action": "approve"})
    assert r.status_code == 403
    assert env.decisions == []


def test_admin_can_decide_and_is_recorded(env):
    c = signed_in(env, "admin@test.local", "Admin@12345")
    r = c.post("/api/invoices/1/decision", json={"action": "approve", "note": "ok"})
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    assert env.decisions == [(1, "approve", "admin@test.local")]


def test_user_cannot_manage_users(env):
    c = registered_user(env)
    assert c.get("/api/users").status_code == 403
    assert c.patch("/api/users/1", json={"role": "user"}).status_code == 403


def test_admin_manages_users(env):
    uid = registered_user(env).get("/api/auth/me").json()["id"]
    c = signed_in(env, "admin@test.local", "Admin@12345")
    assert len(c.get("/api/users").json()) == 2
    assert c.patch(f"/api/users/{uid}", json={"role": "admin"}).json()["role"] == "admin"
    r = c.post("/api/users", json={"name": "New Clerk", "email": "clerk@test.local", "password": "Clerk@1234"})
    assert r.status_code == 201
    assert r.json()["role"] == "user"


def test_admin_cannot_demote_or_deactivate_self(env):
    c = signed_in(env, "admin@test.local", "Admin@12345")
    aid = env.admin["id"]
    assert c.patch(f"/api/users/{aid}", json={"role": "user"}).status_code == 400
    assert c.patch(f"/api/users/{aid}", json={"is_active": False}).status_code == 400


def test_there_is_always_an_active_admin(env):
    # With two admins, one can remove the other...
    second = env.fake.create_user("Second", "second@test.local", hash_password("Second@123"), role="admin")
    c = signed_in(env, "admin@test.local", "Admin@12345")
    assert c.patch(f"/api/users/{second['id']}", json={"is_active": False}).status_code == 200
    # ...but the remaining admin can never remove itself, so at least one active admin always exists.
    assert c.patch(f"/api/users/{env.admin['id']}", json={"role": "user"}).status_code == 400
    assert env.fake.count_active_admins() == 1
