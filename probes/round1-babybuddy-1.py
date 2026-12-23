# dir: core/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models


class Probe(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        self.child = models.Child.objects.create(first_name="A", last_name="X", birth_date=(timezone.now() - timedelta(days=90)).date())

    def _add(self, v):
        d = timezone.localdate().isoformat()
        self.client.post("/temperature/add/", {"child": self.child.id, "temperature": v, "time": d + " 08:00"})
        self.client.post("/weight/add/", {"child": self.child.id, "weight": v, "date": d})

    def test_point(self):
        self._add("36.6")

    def test_comma(self):
        self._add("36,6")

    def test_two_commas(self):
        self._add("1,234,5")

    def test_thousands(self):
        self._add("1,234.5")

    def test_text(self):
        self._add("abc")
