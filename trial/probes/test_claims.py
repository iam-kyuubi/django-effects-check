# dir: tests
import sys
from importlib import import_module, reload

import pytest
from django.urls import clear_url_caches, reverse
from helpdesk import settings as hs
from helpdesk.models import KBCategory, KBItem
from probe_kit import call

from .helpers import reload_urlconf


def names(mod):
    return sorted(str(getattr(p, "name", None)) for p in mod.urlpatterns if str(getattr(p, "name", None)).startswith("kb"))


def fresh():
    sys.modules.pop("helpdesk.urls", None)
    m = import_module("helpdesk.urls")
    return names(m), hasattr(m, "kb")


def reloaded():
    m = reload(sys.modules["helpdesk.urls"])
    return names(m), hasattr(m, "kb")


def test_fresh_disabled():
    old = sys.modules.get("helpdesk.urls")
    was = hs.HELPDESK_KB_ENABLED
    hs.HELPDESK_KB_ENABLED = False
    try:
        call("fresh import disabled", fresh)
    finally:
        hs.HELPDESK_KB_ENABLED = was
        if old is not None:
            sys.modules["helpdesk.urls"] = old


def test_reload_disabled():
    import_module("helpdesk.urls")
    was = hs.HELPDESK_KB_ENABLED
    call("enabled before", lambda: was)
    hs.HELPDESK_KB_ENABLED = False
    try:
        call("reload disabled", reloaded)
        call("reload_urlconf disabled", reload_urlconf)
        call("kb_index reverse", reverse, "helpdesk:kb_index")
    finally:
        hs.HELPDESK_KB_ENABLED = was
        reload_urlconf()


def test_existing_test_class():
    import unittest
    from .test_navigation import KBDisabledTestCase

    def run():
        r = unittest.TestResult()
        KBDisabledTestCase("test_navigation")(r)
        return (r.testsRun, [e[1][-600:] for e in r.errors], [f[1][-600:] for f in r.failures])

    call("existing KBDisabledTestCase", run)


test_existing_test_class = pytest.mark.django_db(test_existing_test_class)


@pytest.mark.django_db
@pytest.mark.parametrize("v", ["up", "down", "foo", "UP", "é"])
def test_vote(client, django_user_model, v):
    cat = KBCategory.objects.create(title="c", slug="c", name="c", description="d")
    item = KBItem.objects.create(category=cat, title="t", question="q", answer="a")

    def state():
        i = KBItem.objects.get(pk=item.pk)
        return (i.votes, i.recommendations, i.voted_by.count(), i.downvoted_by.count(), i.last_updated == item.last_updated)

    client.raise_request_exception = False
    call("anon", lambda: client.post(f"/kb/{item.pk}/vote/{v}/").status_code)
    client.force_login(django_user_model.objects.create_user("u", password="p"))

    def post():
        r = client.post(f"/kb/{item.pk}/vote/{v}/")
        return r.status_code, r.get("Location"), (r.exc_info[1].__repr__() if getattr(r, "exc_info", None) else None)

    call("post", post)
    call("state", state)
    call("get", lambda: client.get(f"/kb/{item.pk}/vote/{v}/").status_code)


@pytest.mark.parametrize("kw", [{"item": 5, "vote": "up"}, {"item_id": 5, "vote": "up"}, {"item_id": 5, "vote": "foo"}, {"item": 5, "vote": "foo"}])
def test_reverse_kwargs(kw):
    call("reverse kwargs", reverse, "helpdesk:kb_vote", kwargs=kw)


def test_reverse_args():
    for a in ([5, "up"], [5, "foo"], [5, "a/b"], [5, ""]):
        call("reverse args", reverse, "helpdesk:kb_vote", args=a)
