# dir: dashboard/tests
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from core import models


class Probe(TestCase):
    def _look(self, age):
        u = get_user_model().objects.create_superuser("u", "u@example.com", "pw")
        u.settings.dashboard_hide_age = age
        u.settings.save()
        self.client.force_login(u)
        t = timezone.now()
        c = models.Child.objects.create(first_name="A", last_name="X", birth_date=(t - timedelta(days=90)).date())
        models.Note.objects.create(child=c, note="fresh note", time=t - timedelta(hours=1))
        models.Note.objects.create(child=c, note="old note", time=t - timedelta(days=5))
        self.client.get(f"/children/{c.slug}/dashboard/")

    def test_hide_after_a_day(self):
        self._look(timedelta(days=1))

    def test_show_everything(self):
        self._look(None)
