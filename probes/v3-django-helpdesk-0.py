# dir: tests
from unittest.mock import patch
from django.contrib.auth.models import Permission
from django.test import TestCase
from helpdesk import settings as hs
from helpdesk.models import Queue, Ticket
from probe_kit import call
from .helpers import get_user


class Probe(TestCase):
    def _look(self, limited, grant=None, boss=False):
        for s in ("one", "two"):
            Queue.objects.create(title="Queue " + s, slug=s, allow_public_submission=s == "two")
        Queue.objects.create(title="Queue three", slug="three")
        u = get_user("staff", is_staff=True)
        u.is_superuser = boss
        u.save()
        if grant:
            u.user_permissions.add(*Permission.objects.filter(codename="queue_access_" + grant))
        self.client.force_login(u)
        with patch.object(hs, "HELPDESK_ENABLE_PER_QUEUE_STAFF_PERMISSION", limited):
            self.client.get("/rss/")
            self.client.get("/helpdesk/rss/")

    def test_all_staff_see_all(self):
        self._look(False)

    def test_limited_none(self):
        self._look(True)

    def test_limited_one(self):
        self._look(True, "one")

    def test_limited_boss(self):
        self._look(True, boss=True)
