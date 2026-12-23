# dir: dashboard/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models


class Probe(TestCase):
    def _look(self, *days):
        self.client.force_login(get_user_model().objects.create_superuser("u", "u@example.com", "pw"))
        d = timezone.now().date()
        c = models.Child.objects.create(first_name="A", last_name="X", birth_date=d - timedelta(days=90))
        for i, n in enumerate(days):
            on = d - timedelta(days=n)
            models.Weight.objects.create(child=c, weight=5 + i, date=on)
            models.Height.objects.create(child=c, height=50 + i, date=on)
            models.HeadCircumference.objects.create(child=c, head_circumference=30 + i, date=on)
            models.BMI.objects.create(child=c, bmi=15 + i, date=on)
        self.client.get(f"/children/{c.slug}/dashboard/")

    def test_nothing(self):
        self._look()

    def test_one(self):
        self._look(1)

    def test_same_day(self):
        self._look(1, 1)

    def test_three_days(self):
        self._look(3, 0)

    def test_six_days(self):
        self._look(6, 0)

    def test_seven_days(self):
        self._look(7, 0)

    def test_month(self):
        self._look(30, 20, 0)
