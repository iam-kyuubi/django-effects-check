# dir: reports/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from core import models


class Probe(TestCase):
    def _report(self, n):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        t = timezone.now()
        c = models.Child.objects.create(first_name="A", last_name="X", birth_date=(t - timedelta(days=90)).date())
        for i in range(n):
            models.DiaperChange.objects.create(child=c, time=t - timedelta(hours=i + 1), wet=True, solid=bool(i % 2))
        self.client.get(reverse("reports:report-diaperchange-intervals-child", args=[c.slug]))

    def test_none(self):
        self._report(0)

    def test_one(self):
        self._report(1)

    def test_two(self):
        self._report(2)
