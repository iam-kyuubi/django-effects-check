# dir: core/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models


class Probe(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        t = timezone.now()
        self.a = models.Child.objects.create(first_name="A", last_name="X", birth_date=(t - timedelta(days=90)).date())
        self.b = models.Child.objects.create(first_name="B", last_name="X", birth_date=(t - timedelta(days=90)).date())
        self.t = t

    def _fill(self, children):
        for i, c in enumerate(children):
            s = self.t - timedelta(hours=3 * (i + 1))
            e = s + timedelta(minutes=20)
            models.DiaperChange.objects.create(child=c, time=s, wet=True, solid=False)
            models.Feeding.objects.create(child=c, start=s, end=e, type="formula", method="bottle")
            models.Sleep.objects.create(child=c, start=s, end=e)
            models.TummyTime.objects.create(child=c, start=s, end=e)
            models.Pumping.objects.create(child=c, start=s, end=e, amount=5)

    def _look(self):
        for u in ("changes", "feedings", "sleep", "tummy-time", "pumping"):
            self.client.get(f"/{u}/")

    def test_two_children_in_turn(self):
        self._fill([self.a, self.b, self.a, self.b])
        self._look()

    def test_one_child(self):
        self._fill([self.a, self.a, self.a])
        self._look()

    def test_single_entry(self):
        self._fill([self.a])
        self._look()
