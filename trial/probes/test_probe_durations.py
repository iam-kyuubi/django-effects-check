# dir: hc/api/tests
import json
from uuid import UUID

import pytest

from hc.accounts.models import Profile, Project
from hc.api.models import Channel, Check

KEY = "X" * 32


@pytest.fixture
def project(django_user_model):
    user = django_user_model.objects.create_user("alice", "alice@example.org", "p")
    project = Project.objects.create(owner=user, api_key=KEY)
    Profile.objects.create(user=user, check_limit=500)
    return project


def post(client, url, data, key=KEY):
    body = data if isinstance(data, str) else json.dumps(data)
    return client.post(url, body, content_type="application/json", HTTP_X_API_KEY=key)


VALUES = [
    60, 59, 0, -1, 3600, 31536000, 31536001, True, False, None, 90.0, 1.5,
    "90s", "59s", "60s", "1m", "5m", "2h", "1d", "365d", "366d", "0s", "05m",
    "5M", "5 m", " 5m", "5m\n", "-5m", "1.5h", "1h30m", "5w", "5", "3600", "",
    "m", "oops", "\u0665m", "999999999d", "9999999999s", [], {},
]


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["timeout", "grace"])
def test_create_values(client, project, field):
    for value in VALUES:
        post(client, "/api/v3/checks/", {field: value})


@pytest.mark.django_db
def test_huge_int_timeout(client, project):
    client.raise_request_exception = False
    post(client, "/api/v3/checks/", {"timeout": 10**20})


@pytest.mark.django_db
def test_update_values(client, project):
    code = UUID("11111111-1111-1111-1111-111111111111")
    check = Check.objects.create(project=project, name="a", code=code)
    url = f"/api/v3/checks/{check.code}"
    for data in [
        {"timeout": "5m", "grace": "2h"},
        {"timeout": 600},
        {"grace": "1x"},
        {"timeout": None},
        {},
        {"schedule": "* * * * *", "timeout": "1d", "grace": "90s"},
        {"schedule": "12:34", "tz": "Europe/Kiev"},
        {"timeout": "1d"},
        {"timeout": "bad", "grace": "bad"},
    ]:
        post(client, url, data)
        client.get(url, HTTP_X_API_KEY=KEY)


@pytest.mark.django_db
def test_unique(client, project):
    Check.objects.create(project=project, name="old")
    for data in [
        {"timeout": "1d", "unique": ["timeout"]},
        {"timeout": 86400, "unique": ["timeout"]},
        {"grace": "1h", "unique": ["grace"]},
        {"grace": "2h", "unique": ["grace"], "name": "new"},
        {"grace": "2h", "unique": ["grace"], "name": "again"},
        {"unique": ["timeout"]},
    ]:
        post(client, "/api/v3/checks/", data)


@pytest.mark.django_db
def test_other_fields(client, project):
    Channel.objects.create(project=project, name="mail", kind="email")
    for data in [
        {"name": "Foo Bar", "channels": "*"},
        {"name": "caf\u00e9", "channels": "mail", "tags": "a b"},
        {"name": "a\x00b"},
        {"name": None},
        {"name": 5},
        {"desc": "x" * 10001},
        {"schedule": "bad"},
        {"schedule": "* * * * *", "tz": "nope"},
        {"channels": "nope"},
        {"methods": "GET"},
        {"unique": "name"},
        {"unique": ["nope"]},
        "[1]",
        "not json",
        "",
    ]:
        post(client, "/api/v1/checks/", data)
    post(client, "/api/v3/checks/", {"timeout": "5m"}, key="Y" * 32)
    post(client, "/api/v3/checks/", {"timeout": "5m"}, key="")


@pytest.mark.django_db
def test_docs_page(client):
    client.get("/docs/api/")
