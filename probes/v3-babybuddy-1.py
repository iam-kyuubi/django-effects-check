# dir: dashboard/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models


class Probe(TestCase):
    def _look(self, *feeds):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        t = timezone.now()
        c = models.Child.objects.create(first_name="A", last_name="X", birth_date=(t - timedelta(days=90)).date())
        for ago, method, mins in feeds:
            s = t - timedelta(hours=ago)
            models.Feeding.objects.create(child=c, start=s, end=s + timedelta(minutes=mins), type="breast milk", method=method)
        self.client.get(f"/children/{c.slug}/dashboard/")

    def test_none(self):
        self._look()

    def test_left_and_right(self):
        self._look((5, "left breast", 10), (3, "right breast", 25), (30, "left breast", 70))

    def test_both(self):
        self._look((5, "both breasts", 20))

    def test_no_time(self):
        self._look((5, "left breast", 0))

    def test_bottle(self):
        self._look((5, "bottle", 20))
