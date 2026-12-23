# dir: tests
from django.test import TestCase
from helpdesk.models import KBCategory
from probe_kit import call
from .helpers import get_user


class Probe(TestCase):
    def _add(self, d):
        call("validate", KBCategory(name="N", title="T", slug="s", description=d).full_clean)
        self.client.force_login(get_user("admin", is_staff=True, is_superuser=True))
        self.client.post("/admin/helpdesk/kbcategory/add/", {"name": "N", "title": "T", "slug": "s", "description": d, "public": "on"})

    def test_with_text(self):
        self._add("words")

    def test_empty(self):
        self._add("")
