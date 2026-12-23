# dir: api
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from probe_kit import call

U = get_user_model()


class Probe(TestCase):
    def _in(self, admin=True):
        self.client.force_login(U.objects.create_superuser("boss", "boss@example.com", "pw") if admin else U.objects.create_user("plain", "p@example.com", "pw"))

    def _send(self, how, url, **d):
        return getattr(self.client, how)(url, d, content_type="application/json")

    def test_create(self):
        self._in()
        self._send("post", "/api/caregivers/", username="nanny")
        self._send("post", "/api/caregivers/", username="nanny")
        self._send("post", "/api/caregivers/", username="second", email="second@example.com", access_expires="2027-01-01T00:00:00Z", is_staff=True, is_superuser=True)
        call("reset reaches", lambda: [[u.username for u in PasswordResetForm().get_users(e)] for e in ("", "second@example.com")])
        self.client.get("/api/caregivers/")

    def test_change(self):
        self._in()
        r = self._send("post", "/api/caregivers/", username="nanny")
        pk = r.json().get("id") if r.status_code == 201 else 0
        self._send("patch", f"/api/caregivers/{pk}/", is_active=False)
        self._send("patch", f"/api/caregivers/{pk}/", email="n@example.com", access_expires=None)
        self.client.delete(f"/api/caregivers/{pk}/")

    def test_other_accounts(self):
        self._in()
        self.client.get("/api/caregivers/1/")
        self.client.get("/api/")

    def test_no_permission(self):
        self._in(False)
        self.client.get("/api/caregivers/")
        self._send("post", "/api/caregivers/", username="nanny")
