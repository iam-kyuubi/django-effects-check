# dir: tests
from django.test import TestCase
from django.urls import reverse
from helpdesk.models import Queue, Ticket
from .helpers import get_user


class Probe(TestCase):
    def test_staff_pages(self):
        q = Queue.objects.create(title="Q", slug="q")
        t = Ticket.objects.create(queue=q, title="Broken", description="d", submitter_email="c@example.com")
        self.client.force_login(get_user("admin", is_staff=True, is_superuser=True))
        for n in ("dashboard", "list", "submit", "report_index"):
            self.client.get(reverse("helpdesk:" + n))
        for n in ("view", "edit", "delete", "ticket_cc"):
            self.client.get(reverse("helpdesk:" + n, args=[t.id]))
        self.client.post(reverse("helpdesk:update", args=[t.id]), {"comment": "hi", "public": "1", "new_status": "3"})
        self.client.post(reverse("helpdesk:mass_update"), {"ticket_id": [t.id], "action": "close"})
