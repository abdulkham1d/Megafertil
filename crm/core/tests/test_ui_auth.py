"""Session login for the CRM UI (`/api/ui/auth/*`): roles, CSRF, no-role users."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.roles import role_of

User = get_user_model()

ME = "/api/ui/auth/me"
LOGIN = "/api/ui/auth/login"
LOGOUT = "/api/ui/auth/logout"


@pytest.fixture
def consultant_with_password(consultant_user):
    consultant_user.set_password("pw-consultant")
    consultant_user.save()
    return consultant_user


@pytest.mark.django_db
def test_me_is_anonymous_without_a_session():
    r = Client().get(ME)
    assert r.status_code == 200
    assert r.json() == {"authenticated": False}
    assert "csrftoken" in r.cookies  # the SPA reads it for the login POST


@pytest.mark.django_db
def test_login_logout_round_trip(consultant_with_password):
    client = Client()
    r = client.post(
        LOGIN,
        {"username": "consultant", "password": "pw-consultant"},
        content_type="application/json",
    )
    assert r.status_code == 200
    body = r.json()
    assert body["authenticated"] and body["username"] == "consultant"
    assert body["role"] == "consultant"
    assert body["permissions"] == {
        "kb_view": True,
        "kb_draft_uz": True,
        "kb_approve_uz": False,
        "kb_approve": False,
        "calls_view": True,
    }
    assert client.get(ME).json()["role"] == "consultant"
    assert client.post(LOGOUT).status_code == 204
    assert client.get(ME).json() == {"authenticated": False}


@pytest.mark.django_db
def test_admin_permissions(admin_user):
    admin_user.set_password("pw-admin")
    admin_user.save()
    client = Client()
    r = client.post(
        LOGIN, {"username": "admin", "password": "pw-admin"}, content_type="application/json"
    )
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert all(r.json()["permissions"].values())


@pytest.mark.django_db
def test_bad_credentials_and_unknown_user(consultant_with_password):
    client = Client()
    r = client.post(
        LOGIN, {"username": "consultant", "password": "wrong"}, content_type="application/json"
    )
    assert r.status_code == 401
    r = client.post(LOGIN, {"username": "nobody", "password": "x"}, content_type="application/json")
    assert r.status_code == 401
    assert client.get(ME).json() == {"authenticated": False}


@pytest.mark.django_db
def test_user_without_a_role_cannot_log_in(roles):
    user = User.objects.create_user("norole", password="pw-norole")
    assert role_of(user) is None
    client = Client()
    r = client.post(
        LOGIN, {"username": "norole", "password": "pw-norole"}, content_type="application/json"
    )
    assert r.status_code == 403
    assert client.get(ME).json() == {"authenticated": False}
    # A session that exists (admin login) but has no role is refused by every UI endpoint.
    client.force_login(user)
    assert client.get("/api/ui/kb/meta").status_code == 403
    assert client.get("/api/ui/calls").status_code == 403


@pytest.mark.django_db
def test_inactive_user_is_refused(consultant_with_password):
    consultant_with_password.is_active = False
    consultant_with_password.save()
    r = Client().post(
        LOGIN,
        {"username": "consultant", "password": "pw-consultant"},
        content_type="application/json",
    )
    assert r.status_code == 401


@pytest.mark.django_db
def test_csrf_is_enforced_on_login_and_mutations(consultant_with_password, kb_entries):
    client = Client(enforce_csrf_checks=True)
    creds = {"username": "consultant", "password": "pw-consultant"}
    assert client.post(LOGIN, creds, content_type="application/json").status_code == 403
    token = client.get(ME).cookies["csrftoken"].value
    r = client.post(LOGIN, creds, content_type="application/json", headers={"X-CSRFToken": token})
    assert r.status_code == 200
    draft = {"question_uz": "q", "answer_uz": "a"}
    url = "/api/ui/kb/entries/511/uz"
    assert client.put(url, draft, content_type="application/json").status_code == 403
    # Django rotates the token on login: the old one is refused, the SPA must read the
    # cookie again for every request
    stale = client.put(url, draft, content_type="application/json", headers={"X-CSRFToken": token})
    assert stale.status_code == 403
    token = client.cookies["csrftoken"].value
    r = client.put(url, draft, content_type="application/json", headers={"X-CSRFToken": token})
    assert r.status_code == 200
    # reads never need the token
    assert client.get("/api/ui/kb/entries/511").status_code == 200


@pytest.mark.django_db
def test_every_ui_endpoint_requires_a_session(kb_entries, call):
    anonymous = Client()
    for method, url in [
        ("get", "/api/ui/kb/meta"),
        ("get", "/api/ui/kb/entries"),
        ("get", "/api/ui/kb/entries/numbers"),
        ("get", "/api/ui/kb/entries/511"),
        ("put", "/api/ui/kb/entries/511/uz"),
        ("post", "/api/ui/kb/entries/511/approve-uz"),
        ("post", "/api/ui/kb/entries/511/approve"),
        ("post", "/api/ui/kb/entries/511/clear-review"),
        ("get", "/api/ui/calls"),
        ("get", f"/api/ui/calls/{call.pk}"),
        ("get", f"/api/ui/calls/{call.pk}/recording"),
    ]:
        r = getattr(anonymous, method)(url, content_type="application/json")
        assert r.status_code == 401, (method, url, r.status_code)
