# dir: cookbook/tests/api
import json

import pytest
from django.contrib import auth
from django_scopes import scopes_disabled

from cookbook.models import ConnectorConfig, RecipeImport, Storage, Sync, SyncLog

J = "application/json"


@pytest.fixture
def mocker():
    """These projects ship no pytest-mock."""
    from unittest import mock
    started = []

    def start(p):
        started.append(p)
        return p.start()

    class Patch:
        def __call__(self, *a, **k):
            return start(mock.patch(*a, **k))

        def object(self, *a, **k):
            return start(mock.patch.object(*a, **k))

    class Mocker:
        patch = Patch()

    yield Mocker()
    for p in reversed(started):
        p.stop()


def _setup(c, space, tmp):
    with scopes_disabled():
        user = auth.get_user(c)
        st = Storage.objects.create(name="disk", method=Storage.LOCAL, created_by=user, space=space, username="n", password="p", token="t", path=str(tmp))
        sy = Sync.objects.create(storage=st, path=str(tmp), space=space)
        log = SyncLog.objects.create(sync=sy, status="SUCCESS", msg="ok")
    return st, sy, log


def test_storage(a1_s1, space_1, tmp_path):
    st, sy, log = _setup(a1_s1, space_1, tmp_path)
    a1_s1.get("/api/storage/")
    a1_s1.get("/api/storage/%s/" % st.pk)
    a1_s1.post("/api/storage/", json.dumps({"name": "new", "method": "LOCAL"}), content_type=J)
    a1_s1.post("/api/storage/", json.dumps({"name": "cloud", "method": "NEXTCLOUD", "url": "http://x", "username": "u", "password": "p"}), content_type=J)
    a1_s1.patch("/api/storage/%s/" % st.pk, json.dumps({"name": "renamed"}), content_type=J)


def test_sync(a1_s1, space_1, tmp_path):
    st, sy, log = _setup(a1_s1, space_1, tmp_path)
    a1_s1.get("/api/sync/")
    a1_s1.get("/api/sync-log/")
    a1_s1.get("/api/sync-log/%s/" % log.pk)
    a1_s1.post("/api/sync/", json.dumps({"storage": st.pk, "path": "/r"}), content_type=J)
    a1_s1.post("/api/sync/", json.dumps({"storage": {"id": st.pk, "name": "disk", "method": "LOCAL"}, "path": "/r2"}), content_type=J)
    a1_s1.patch("/api/sync/%s/" % sy.pk, json.dumps({"path": "/r3"}), content_type=J)
    a1_s1.patch("/api/sync/%s/" % sy.pk, json.dumps({"active": False}), content_type=J)


def test_connector(a1_s1, space_1):
    with scopes_disabled():
        ConnectorConfig.objects.create(name="ha", url="http://ha", token="t", todo_entity="todo.x", space=space_1, created_by=auth.get_user(a1_s1))
    a1_s1.get("/api/connector-config/")
    a1_s1.post("/api/connector-config/", json.dumps({"name": "two", "url": "http://ha2", "token": "t2", "todo_entity": "todo.y"}), content_type=J)


def test_old_views(a1_s1, space_1, tmp_path):
    (tmp_path / "Soup.pdf").write_bytes(b"%PDF-1.4")
    st, sy, log = _setup(a1_s1, space_1, tmp_path)
    a1_s1.post("/api/sync/%s/query_synced_folder/" % sy.pk)
    a1_s1.post("/api/sync/%s/perform_update/" % sy.pk)
    a1_s1.get("/api/recipe-import/")
    with scopes_disabled():
        imp = RecipeImport.objects.filter(space=space_1).first()
    if imp:
        a1_s1.post("/api/recipe-import/%s/import_recipe/" % imp.pk)
    a1_s1.post("/api/recipe-import/import_all/")


def test_cloud_sync(a1_s1, space_1, mocker):
    dbx = mocker.patch("cookbook.provider.dropbox.requests.post")
    mocker.patch("cookbook.provider.nextcloud.Nextcloud.get_client").return_value.list.return_value = ["Pie.pdf", "Cake.pdf"]
    with scopes_disabled():
        user = auth.get_user(a1_s1)
        d = Storage.objects.create(name="d", method=Storage.DROPBOX, token="t", created_by=user, space=space_1)
        n = Storage.objects.create(name="n", method=Storage.NEXTCLOUD, url="http://x", username="u", password="p", created_by=user, space=space_1)
        ds, ns = Sync.objects.create(storage=d, path="/a", space=space_1), Sync.objects.create(storage=n, path="/b", space=space_1)
        one = RecipeImport.objects.create(name="Loaf", storage=d, file_path="/a/loaf.pdf", file_uid="1", space=space_1)
    dbx.return_value.json.return_value = {"entries": [{"path_lower": "/a/pie.pdf", "name": "pie.pdf", "id": "id:1"}], "has_more": False}
    a1_s1.post("/api/sync/%s/query_synced_folder/" % ds.pk)
    a1_s1.post("/api/sync/%s/perform_update/" % ds.pk)
    a1_s1.post("/api/sync/%s/perform_update/" % ns.pk)
    a1_s1.post("/api/sync/%s/query_synced_folder/" % ns.pk)
    a1_s1.post("/api/recipe-import/%s/import_recipe/" % one.pk)
    dbx.return_value.json.side_effect = ValueError("no json")
    a1_s1.post("/api/sync/%s/perform_update/" % ds.pk)
    a1_s1.post("/api/sync/%s/query_synced_folder/" % ds.pk)
