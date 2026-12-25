# dir: tests/integration_tests/user_group_tests
from uuid import uuid4


def _seed(api_client, h, what, locale="en-US"):
    api_client.post(f"/api/groups/seeders/{what}", json={"locale": locale}, headers=h)


def _count(api_client, h, url):
    r = api_client.get(url + "?perPage=-1", headers=h).json()
    api_client.get(url + "?perPage=3&orderBy=name&orderDirection=asc", headers=h)
    return r


def test_foods_only(api_client, unique_user_fn_scoped):
    h = unique_user_fn_scoped.token
    _seed(api_client, h, "foods")
    _count(api_client, h, "/api/foods")


def test_labels_then_foods_twice(api_client, unique_user_fn_scoped):
    h = unique_user_fn_scoped.token
    for what in ("labels", "foods", "units", "labels", "foods", "units"):
        _seed(api_client, h, what)
    _count(api_client, h, "/api/groups/labels")
    _count(api_client, h, "/api/units")


def test_existing_names(api_client, unique_user_fn_scoped):
    h = unique_user_fn_scoped.token
    for n in ("garlic", "Garlic", "onion"):
        api_client.post("/api/foods", json={"name": n}, headers=h)
    api_client.post("/api/groups/labels", json={"name": "Vegetables"}, headers=h)
    api_client.post("/api/units", json={"name": "cup"}, headers=h)
    for what in ("labels", "foods", "units"):
        _seed(api_client, h, what)
    api_client.get("/api/foods?search=garlic&perPage=10&orderBy=name&orderDirection=asc", headers=h)


def test_other_locales(api_client, unique_user_fn_scoped):
    h = unique_user_fn_scoped.token
    for locale in ("fr-FR", "de-DE", "xx-XX"):
        for what in ("labels", "foods", "units"):
            _seed(api_client, h, what, locale)
    _count(api_client, h, "/api/groups/labels")
