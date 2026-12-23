# dir: bookmarks/tests
from django.contrib.auth.models import User
from django.test import TestCase


class Probe(TestCase):
    def _get(self):
        self.client.get("/admin/tasks/")
        self.client.get("/admin/")

    def test_nobody(self):
        self._get()

    def test_plain_user(self):
        self.client.force_login(User.objects.create_user("u", "u@example.com", "pw"))
        self._get()

    def test_admin(self):
        self.client.force_login(User.objects.create_superuser("a", "a@example.com", "pw"))
        self._get()
