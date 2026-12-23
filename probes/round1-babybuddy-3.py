# dir: api
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models
from rest_framework.validators import UniqueTogetherValidator


class Probe(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        self.child = models.Child.objects.create(first_name="A", last_name="X", birth_date=(timezone.now() - timedelta(days=90)).date())

    def _send(self, how, url, **d):
        return getattr(self.client, how)(url, d, content_type="application/json")

    def test_values(self):
        for i, v in enumerate(({"a": 1}, None, [], "", "\ud800", 0)):
            self._send("post", "/api/app-data/", child=self.child.id, app="x", key=f"k{i}", value=v)

    def _two(self):
        self.a = models.AppData.objects.create(child=self.child, app="x", key="a", value=1)
        self.b = models.AppData.objects.create(child=self.child, app="x", key="b", value=2)

    def test_update_to_null(self):
        self._two()
        self._send("patch", f"/api/app-data/{self.a.id}/", value=None)

    def test_update_to_taken_key(self):
        self._two()
        self._send("patch", f"/api/app-data/{self.a.id}/", key="b")

    def test_race_on_update(self):
        self._two()
        with patch.object(UniqueTogetherValidator, "__call__", lambda *a, **k: None):
            self._send("patch", f"/api/app-data/{self.a.id}/", key="b")

    def test_race_on_create(self):
        self._two()
        with patch.object(UniqueTogetherValidator, "__call__", lambda *a, **k: None):
            self._send("post", "/api/app-data/", child=self.child.id, app="x", key="b", value=3)
