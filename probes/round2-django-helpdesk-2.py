# dir: tests
from django.test import TestCase
from django.urls import reverse
from helpdesk.models import KBCategory, KBItem


class Probe(TestCase):
    def _open(self, *values):
        c = KBCategory.objects.create(name="N", title="T", slug="cat", description="d", public=True)
        i = KBItem.objects.create(category=c, title="item", question="q", answer="a", enabled=True)
        u = reverse("helpdesk:kb_category", args=["cat"])
        self.client.get(u)
        for v in values or (str(i.pk),):
            self.client.get(u, {"kbitem": v})

    def test_valid(self):
        self._open()

    def test_not_a_number(self):
        self._open("abc")

    def test_empty_and_missing(self):
        self._open("", "99999", "-1")
