# dir: hc/api/tests
from datetime import timedelta
from django.utils.timezone import now
from hc.api.models import Check, Flip
from hc.test import BaseTestCase
from probe_kit import call


class Probe(BaseTestCase):
    def test_flips(self):
        check = Check.objects.create(project=self.project, name="Foo", status="down", last_ping=now())
        for i, big in enumerate((None, 2**31 - 1, 2**31, 2**40)):
            call("store id %s" % big, lambda: Flip.objects.create(id=big, owner=check, created=now() - timedelta(hours=i), old_status="up", new_status="down").id)
        self.project.api_key = "X" * 32
        self.project.save()
        self.client.get(f"/api/v3/checks/{check.code}/flips/", headers={"x-api-key": "X" * 32})
        self.client.login(username="alice@example.org", password="password")
        self.client.get(f"/checks/{check.code}/details/")
        self.client.get(f"/ping/{check.code}")
