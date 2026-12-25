# dir: tests/api
import pytest
from uuid import uuid4

from lnbits.settings import AuthMethods, settings

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def sso():
    old = list(settings.auth_allowed_methods), settings.github_client_id, settings.github_client_secret
    settings.auth_allowed_methods = [AuthMethods.username_and_password.value, AuthMethods.github_auth.value]
    settings.github_client_id, settings.github_client_secret = "id", "secret"
    yield
    settings.auth_allowed_methods, settings.github_client_id, settings.github_client_secret = old


async def _user(http_client):
    name = "u" + uuid4().hex[:8]
    r = await http_client.post("/api/v1/auth/register", json={"username": name, "password": "secret1234", "password_repeat": "secret1234", "email": name + "@example.com"})
    token = r.json()["access_token"]
    h = {"Authorization": "Bearer " + token}
    me = (await http_client.get("/api/v1/auth", headers=h)).json()
    http_client.cookies.clear()
    return me["id"], h


async def test_login_without_user(http_client):
    await http_client.get("/api/v1/auth/github")


async def test_login_empty_user(http_client):
    await http_client.get("/api/v1/auth/github?user_id=")


async def test_link_self(http_client):
    uid, h = await _user(http_client)
    await http_client.get("/api/v1/auth/github?user_id=" + uid, headers=h)


async def test_link_cookie(http_client):
    uid, h = await _user(http_client)
    token = h["Authorization"].split()[1]
    await http_client.get("/api/v1/auth/github?user_id=" + uid, headers={"Cookie": "cookie_access_token=" + token})


async def test_link_other(http_client):
    uid, h = await _user(http_client)
    other, _ = await _user(http_client)
    await http_client.get("/api/v1/auth/github?user_id=" + other, headers=h)


async def test_link_anonymous(http_client):
    uid, h = await _user(http_client)
    await http_client.get("/api/v1/auth/github?user_id=" + uid)


async def test_unknown_provider(http_client):
    await http_client.get("/api/v1/auth/nope")


async def test_unknown_provider_with_user(http_client):
    await http_client.get("/api/v1/auth/nope?user_id=abc")
