# dir: src/tests/presale
from datetime import timedelta

import fakeredis
import pytest
from django.utils.timezone import now
from django_scopes import scopes_disabled
from pretix.base.models import Event, Organizer, Quota, User
from pretix.base.services.quotas import QuotaAvailability
from probe_kit import call

pytestmark = pytest.mark.django_db


@pytest.fixture
def redis(mocker, settings):
    r = fakeredis.FakeStrictRedis()
    r.flushall()
    settings.HAS_REDIS = True
    mocker.patch("django_redis.get_redis_connection", lambda *a, **k: r)
    return r


def _keys(r):
    return sorted((k.decode()[:40].rstrip("0123456789"), r.get(k).decode(errors="replace")[:20] if r.type(k) == b"string" else r.type(k).decode(), r.ttl(k) > 0) for k in r.keys())


@scopes_disabled()
def _event():
    o = Organizer.objects.create(name="O", slug="o")
    return Event.objects.create(organizer=o, name="E", slug="e", date_from=now() + timedelta(days=9), live=True, plugins="")


def test_quota_cache(redis):
    ev = _event()
    with scopes_disabled():
        q = Quota.objects.create(event=ev, name="q", size=5)
        qa = QuotaAvailability(full_results=True)
        qa.queue(q)
        call("first", qa.compute)
        qa = QuotaAvailability(full_results=True)
        qa.queue(q)
        call("second", qa.compute)
    call("keys", _keys, redis)


def test_forgot(redis, client, settings):
    settings.PRETIX_PASSWORD_RESET = True
    User.objects.create_user("a@example.org", "pw-123456789")
    client.post("/control/forgot", {"email": "a@example.org"})
    client.post("/control/forgot", {"email": "a@example.org"}, follow=True)
    call("keys", _keys, redis)


def test_resend(redis, client):
    ev = _event()
    client.post("/o/e/resend/", {"email": "b@example.org"})
    client.post("/o/e/resend/", {"email": "b@example.org"}, follow=True)
    call("keys", _keys, redis)
