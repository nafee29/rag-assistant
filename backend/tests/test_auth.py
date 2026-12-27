"""Only a valid, fresh token from the website gets in, and each role gets only its own powers."""

import time
import uuid
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app import auth, make_admin, seed_demo
from app.config import ROOT, get_settings
from app.main import app
from app.models import Conversation, Message, User
from app.search import search
from tests.test_access import PRIVATE_TEXT, add_version, texts  # noqa: F401

KEY = Ed25519PrivateKey.generate()
PDF = {"file": ("a.pdf", b"%PDF-1.7 fake")}


@pytest.fixture
def api(db, monkeypatch):
    key = SimpleNamespace(key=KEY.public_key())
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda token: key)
    monkeypatch.setattr(auth, "_keys", lambda: keys)
    with TestClient(app) as client:
        yield client


def bearer(key=KEY, algorithm="EdDSA", **changes) -> dict[str, str]:
    claims = {
        "sub": str(uuid.uuid4()),
        "email": "ana@example.com",
        "iss": get_settings().auth_issuer,
        "aud": get_settings().auth_audience,
        "exp": time.time() + 60,
    } | changes
    claims = {k: v for k, v in claims.items() if v is not None}
    return {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm=algorithm)}"}


def as_user(user: User) -> dict[str, str]:
    return bearer(sub=str(user.id), email=user.email)


def test_a_valid_token_creates_a_member_once(api, db):
    headers = bearer()
    assert api.get("/me", headers=headers).json() == {"role": "member"}
    assert api.get("/me", headers=headers).json() == {"role": "member"}
    assert db.query(User).count() == 1


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer nonsense"},
        bearer(exp=time.time() - 60),
        bearer(exp=None),
        bearer(aud="someone-else"),
        bearer(iss="someone-else"),
        bearer(sub="not-an-id"),
        bearer(key=Ed25519PrivateKey.generate()),
        bearer(key="", algorithm="none"),
        bearer(key="a-shared-secret-that-is-long-enough", algorithm="HS256"),
    ],
)
def test_bad_tokens_are_refused(api, db, headers):
    assert api.get("/documents", headers=headers).status_code == 401
    assert db.query(User).count() == 0


def test_a_token_cannot_ask_for_the_admin_role(api):
    assert api.get("/me", headers=bearer(role="admin")).json() == {"role": "member"}


def test_every_route_except_health_needs_sign_in(api):
    open_routes = {"/health", "/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
    for path, methods in api.get("/openapi.json").json()["paths"].items():
        if path in open_routes:
            continue
        for method in methods:
            url = path.replace("{document_id}", str(uuid.uuid4()))
            url = url.replace("{version_id}", str(uuid.uuid4()))
            assert api.request(method, url).status_code == 401, f"{method} {path}"


def test_guests_see_only_the_demo(api, db, make_user, add_version):  # noqa: F811
    ana, guest = make_user("ana"), make_user("guest", "guest")
    add_version(ana, PRIVATE_TEXT)
    add_version(ana, "The shared bonus is 10 percent", visibility="shared")
    add_version(ana, "The demo bonus is 1 percent", visibility="demo")
    assert texts(search(db, guest, "bonus")) == ["The demo bonus is 1 percent"]
    listed = api.get("/documents", headers=as_user(guest)).json()
    assert [d["visibility"] for d in listed] == ["demo"]
    assert api.post("/documents", headers=as_user(guest), files=PDF).status_code == 403


def test_members_never_see_demo_documents(db, make_user, add_version):  # noqa: F811
    ana, ben = make_user("ana"), make_user("ben")
    add_version(ana, "The demo bonus is 1 percent", visibility="demo")
    assert search(db, ben, "bonus") == []


def test_only_admins_share_and_manage_shared_documents(api, db, make_user, add_version):  # noqa: F811
    ana, boss = make_user("ana"), make_user("boss", "admin")
    share = {"files": PDF, "data": {"shared": "true"}}
    assert api.post("/documents", headers=as_user(ana), **share).status_code == 403
    reply = api.post("/documents", headers=as_user(boss), **share)
    assert reply.json()["document"]["visibility"] == "shared"

    shared_id = reply.json()["document"]["id"]
    seen = api.get("/documents", headers=as_user(ana)).json()
    assert [(d["id"], d["can_edit"]) for d in seen] == [(shared_id, False)]
    assert api.delete(f"/documents/{shared_id}", headers=as_user(ana)).status_code == 404

    private, _ = add_version(ana, PRIVATE_TEXT)
    assert api.delete(f"/documents/{private.id}", headers=as_user(boss)).status_code == 404


def test_daily_question_limits(api, db, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "questions_per_day", 1)
    monkeypatch.setattr(get_settings(), "all_guests_questions_per_day", 1)
    ana, first, second = make_user("ana"), make_user("g1", "guest"), make_user("g2", "guest")
    for user in (ana, first):
        conversation = Conversation(id=uuid.uuid4(), user_id=user.id, title="t")
        db.add(conversation)
        db.flush()
        db.add(Message(conversation_id=conversation.id, role="user", content="q"))
    db.commit()
    ask = {"json": {"question": "Another?"}}
    assert api.post("/chat", headers=as_user(ana), **ask).status_code == 429
    # A new guest identity does not get around the limit that all guests share.
    assert api.post("/chat", headers=as_user(second), **ask).status_code == 429


def test_file_limit(api, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "files_per_user", 0)
    reply = api.post("/documents", headers=as_user(make_user("ana")), files=PDF)
    assert reply.status_code == 429


def test_uploads_cannot_fill_the_disk(api, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_total_upload_mb", 0)
    reply = api.post("/documents", headers=as_user(make_user("ana")), files=PDF)
    assert reply.status_code == 507


def test_make_admin_needs_a_real_account(db, make_user):
    make_user("ana")
    assert "now an admin" in make_admin.make_admin("ana@example.com")
    assert "Found 0" in make_admin.make_admin("nobody@example.com")


def test_demo_documents_load_once(db):
    assert seed_demo.seed(db, ROOT / "sample_docs") == 10
    assert seed_demo.seed(db, ROOT / "sample_docs") == 0
